import pytest

from src.services import CatalogService, NotFoundError


def test_movies_list_is_empty_at_start(catalog_service: CatalogService) -> None:
    assert catalog_service.get_movies() == []


def test_halls_list_is_empty_at_start(catalog_service: CatalogService) -> None:
    assert catalog_service.get_halls() == []


def test_add_movie_saves_movie(catalog_service: CatalogService, unit_of_work) -> None:
    movie = catalog_service.add_movie("Интерстеллар", "Космос", duration_min=169, age_limit=12)

    assert catalog_service.get_movie(movie.id) == movie
    assert catalog_service.get_movies() == [movie]
    assert unit_of_work.commit_count == 1


@pytest.mark.parametrize("movie_id", [0, -1, 999])
def test_get_unknown_movie_raises_not_found(catalog_service: CatalogService, movie_id: int) -> None:
    with pytest.raises(NotFoundError):
        catalog_service.get_movie(movie_id)


def test_remove_movie_hides_it_from_schedule(catalog_service: CatalogService, movie) -> None:
    catalog_service.remove_movie_from_schedule(movie.id)

    assert catalog_service.get_movies() == []
    # мягкое удаление: сам фильм остаётся, чтобы не потерять историю продаж
    assert catalog_service.get_movie(movie.id).is_active is False


def test_remove_unknown_movie_raises_and_does_not_commit(catalog_service: CatalogService, unit_of_work) -> None:
    with pytest.raises(NotFoundError):
        catalog_service.remove_movie_from_schedule(999)
    assert unit_of_work.commit_count == 0


def test_add_hall_saves_hall(catalog_service: CatalogService) -> None:
    hall = catalog_service.add_hall("Большой", rows=10, seats_per_row=20)

    assert catalog_service.get_hall(hall.id) == hall
    assert catalog_service.get_halls() == [hall]


def test_get_unknown_hall_raises_not_found(catalog_service: CatalogService) -> None:
    with pytest.raises(NotFoundError, match="Зал #42"):
        catalog_service.get_hall(42)
