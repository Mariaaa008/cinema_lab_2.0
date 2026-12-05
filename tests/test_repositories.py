"""Тесты SQLAlchemy-репозиториев на SQLite в памяти (фикстура db_session из conftest.py).

Проверяем, что репозитории правильно сохраняют и читают данные через ORM
и мапперы, а Unit of Work действительно откатывает изменения.
PostgreSQL не нужен: каждый тест получает новую пустую БД в памяти.
"""

from datetime import datetime

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models import Booking, Hall, Movie, Screening, SeatStatus, User, UserRole
from src.repositories import SQLAlchemyRepositoryFactory
from src.services import BookingService
from src.unit_of_work import SQLAlchemyUnitOfWork

START_TIME = datetime(2026, 12, 31, 19, 30)


@pytest.fixture
def sql_factory(db_session: Session) -> SQLAlchemyRepositoryFactory:
    return SQLAlchemyRepositoryFactory(db_session)


@pytest.fixture
def saved_screening(sql_factory: SQLAlchemyRepositoryFactory) -> Screening:
    movie = sql_factory.create_movie_repository().add(
        Movie(id=None, title="Дюна", description="", duration_min=155, age_limit=12)
    )
    hall = sql_factory.create_hall_repository().add(Hall(id=None, name="Малый", rows=1, seats_per_row=2))
    seat_map = {"1-1": SeatStatus.FREE, "1-2": SeatStatus.FREE}
    return sql_factory.create_screening_repository().add(
        Screening(id=None, movie_id=movie.id, hall_id=hall.id, start_time=START_TIME, seat_map=seat_map)
    )


# ------------------------------------------------------------- пользователи
def test_user_repository_saves_and_finds_user(sql_factory: SQLAlchemyRepositoryFactory) -> None:
    repository = sql_factory.create_user_repository()

    saved = repository.add(User(id=None, email="a@b.ru", password="1234", role=UserRole.ADMIN))

    assert saved.id is not None
    assert repository.get(saved.id) == saved
    assert repository.get_by_email("a@b.ru").role == UserRole.ADMIN


def test_user_repository_returns_none_for_unknown(sql_factory: SQLAlchemyRepositoryFactory) -> None:
    repository = sql_factory.create_user_repository()

    assert repository.get(999) is None
    assert repository.get_by_email("nobody@b.ru") is None
    assert repository.get_all() == []


def test_duplicate_email_is_rejected_by_database(sql_factory: SQLAlchemyRepositoryFactory) -> None:
    repository = sql_factory.create_user_repository()
    repository.add(User(id=None, email="a@b.ru", password="1234"))

    with pytest.raises(IntegrityError):
        repository.add(User(id=None, email="a@b.ru", password="5678"))


# ------------------------------------------------------------- фильмы
def test_inactive_movie_is_not_in_active_list(sql_factory: SQLAlchemyRepositoryFactory) -> None:
    repository = sql_factory.create_movie_repository()
    shown = repository.add(Movie(id=None, title="В прокате", description="", duration_min=90, age_limit=0))
    hidden = repository.add(Movie(id=None, title="Снят", description="", duration_min=90, age_limit=0))

    repository.update(hidden.id, is_active=False)

    assert [movie.id for movie in repository.get_active_movies()] == [shown.id]
    assert repository.get(hidden.id).is_active is False


# ------------------------------------------------------------- сеансы
def test_screening_seat_map_is_stored_as_enum(
    sql_factory: SQLAlchemyRepositoryFactory, saved_screening: Screening, db_session: Session
) -> None:
    db_session.expire_all()  # читаем заново из БД, а не из кэша сессии

    loaded = sql_factory.create_screening_repository().get(saved_screening.id)

    assert loaded.seat_map == {"1-1": SeatStatus.FREE, "1-2": SeatStatus.FREE}
    assert loaded.start_time == START_TIME


def test_screening_seat_map_update_is_persisted(
    sql_factory: SQLAlchemyRepositoryFactory, saved_screening: Screening, db_session: Session
) -> None:
    repository = sql_factory.create_screening_repository()
    new_map = {"1-1": SeatStatus.BOOKED, "1-2": SeatStatus.FREE}

    repository.update(saved_screening.id, seat_map=new_map)
    db_session.expire_all()

    assert repository.get(saved_screening.id).seat_map == new_map


def test_screenings_by_movie(sql_factory: SQLAlchemyRepositoryFactory, saved_screening: Screening) -> None:
    repository = sql_factory.create_screening_repository()

    assert [s.id for s in repository.get_screenings_by_movie(saved_screening.movie_id)] == [saved_screening.id]
    assert repository.get_screenings_by_movie(999) == []


# ------------------------------------------------------------- бронирования
def test_booking_repository_add_find_and_delete(
    sql_factory: SQLAlchemyRepositoryFactory, saved_screening: Screening
) -> None:
    user = sql_factory.create_user_repository().add(User(id=None, email="a@b.ru", password="1234"))
    repository = sql_factory.create_booking_repository()

    booking = repository.add(
        Booking(id=None, user_id=user.id, screening_id=saved_screening.id, seats=["1-1", "1-2"], qr_code="CODE")
    )

    assert repository.get_by_user(user.id)[0].seats == ["1-1", "1-2"]
    assert repository.delete(booking.id) is True
    assert repository.delete(booking.id) is False
    assert repository.get_by_user(user.id) == []


# ------------------------------------------------------------- Unit of Work с настоящей сессией
def test_unit_of_work_rolls_back_on_error(sql_factory: SQLAlchemyRepositoryFactory, db_session: Session) -> None:
    repository = sql_factory.create_user_repository()

    with pytest.raises(ValueError), SQLAlchemyUnitOfWork(db_session):
        repository.add(User(id=None, email="rollback@b.ru", password="1234"))
        raise ValueError("ошибка посреди операции")

    assert repository.get_by_email("rollback@b.ru") is None


def test_booking_service_saves_seats_and_booking_in_one_transaction(
    sql_factory: SQLAlchemyRepositoryFactory, saved_screening: Screening, db_session: Session
) -> None:
    user = sql_factory.create_user_repository().add(User(id=None, email="a@b.ru", password="1234"))
    service = BookingService(
        booking_repository=sql_factory.create_booking_repository(),
        screening_repository=sql_factory.create_screening_repository(),
        user_repository=sql_factory.create_user_repository(),
        unit_of_work=SQLAlchemyUnitOfWork(db_session),
    )

    service.book_seats(user.id, saved_screening.id, ["1-2"])
    db_session.expire_all()

    screening = sql_factory.create_screening_repository().get(saved_screening.id)
    assert screening.seat_map["1-2"] == SeatStatus.BOOKED
    assert len(sql_factory.create_booking_repository().get_by_user(user.id)) == 1
