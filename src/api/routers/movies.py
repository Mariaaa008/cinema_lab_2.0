from fastapi import APIRouter, status

from src.api.dependencies import AdminUserDep, CatalogServiceDep, ScheduleServiceDep
from src.dtos import MessageResponse, MovieCreateRequest, MovieResponse, ScreeningResponse
from src.models import Movie, Screening

router = APIRouter(prefix="/api/movies", tags=["Фильмы"])


@router.get("", response_model=list[MovieResponse])
def list_movies(catalog: CatalogServiceDep) -> list[Movie]:
    return catalog.get_movies()


@router.get("/{movie_id}", response_model=MovieResponse)
def get_movie(movie_id: int, catalog: CatalogServiceDep) -> Movie:
    return catalog.get_movie(movie_id)


@router.get("/{movie_id}/screenings", response_model=list[ScreeningResponse])
def list_movie_screenings(movie_id: int, schedule: ScheduleServiceDep) -> list[Screening]:
    return schedule.get_screenings_by_movie(movie_id)


@router.post("", response_model=MovieResponse, status_code=status.HTTP_201_CREATED)
def create_movie(request: MovieCreateRequest, catalog: CatalogServiceDep, admin: AdminUserDep) -> Movie:
    return catalog.add_movie(**request.model_dump())


@router.delete("/{movie_id}", response_model=MessageResponse)
def remove_movie(movie_id: int, catalog: CatalogServiceDep, admin: AdminUserDep) -> MessageResponse:
    catalog.remove_movie_from_schedule(movie_id)
    return MessageResponse(detail=f"Фильм #{movie_id} снят с проката")
