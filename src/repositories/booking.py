# src/repositories/booking.py
from abc import ABC, abstractmethod
from typing import Optional, List, Any
from sqlalchemy.orm import Session
from sqlalchemy import select

from src.models import Booking
from src.mappers import BookingMapper
from db.models import DBBooking


# ========== АБСТРАКТНЫЙ РЕПОЗИТОРИЙ ==========
class BookingRepository(ABC):
    """Абстрактный репозиторий для работы с бронированиями."""

    @abstractmethod
    def get(self, entity_id: int) -> Optional[Booking]:
        pass

    @abstractmethod
    def get_all(self) -> List[Booking]:
        pass

    @abstractmethod
    def add(self, entity: Booking) -> Booking:
        pass

    @abstractmethod
    def update(self, entity_id: int, **kwargs: Any) -> Optional[Booking]:
        pass

    @abstractmethod
    def delete(self, entity_id: int) -> bool:
        pass

    @abstractmethod
    def get_by_user(self, user_id: int) -> List[Booking]:
        pass


# ========== INMEMORY РЕАЛИЗАЦИЯ ==========
class InMemoryBookingRepository(BookingRepository):
    """InMemory-реализация репозитория бронирований."""

    def __init__(self) -> None:
        self._bookings: dict[int, Booking] = {}
        self._next_id: int = 1

    def get(self, entity_id: int) -> Optional[Booking]:
        return self._bookings.get(entity_id)

    def get_all(self) -> List[Booking]:
        return list(self._bookings.values())

    def add(self, entity: Booking) -> Booking:
        entity.id = self._next_id
        self._next_id += 1
        self._bookings[entity.id] = entity
        return entity

    def update(self, entity_id: int, **kwargs: Any) -> Optional[Booking]:
        booking = self._bookings.get(entity_id)
        if booking:
            for key, value in kwargs.items():
                setattr(booking, key, value)
        return booking

    def delete(self, entity_id: int) -> bool:
        if entity_id in self._bookings:
            del self._bookings[entity_id]
            return True
        return False

    def get_by_user(self, user_id: int) -> List[Booking]:
        return [b for b in self._bookings.values() if b.user_id == user_id]


# ========== SQLALCHEMY РЕАЛИЗАЦИЯ ==========
class SQLAlchemyBookingRepository(BookingRepository):
    """SQLAlchemy-реализация репозитория бронирований."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, entity_id: int) -> Optional[Booking]:
        db_booking = self.session.get(DBBooking, entity_id)
        return BookingMapper.to_domain(db_booking) if db_booking else None

    def get_all(self) -> List[Booking]:
        db_bookings = self.session.scalars(select(DBBooking)).all()
        return [BookingMapper.to_domain(b) for b in db_bookings]

    def add(self, entity: Booking) -> Booking:
        db_booking = BookingMapper.to_db(entity)
        self.session.add(db_booking)
        self.session.commit()
        self.session.refresh(db_booking)
        return BookingMapper.to_domain(db_booking)

    def update(self, entity_id: int, **kwargs: Any) -> Optional[Booking]:
        booking = self.get(entity_id)
        if not booking:
            return None
        for key, value in kwargs.items():
            setattr(booking, key, value)
        db_booking = BookingMapper.to_db(booking)
        self.session.merge(db_booking)
        self.session.commit()
        return booking

    def delete(self, entity_id: int) -> bool:
        db_booking = self.session.get(DBBooking, entity_id)
        if db_booking:
            self.session.delete(db_booking)
            self.session.commit()
            return True
        return False

    def get_by_user(self, user_id: int) -> List[Booking]:
        db_bookings = self.session.scalars(
            select(DBBooking).where(DBBooking.user_id == user_id)
        ).all()
        return [BookingMapper.to_domain(b) for b in db_bookings]