"""Минимальный веб-интерфейс на Jinja2.

Страницы НЕ ходят в репозитории напрямую: они вызывают те же сервисы
(AuthService, CatalogService, ScheduleService, BookingService), что и API,
получая их через Depends. Данные форм проверяются теми же DTO из src/dtos.
"""

from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from src.api.dependencies import (
    AuthServiceDep,
    BookingServiceDep,
    CatalogServiceDep,
    OptionalUserDep,
    ScheduleServiceDep,
)
from src.api.errors import describe_validation_error as describe_validation_item
from src.api.params import BookingId, MovieId, ScreeningId
from src.dtos import HallCreateRequest, LoginRequest, MovieCreateRequest, RegisterRequest, ScreeningCreateRequest
from src.models import SeatStatus, User, UserRole
from src.services import ServiceError

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
router = APIRouter(include_in_schema=False)

USER_COOKIE_NAME = "user_id"


def render_page(request: Request, template_name: str, current_user: User | None, **context: Any) -> HTMLResponse:
    return templates.TemplateResponse(request, template_name, {"current_user": current_user, **context})


def redirect_to(url: str) -> RedirectResponse:
    return RedirectResponse(url=url, status_code=303)


def describe_validation_error(error: ValidationError) -> str:
    """Те же понятные русские сообщения, что и в API."""
    return "; ".join(describe_validation_item(item) for item in error.errors())


# ---------------------------------------------------------------- Афиша
@router.get("/", response_class=HTMLResponse)
def show_afisha(
    request: Request,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
) -> HTMLResponse:
    movies = catalog.get_movies()
    screenings_by_movie = {
        movie.id: sorted(schedule.get_screenings_by_movie(movie.id), key=lambda screening: screening.start_time)
        for movie in movies
    }
    return render_page(request, "index.html", current_user, movies=movies, screenings_by_movie=screenings_by_movie)


# ---------------------------------------------------------------- Вход / регистрация
@router.get("/login", response_class=HTMLResponse)
def show_login_page(request: Request, current_user: OptionalUserDep) -> HTMLResponse:
    return render_page(request, "login.html", current_user)


@router.post("/login", response_model=None)
def submit_login(
    request: Request,
    auth_service: AuthServiceDep,
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
) -> Response:
    try:
        credentials = LoginRequest(email=email, password=password)
    except ValidationError as error:
        return render_page(request, "login.html", None, error=describe_validation_error(error))
    user = auth_service.login(credentials.email, credentials.password)
    if user is None:
        return render_page(request, "login.html", None, error="Неверный email или пароль")
    response = redirect_to("/admin" if user.role == UserRole.ADMIN else "/")
    response.set_cookie(USER_COOKIE_NAME, str(user.id), httponly=True, samesite="lax")
    return response


@router.post("/register", response_model=None)
def submit_registration(
    request: Request,
    auth_service: AuthServiceDep,
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
) -> Response:
    try:
        registration = RegisterRequest(email=email, password=password)
        user = auth_service.register(registration.email, registration.password)
    except ValidationError as error:
        return render_page(request, "login.html", None, error=describe_validation_error(error))
    except ServiceError as error:
        return render_page(request, "login.html", None, error=str(error))
    response = redirect_to("/")
    response.set_cookie(USER_COOKIE_NAME, str(user.id), httponly=True, samesite="lax")
    return response


@router.get("/logout")
def logout() -> RedirectResponse:
    response = redirect_to("/")
    response.delete_cookie(USER_COOKIE_NAME)
    return response


# ---------------------------------------------------------------- Сеанс и выбор мест
def build_seat_rows(rows: int, seats_per_row: int, seat_map: dict[str, SeatStatus]) -> list[list[dict[str, Any]]]:
    return [
        [
            {
                "seat_id": f"{row_number}-{seat_number}",
                "number": seat_number,
                "is_booked": seat_map.get(f"{row_number}-{seat_number}") == SeatStatus.BOOKED,
            }
            for seat_number in range(1, seats_per_row + 1)
        ]
        for row_number in range(1, rows + 1)
    ]


def render_screening_page(
    request: Request,
    current_user: User | None,
    screening_id: int,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
    error: str | None = None,
) -> HTMLResponse:
    try:
        screening = schedule.get_screening(screening_id)
        movie = catalog.get_movie(screening.movie_id)
        hall = catalog.get_hall(screening.hall_id)
    except ServiceError as error_from_service:
        return render_page(request, "message.html", current_user, message=str(error_from_service))
    seat_rows = build_seat_rows(hall.rows, hall.seats_per_row, screening.seat_map)
    return render_page(
        request,
        "screening.html",
        current_user,
        screening=screening,
        movie=movie,
        hall=hall,
        seat_rows=seat_rows,
        error=error,
    )


@router.get("/screenings/{screening_id}", response_class=HTMLResponse)
def show_screening(
    request: Request,
    screening_id: ScreeningId,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
) -> HTMLResponse:
    return render_screening_page(request, current_user, screening_id, catalog, schedule)


@router.post("/screenings/{screening_id}/book", response_model=None)
def submit_booking(
    request: Request,
    screening_id: ScreeningId,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
    booking_service: BookingServiceDep,
    seat_ids: Annotated[list[str] | None, Form()] = None,
) -> Response:
    if current_user is None:
        return redirect_to("/login")
    try:
        booking_service.book_seats(current_user.id, screening_id, seat_ids or [])
    except ServiceError as error:
        return render_screening_page(request, current_user, screening_id, catalog, schedule, error=str(error))
    return redirect_to("/tickets")


