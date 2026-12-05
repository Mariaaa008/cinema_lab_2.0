"""Общие фикстуры для всех тестов.

Принципы:
* Каждый тест получает НОВЫЕ InMemory-репозитории (фабрика создаётся заново),
  поэтому тесты не зависят друг от друга и от порядка запуска.
* Настоящая БД не используется: вместо Session — InMemory-репозитории,
  вместо транзакции — SpyUnitOfWork, который только считает commit/rollback.
* Внешние зависимости подменяются (время, почта), а внутренняя логика
  (сервисы, репозитории, проверки правил) работает по-настоящему.
"""

from collections.abc import Iterator
from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Session

from db.base import Base
from src.models import Hall, Movie, Screening, User, UserRole
from src.repositories import InMemoryRepositoryFactory
from src.services import AuthService, BookingObserver, BookingService, CatalogService, ScheduleService
from src.unit_of_work import UnitOfWork
from tests.database import create_test_engine

FIXED_NOW = datetime(2026, 12, 1, 12, 0, 0)


class SpyUnitOfWork(UnitOfWork):
    """Тестовый Unit of Work: не трогает БД, а запоминает, сколько раз был commit/rollback."""

    def __init__(self) -> None:
        self.commit_count = 0
        self.rollback_count = 0

    def commit(self) -> None:
        self.commit_count += 1

    def rollback(self) -> None:
        self.rollback_count += 1


@pytest.fixture(autouse=True)
def frozen_now(monkeypatch: pytest.MonkeyPatch) -> datetime:
    """Подменяет текущее время (внешняя зависимость) на фиксированное.

    autouse=True — действует во всех тестах, поэтому результат не зависит
    от того, в какой день и час запускаются тесты.
    """

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):  # noqa: ANN001, ANN206 — сигнатура как у datetime.now
            return FIXED_NOW if tz is None else FIXED_NOW.replace(tzinfo=tz)

    monkeypatch.setattr("src.services.schedule.datetime", FrozenDatetime)
    return FIXED_NOW


@pytest.fixture
def db_session() -> Iterator[Session]:
    """Сессия к SQLite в памяти — только для тестов SQLAlchemy-репозиториев.

    Для каждого теста создаётся новая пустая БД, после теста она удаляется.
    """
    engine = create_test_engine()
    session = Session(engine)
    yield session
    session.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def repository_factory() -> InMemoryRepositoryFactory:
    return InMemoryRepositoryFactory()


@pytest.fixture
def unit_of_work() -> SpyUnitOfWork:
    return SpyUnitOfWork()


@pytest.fixture
def auth_service(repository_factory: InMemoryRepositoryFactory, unit_of_work: SpyUnitOfWork) -> AuthService:
    return AuthService(repository_factory.create_user_repository(), unit_of_work)


@pytest.fixture
def catalog_service(repository_factory: InMemoryRepositoryFactory, unit_of_work: SpyUnitOfWork) -> CatalogService:
    return CatalogService(
        movie_repository=repository_factory.create_movie_repository(),
        hall_repository=repository_factory.create_hall_repository(),
        unit_of_work=unit_of_work,
    )


@pytest.fixture
def schedule_service(
    repository_factory: InMemoryRepositoryFactory,
    unit_of_work: SpyUnitOfWork,
    catalog_service: CatalogService,
) -> ScheduleService:
    return ScheduleService(
        catalog=catalog_service,
        screening_repository=repository_factory.create_screening_repository(),
        unit_of_work=unit_of_work,
    )


@pytest.fixture
def booking_observer() -> Mock:
    """Подписчик-заглушка: проверяем, что сервис оповещает о событиях."""
    return Mock(spec=BookingObserver)


@pytest.fixture
def booking_service(
    repository_factory: InMemoryRepositoryFactory,
    unit_of_work: SpyUnitOfWork,
    booking_observer: Mock,
) -> BookingService:
    service = BookingService(
        booking_repository=repository_factory.create_booking_repository(),
        screening_repository=repository_factory.create_screening_repository(),
        user_repository=repository_factory.create_user_repository(),
        unit_of_work=unit_of_work,
    )
    service.subscribe(booking_observer)
    return service


# ----------------------------------------------------------------- тестовые данные
@pytest.fixture
def client_user(auth_service: AuthService) -> User:
    return auth_service.register("client@test.ru", "client123")


@pytest.fixture
def other_user(auth_service: AuthService) -> User:
    return auth_service.register("other@test.ru", "other123")


@pytest.fixture
def admin_user(auth_service: AuthService) -> User:
    return auth_service.register("admin@test.ru", "admin123", UserRole.ADMIN)


@pytest.fixture
def movie(catalog_service: CatalogService) -> Movie:
    return catalog_service.add_movie("Дюна", "Фантастика", duration_min=155, age_limit=12)


@pytest.fixture
def hall(catalog_service: CatalogService) -> Hall:
    """Маленький зал 2 ряда × 3 места: места от 1-1 до 2-3."""
    return catalog_service.add_hall("Малый", rows=2, seats_per_row=3)


@pytest.fixture
def screening(schedule_service: ScheduleService, movie: Movie, hall: Hall, frozen_now: datetime) -> Screening:
    return schedule_service.create_screening(movie.id, hall.id, frozen_now + timedelta(days=1))
