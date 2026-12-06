from fastapi import APIRouter, Response, status

from src.api.dependencies import AdminUserDep, CatalogServiceDep, ScheduleServiceDep
from src.api.params import MovieId
from src.api.responses import ADMIN_ONLY, NOT_FOUND, VALIDATION_ERROR, success_response
from src.dtos import MovieCreateRequest, MovieResponse, ScreeningResponse
from src.models import Movie, Screening

router = APIRouter(prefix="/movies", tags=["Фильмы"])


@router.get(
    "",
    response_model=list[MovieResponse],
    summary="Фильмы в прокате",
    response_description="Список фильмов в прокате (может быть пустым)",
    responses={**success_response(200, "Список фильмов в прокате (может быть пустым)")},
)
def list_movies(catalog: CatalogServiceDep) -> list[Movie]:
    """Возвращает все фильмы, которые сейчас в прокате. Снятые с проката не показываются."""
    return catalog.get_movies()


@router.get(
    "/{movie_id}",
    response_model=MovieResponse,
    summary="Фильм по ID",
    response_description="Найденный фильм",
    responses={**success_response(200, "Найденный фильм"), **NOT_FOUND, **VALIDATION_ERROR},
)
def get_movie(movie_id: MovieId, catalog: CatalogServiceDep) -> Movie:
    """Возвращает фильм, в том числе снятый с проката."""
    return catalog.get_movie(movie_id)


@router.get(
    "/{movie_id}/screenings",
    response_model=list[ScreeningResponse],
    summary="Сеансы фильма",
    response_description="Сеансы фильма с картой мест (может быть пустым)",
    responses={
        **success_response(200, "Сеансы фильма с картой мест (может быть пустым)"),
        **NOT_FOUND,
        **VALIDATION_ERROR,
    },
)
def list_movie_screenings(movie_id: MovieId, schedule: ScheduleServiceDep) -> list[Screening]:
    """Возвращает все сеансы указанного фильма. Если фильма нет — 404."""
    return schedule.get_screenings_by_movie(movie_id)


@router.post(
    "",
    response_model=MovieResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить фильм",
    response_description="Созданный фильм",
    responses={**success_response(201, "Созданный фильм"), **ADMIN_ONLY},
)
def create_movie(request: MovieCreateRequest, catalog: CatalogServiceDep, admin: AdminUserDep) -> Movie:
    """Добавляет фильм в прокат. **Только для администратора.**

    Название обрезается по краям и не может быть пустым,
    возрастное ограничение — одно из 0, 6, 12, 16, 18.
    """
    return catalog.add_movie(**request.model_dump())


@router.delete(
    "/{movie_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Снять фильм с проката",
    response_description="Фильм снят с проката, тело ответа пустое",
    responses={**success_response(204, "Фильм снят с проката, тело ответа пустое"), **ADMIN_ONLY, **NOT_FOUND},
)
def remove_movie(movie_id: MovieId, catalog: CatalogServiceDep, admin: AdminUserDep) -> Response:
    """Мягкое удаление: фильм пропадает с афиши, но остаётся в БД ради истории продаж.
    **Только для администратора.**
    """
    catalog.remove_movie_from_schedule(movie_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