# ---------------------------------------------------------------- Мои билеты
@router.get("/tickets", response_model=None)
def show_tickets(
    request: Request,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
    booking_service: BookingServiceDep,
) -> Response:
    if current_user is None:
        return redirect_to("/login")
    tickets = []
    for booking in booking_service.get_user_bookings(current_user.id):
        try:
            screening = schedule.get_screening(booking.screening_id)
            movie_title = catalog.get_movie(screening.movie_id).title
            start_time = screening.start_time
        except ServiceError:
            movie_title, start_time = "—", None
        tickets.append({"booking": booking, "movie_title": movie_title, "start_time": start_time})
    return render_page(request, "tickets.html", current_user, tickets=tickets)


@router.post("/tickets/{booking_id}/cancel", response_model=None)
def submit_cancel_booking(
    booking_id: BookingId,
    current_user: OptionalUserDep,
    booking_service: BookingServiceDep,
) -> Response:
    if current_user is None:
        return redirect_to("/login")
    try:
        booking_service.cancel_booking(booking_id, current_user.id)
    except ServiceError:
        pass  # бронь уже отменена или чужая — просто возвращаемся к списку
    return redirect_to("/tickets")


@router.get("/tickets/{booking_id}/qr.png", response_model=None)
def show_ticket_qr(
    booking_id: BookingId, current_user: OptionalUserDep, booking_service: BookingServiceDep
) -> Response:
    if current_user is None:
        return redirect_to("/login")
    try:
        png_bytes = booking_service.render_ticket_qr_png(booking_id, current_user.id)
    except ServiceError:
        return Response(status_code=404)
    return Response(content=png_bytes, media_type="image/png")


# ---------------------------------------------------------------- Админка
def render_admin_page(
    request: Request,
    current_user: User,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
    message: str | None = None,
    error: str | None = None,
) -> HTMLResponse:
    return render_page(
        request,
        "admin.html",
        current_user,
        movies=catalog.get_movies(),
        halls=catalog.get_halls(),
        screenings=schedule.get_screenings(),
        message=message,
        error=error,
    )


def is_admin(user: User | None) -> bool:
    return user is not None and user.role == UserRole.ADMIN


@router.get("/admin", response_model=None)
def show_admin(
    request: Request,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
) -> Response:
    if not is_admin(current_user):
        return redirect_to("/login")
    return render_admin_page(request, current_user, catalog, schedule)


@router.post("/admin/movies", response_model=None)
def submit_movie(
    request: Request,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
    title: Annotated[str, Form()],
    duration_min: Annotated[str, Form()],
    age_limit: Annotated[str, Form()],
    description: Annotated[str, Form()] = "",
) -> Response:
    if not is_admin(current_user):
        return redirect_to("/login")
    try:
        movie_data = MovieCreateRequest(
            title=title, description=description, duration_min=duration_min, age_limit=age_limit
        )
        movie = catalog.add_movie(**movie_data.model_dump())
    except ValidationError as error:
        return render_admin_page(request, current_user, catalog, schedule, error=describe_validation_error(error))
    return render_admin_page(request, current_user, catalog, schedule, message=f"Фильм «{movie.title}» добавлен")


@router.post("/admin/halls", response_model=None)
def submit_hall(
    request: Request,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
    name: Annotated[str, Form()],
    rows: Annotated[str, Form()],
    seats_per_row: Annotated[str, Form()],
) -> Response:
    if not is_admin(current_user):
        return redirect_to("/login")
    try:
        hall_data = HallCreateRequest(name=name, rows=rows, seats_per_row=seats_per_row)
        hall = catalog.add_hall(**hall_data.model_dump())
    except ValidationError as error:
        return render_admin_page(request, current_user, catalog, schedule, error=describe_validation_error(error))
    return render_admin_page(request, current_user, catalog, schedule, message=f"Зал «{hall.name}» добавлен")


@router.post("/admin/screenings", response_model=None)
def submit_screening(
    request: Request,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
    movie_id: Annotated[str, Form()],
    hall_id: Annotated[str, Form()],
    start_time: Annotated[str, Form()],
) -> Response:
    if not is_admin(current_user):
        return redirect_to("/login")
    try:
        screening_data = ScreeningCreateRequest(movie_id=movie_id, hall_id=hall_id, start_time=start_time)
        schedule.create_screening(screening_data.movie_id, screening_data.hall_id, screening_data.start_time)
    except ValidationError as error:
        return render_admin_page(request, current_user, catalog, schedule, error=describe_validation_error(error))
    except ServiceError as error:
        return render_admin_page(request, current_user, catalog, schedule, error=str(error))
    return render_admin_page(request, current_user, catalog, schedule, message="Сеанс создан")


@router.post("/admin/movies/{movie_id}/delete", response_model=None)
def submit_movie_removal(
    request: Request,
    movie_id: MovieId,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
) -> Response:
    if not is_admin(current_user):
        return redirect_to("/login")
    try:
        catalog.remove_movie_from_schedule(movie_id)
    except ServiceError as error:
        return render_admin_page(request, current_user, catalog, schedule, error=str(error))
    return render_admin_page(request, current_user, catalog, schedule, message="Фильм снят с проката")


@router.post("/admin/screenings/{screening_id}/delete", response_model=None)
def submit_screening_deletion(
    request: Request,
    screening_id: ScreeningId,
    current_user: OptionalUserDep,
    catalog: CatalogServiceDep,
    schedule: ScheduleServiceDep,
) -> Response:
    if not is_admin(current_user):
        return redirect_to("/login")
    try:
        schedule.delete_screening(screening_id)
    except ServiceError as error:
        return render_admin_page(request, current_user, catalog, schedule, error=str(error))
    return render_admin_page(request, current_user, catalog, schedule, message="Сеанс удалён")


def format_datetime(value: datetime | None) -> str:
    return value.strftime("%d.%m.%Y %H:%M") if value else "—"


templates.env.filters["datetime"] = format_datetime
