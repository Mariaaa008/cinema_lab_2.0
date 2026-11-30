# src/repositories/screening.py
from abc import ABC, abstractmethod
from typing import Optional, List, Any
from sqlalchemy.orm import Session
from sqlalchemy import select

from src.models import Screening
from src.mappers import ScreeningMapper
from db.models import DBScreening


# ========== АБСТРАКТНЫЙ РЕПОЗИТОРИЙ ==========
class ScreeningRepository(ABC):
    """Абстрактный репозиторий для работы с сеансами."""

    @abstractmethod
    def get(self, entity_id: int) -> Optional[Screening]:
        pass

    @abstractmethod
    def get_all(self) -> List[Screening]:
        pass

    @abstractmethod
    def add(self, entity: Screening) -> Screening:
        pass

    @abstractmethod
    def update(self, entity_id: int, **kwargs: Any) -> Optional[Screening]:
        pass

    @abstractmethod
    def delete(self, entity_id: int) -> bool:
        pass

    @abstractmethod
    def get_screenings_by_movie(self, movie_id: int) -> List[Screening]:
        pass


# ========== INMEMORY РЕАЛИЗАЦИЯ ==========
class InMemoryScreeningRepository(ScreeningRepository):
    """InMemory-реализация репозитория сеансов."""

    def __init__(self) -> None:
        self._screenings: dict[int, Screening] = {}
        self._next_id: int = 1

    def get(self, entity_id: int) -> Optional[Screening]:
        return self._screenings.get(entity_id)

    def get_all(self) -> List[Screening]:
        return list(self._screenings.values())

    def add(self, entity: Screening) -> Screening:
        entity.id = self._next_id
        self._next_id += 1
        self._screenings[entity.id] = entity
        return entity

    def update(self, entity_id: int, **kwargs: Any) -> Optional[Screening]:
        screening = self._screenings.get(entity_id)
        if screening:
            for key, value in kwargs.items():
                setattr(screening, key, value)
        return screening

    def delete(self, entity_id: int) -> bool:
        if entity_id in self._screenings:
            del self._screenings[entity_id]
            return True
        return False

    def get_screenings_by_movie(self, movie_id: int) -> List[Screening]:
        return [s for s in self._screenings.values() if s.movie_id == movie_id]


# ========== SQLALCHEMY РЕАЛИЗАЦИЯ ==========
class SQLAlchemyScreeningRepository(ScreeningRepository):
    """SQLAlchemy-реализация репозитория сеансов."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, entity_id: int) -> Optional[Screening]:
        db_screening = self.session.get(DBScreening, entity_id)
        return ScreeningMapper.to_domain(db_screening) if db_screening else None

    def get_all(self) -> List[Screening]:
        db_screenings = self.session.scalars(select(DBScreening)).all()
        return [ScreeningMapper.to_domain(s) for s in db_screenings]

    def add(self, entity: Screening) -> Screening:
        db_screening = ScreeningMapper.to_db(entity)
        self.session.add(db_screening)
        self.session.commit()
        self.session.refresh(db_screening)
        return ScreeningMapper.to_domain(db_screening)

    def update(self, entity_id: int, **kwargs: Any) -> Optional[Screening]:
        screening = self.get(entity_id)
        if not screening:
            return None
        for key, value in kwargs.items():
            setattr(screening, key, value)
        db_screening = ScreeningMapper.to_db(screening)
        self.session.merge(db_screening)
        self.session.commit()
        return screening

    def delete(self, entity_id: int) -> bool:
        db_screening = self.session.get(DBScreening, entity_id)
        if db_screening:
            self.session.delete(db_screening)
            self.session.commit()
            return True
        return False

    def get_screenings_by_movie(self, movie_id: int) -> List[Screening]:
        db_screenings = self.session.scalars(
            select(DBScreening).where(DBScreening.movie_id == movie_id)
        ).all()
        return [ScreeningMapper.to_domain(s) for s in db_screenings]