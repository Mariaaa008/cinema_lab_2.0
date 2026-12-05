"""GoF: Abstract Factory — фабрика семейства репозиториев.

Обоснование: у проекта два семейства репозиториев (InMemory и SQLAlchemy).
Их нельзя смешивать: все SQLAlchemy-репозитории одной операции обязаны
работать с ОДНОЙ сессией (иначе Unit of Work не охватит все изменения).
Фабрика гарантирует, что сервисы получают согласованный набор репозиториев,
а код сервисов не зависит от того, какое хранилище используется.
"""

from abc import ABC, abstractmethod

from sqlalchemy.orm import Session

from src.repositories.booking import BookingRepository, InMemoryBookingRepository, SQLAlchemyBookingRepository
from src.repositories.hall import HallRepository, InMemoryHallRepository, SQLAlchemyHallRepository
from src.repositories.movie import InMemoryMovieRepository, MovieRepository, SQLAlchemyMovieRepository
from src.repositories.screening import (
    InMemoryScreeningRepository,
    ScreeningRepository,
    SQLAlchemyScreeningRepository,
)
from src.repositories.user import InMemoryUserRepository, SQLAlchemyUserRepository, UserRepository


class RepositoryFactory(ABC):
    """Абстрактная фабрика репозиториев."""

    @abstractmethod
    def create_user_repository(self) -> UserRepository:
        pass

    @abstractmethod
    def create_movie_repository(self) -> MovieRepository:
        pass

    @abstractmethod
    def create_hall_repository(self) -> HallRepository:
        pass

    @abstractmethod
    def create_screening_repository(self) -> ScreeningRepository:
        pass

    @abstractmethod
    def create_booking_repository(self) -> BookingRepository:
        pass


class SQLAlchemyRepositoryFactory(RepositoryFactory):
    """Создаёт SQLAlchemy-репозитории, разделяющие одну сессию."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_user_repository(self) -> UserRepository:
        return SQLAlchemyUserRepository(self.session)

    def create_movie_repository(self) -> MovieRepository:
        return SQLAlchemyMovieRepository(self.session)

    def create_hall_repository(self) -> HallRepository:
        return SQLAlchemyHallRepository(self.session)

    def create_screening_repository(self) -> ScreeningRepository:
        return SQLAlchemyScreeningRepository(self.session)

    def create_booking_repository(self) -> BookingRepository:
        return SQLAlchemyBookingRepository(self.session)


class InMemoryRepositoryFactory(RepositoryFactory):
    """Создаёт InMemory-репозитории (по одному экземпляру на фабрику)."""

    def __init__(self) -> None:
        self._user_repository = InMemoryUserRepository()
        self._movie_repository = InMemoryMovieRepository()
        self._hall_repository = InMemoryHallRepository()
        self._screening_repository = InMemoryScreeningRepository()
        self._booking_repository = InMemoryBookingRepository()

    def create_user_repository(self) -> UserRepository:
        return self._user_repository

    def create_movie_repository(self) -> MovieRepository:
        return self._movie_repository

    def create_hall_repository(self) -> HallRepository:
        return self._hall_repository

    def create_screening_repository(self) -> ScreeningRepository:
        return self._screening_repository

    def create_booking_repository(self) -> BookingRepository:
        return self._booking_repository
