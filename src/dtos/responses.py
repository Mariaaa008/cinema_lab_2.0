"""Схемы ИСХОДЯЩИХ данных. Используются как response_model в маршрутах FastAPI.

from_attributes=True позволяет строить ответ прямо из доменных dataclass-моделей,
а поля, которых нет в схеме (например, пароль пользователя), в ответ не попадут.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from src.models import SeatStatus, UserRole


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    role: UserRole


class MovieResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    duration_min: int
    age_limit: int
    is_active: bool


class HallResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    rows: int
    seats_per_row: int


class ScreeningResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    movie_id: int
    hall_id: int
    start_time: datetime
    seat_map: dict[str, SeatStatus]


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    screening_id: int
    seats: list[str]
    qr_code: str
    created_at: datetime


class MessageResponse(BaseModel):
    detail: str
