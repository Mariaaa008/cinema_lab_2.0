from datetime import datetime, timedelta

import pytest

from src.models import SeatStatus
from src.services import BusinessRuleError, NotFoundError, ScheduleService


def test_screenings_list_is_empty_at_start(schedule_service: ScheduleService) -> None:
    assert schedule_service.get_screenings() == []


def test_create_screening_builds_free_seat_map(schedule_service: ScheduleService, screening) -> None:
    assert len(screening.seat_map) == 2 * 3
    assert set(screening.seat_map) == {"1-1", "1-2", "1-3", "2-1", "2-2", "2-3"}
    assert all(status == SeatStatus.FREE for status in screening.seat_map.values())


@pytest.mark.parametrize(
    ("rows", "seats_per_row"),
    [(1, 1), (1, 50), (50, 1), (50, 50)],  # минимальный и максимальный размер зала
)
def test_seat_map_size_on_hall_boundaries(
    schedule_service: ScheduleService, catalog_service, movie, frozen_now: datetime, rows: int, seats_per_row: int
) -> None:
    hall = catalog_service.add_hall("Граничный", rows=rows, seats_per_row=seats_per_row)

    screening = schedule_service.create_screening(movie.id, hall.id, frozen_now + timedelta(hours=1))

    assert len(screening.seat_map) == rows * seats_per_row
    assert "1-1" in screening.seat_map
    assert f"{rows}-{seats_per_row}" in screening.seat_map


@pytest.mark.parametrize(
    "offset",
    [timedelta(0), timedelta(seconds=1), timedelta(days=365)],  # ровно «сейчас» — ещё можно
)
def test_create_screening_now_or_in_future_is_allowed(
    schedule_service: ScheduleService, movie, hall, frozen_now: datetime, offset: timedelta
) -> None:
    screening = schedule_service.create_screening(movie.id, hall.id, frozen_now + offset)

    assert screening.id is not None


@pytest.mark.parametrize("offset", [timedelta(seconds=1), timedelta(days=1)])
def test_create_screening_in_past_raises(
    schedule_service: ScheduleService, movie, hall, frozen_now: datetime, unit_of_work, offset: timedelta
) -> None:
    commits_before = unit_of_work.commit_count

    with pytest.raises(BusinessRuleError, match="в прошлом"):
        schedule_service.create_screening(movie.id, hall.id, frozen_now - offset)
    assert unit_of_work.commit_count == commits_before


def test_create_screening_for_unknown_movie_raises(schedule_service: ScheduleService, hall, frozen_now) -> None:
    with pytest.raises(NotFoundError, match="Фильм"):
        schedule_service.create_screening(999, hall.id, frozen_now + timedelta(days=1))


def test_create_screening_for_unknown_hall_raises(schedule_service: ScheduleService, movie, frozen_now) -> None:
    with pytest.raises(NotFoundError, match="Зал"):
        schedule_service.create_screening(movie.id, 999, frozen_now + timedelta(days=1))


def test_get_screenings_by_movie(schedule_service: ScheduleService, screening, movie) -> None:
    assert schedule_service.get_screenings_by_movie(movie.id) == [screening]
    with pytest.raises(NotFoundError):
        schedule_service.get_screenings_by_movie(999)


def test_delete_screening_without_tickets(schedule_service: ScheduleService, screening) -> None:
    schedule_service.delete_screening(screening.id)

    with pytest.raises(NotFoundError):
        schedule_service.get_screening(screening.id)


def test_delete_screening_with_sold_tickets_is_forbidden(
    schedule_service: ScheduleService, booking_service, screening, client_user
) -> None:
    booking_service.book_seats(client_user.id, screening.id, ["1-1"])

    with pytest.raises(BusinessRuleError, match="проданы билеты"):
        schedule_service.delete_screening(screening.id)
    assert schedule_service.get_screening(screening.id) is not None


def test_delete_unknown_screening_raises(schedule_service: ScheduleService) -> None:
    with pytest.raises(NotFoundError):
        schedule_service.delete_screening(999)
