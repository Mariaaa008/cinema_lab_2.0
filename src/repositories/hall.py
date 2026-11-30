# src/repositories/hall.py
from abc import ABC, abstractmethod
from typing import Optional, List, Any
from sqlalchemy.orm import Session
from sqlalchemy import select

from src.models import Hall
from src.mappers import HallMapper
from db.models import DBHall


# ========== АБСТРАКТНЫЙ РЕПОЗИТОРИЙ ==========
class HallRepository(ABC):
    """Абстрактный репозиторий для работы с залами."""

    @abstractmethod
    def get(self, entity_id: int) -> Optional[Hall]:
        pass

    @abstractmethod
    def get_all(self) -> List[Hall]:
        pass

    @abstractmethod
    def add(self, entity: Hall) -> Hall:
        pass

    @abstractmethod
    def update(self, entity_id: int, **kwargs: Any) -> Optional[Hall]:
        pass

    @abstractmethod
    def delete(self, entity_id: int) -> bool:
        pass


# ========== INMEMORY РЕАЛИЗАЦИЯ ==========
class InMemoryHallRepository(HallRepository):
    """InMemory-реализация репозитория залов."""

    def __init__(self) -> None:
        self._halls: dict[int, Hall] = {}
        self._next_id: int = 1

    def get(self, entity_id: int) -> Optional[Hall]:
        return self._halls.get(entity_id)

    def get_all(self) -> List[Hall]:
        return list(self._halls.values())

    def add(self, entity: Hall) -> Hall:
        entity.id = self._next_id
        self._next_id += 1
        self._halls[entity.id] = entity
        return entity

    def update(self, entity_id: int, **kwargs: Any) -> Optional[Hall]:
        hall = self._halls.get(entity_id)
        if hall:
            for key, value in kwargs.items():
                setattr(hall, key, value)
        return hall

    def delete(self, entity_id: int) -> bool:
        if entity_id in self._halls:
            del self._halls[entity_id]
            return True
        return False


# ========== SQLALCHEMY РЕАЛИЗАЦИЯ ==========
class SQLAlchemyHallRepository(HallRepository):
    """SQLAlchemy-реализация репозитория залов."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, entity_id: int) -> Optional[Hall]:
        db_hall = self.session.get(DBHall, entity_id)
        return HallMapper.to_domain(db_hall) if db_hall else None

    def get_all(self) -> List[Hall]:
        db_halls = self.session.scalars(select(DBHall)).all()
        return [HallMapper.to_domain(h) for h in db_halls]

    def add(self, entity: Hall) -> Hall:
        db_hall = HallMapper.to_db(entity)
        self.session.add(db_hall)
        self.session.commit()
        self.session.refresh(db_hall)
        return HallMapper.to_domain(db_hall)

    def update(self, entity_id: int, **kwargs: Any) -> Optional[Hall]:
        hall = self.get(entity_id)
        if not hall:
            return None
        for key, value in kwargs.items():
            setattr(hall, key, value)
        db_hall = HallMapper.to_db(hall)
        self.session.merge(db_hall)
        self.session.commit()
        return hall

    def delete(self, entity_id: int) -> bool:
        db_hall = self.session.get(DBHall, entity_id)
        if db_hall:
            self.session.delete(db_hall)
            self.session.commit()
            return True
        return False