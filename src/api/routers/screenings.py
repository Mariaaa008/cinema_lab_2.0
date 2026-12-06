from fastapi import APIRouter, Response, status

from src.api.dependencies import AdminUserDep, ScheduleServiceDep
from src.api.params import ScreeningId
from src.api.responses import ADMIN_ONLY, BAD_REQUEST, NOT_FOUND, VALIDATION_ERROR, error_response, success_response
from src.dtos import ScreeningCreateRequest, ScreeningResponse
from src.models import Screening

router = APIRouter(prefix="/screenings", tags=["Сеансы"])


@router.get(
    "",
    response_model=list[ScreeningResponse],
    summary="Все сеансы",
    response_description="Список сеансов с картой мест (может быть пустым)",
    responses={**success_response(200, "Список сеансов с картой мест (может быть пустым)")},
)
def list_screenings(schedule: ScheduleServiceDep) -> list[Screening]:
    """Возвращает все сеансы всех фильмов."""
    return schedule.get_screenings()


@router.get(
    "/{screening_id}",
    response_model=ScreeningResponse,
    summary="Сеанс по ID",
    response_description="Сеанс с картой занятых и свободных мест",
    responses={**success_response(200, "Сеанс с картой занятых и свободных мест"), **NOT_FOUND, **VALIDATION_ERROR},
)
def get_screening(screening_id: ScreeningId, schedule: ScheduleServiceDep) -> Screening:
    """Возвращает сеанс; по `seat_map` видно, какие места свободны."""
    return schedule.get_screening(screening_id)


@router.post(
    "",
    response_model=ScreeningResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Создать сеанс",
    response_description="Созданный сеанс, все места свободны",
    responses={
        **success_response(201, "Созданный сеанс, все места свободны"),
        **ADMIN_ONLY,
        **BAD_REQUEST,
        404: error_response("Фильм или зал не найден", "Зал #42 не найден"),
    },
)
def create_screening(request: ScreeningCreateRequest, schedule: ScheduleServiceDep, admin: AdminUserDep) -> Screening:
    """Создаёт сеанс и карту мест по размеру зала. **Только для администратора.**

    Сеанс нельзя создать в прошлом (ошибка 400).
    """
    return schedule.create_screening(request.movie_id, request.hall_id, request.start_time)


@router.delete(
    "/{screening_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Удалить сеанс",
    response_description="Сеанс удалён, тело ответа пустое",
    responses={
        **success_response(204, "Сеанс удалён, тело ответа пустое"),
        **ADMIN_ONLY,
        **NOT_FOUND,
        400: error_response("На сеанс уже проданы билеты", "Нельзя удалить сеанс: на него уже проданы билеты"),
    },
)
def delete_screening(screening_id: ScreeningId, schedule: ScheduleServiceDep, admin: AdminUserDep) -> Response:
    """Удаляет сеанс, если на него не продано ни одного билета. **Только для администратора.**"""
    schedule.delete_screening(screening_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
