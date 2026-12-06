"""Схемы ИСХОДЯЩИХ данных. Используются как response_model в маршрутах FastAPI.

from_attributes=True позволяет строить ответ прямо из доменных dataclass-моделей,
а поля, которых нет в схеме (например, пароль пользователя), в ответ не попадут.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from src.models import SeatStatus, UserRole


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="ID пользователя", examples=[1])
    email: str = Field(description="Email", examples=["user@mail.ru"])
    role: UserRole = Field(description="Роль: client или admin", examples=["client"])


class MovieResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="ID фильма", examples=[1])
    title: str = Field(description="Название", examples=["Дюна: Часть вторая"])
    description: str | None = Field(description="Описание", examples=["Продолжение истории Пола Атрейдеса"])
    duration_min: int = Field(description="Длительность в минутах", examples=[166])
    age_limit: int = Field(description="Возрастное ограничение", examples=[12])
    is_active: bool = Field(description="Фильм в прокате", examples=[True])


class HallResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="ID зала", examples=[1])
    name: str = Field(description="Название зала", examples=["Зал 1 (IMAX)"])
    rows: int = Field(description="Количество рядов", examples=[10])
    seats_per_row: int = Field(description="Мест в ряду", examples=[15])


class ScreeningResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="ID сеанса", examples=[1])
    movie_id: int = Field(description="ID фильма", examples=[1])
    hall_id: int = Field(description="ID зала", examples=[1])
    start_time: datetime = Field(description="Начало сеанса", examples=["2026-12-31T19:30:00"])
    seat_map: dict[str, SeatStatus] = Field(
        description="Карта мест: «ряд-место» → free / booked",
        examples=[{"1-1": "free", "1-2": "booked"}],
    )


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="ID бронирования", examples=[1])
    user_id: int = Field(description="ID покупателя", examples=[2])
    screening_id: int = Field(description="ID сеанса", examples=[1])
    seats: list[str] = Field(description="Купленные места", examples=[["1-1", "1-2"]])
    qr_code: str = Field(
        description="Код билета (зашифрован в QR-коде)",
        examples=["CINEMA|USER:2|SCREENING:1|SEATS:1-1,1-2"],
    )
    created_at: datetime = Field(description="Время покупки", examples=["2026-12-05T20:30:00"])


class ErrorResponse(BaseModel):
    """Единый формат всех ошибок API."""

    detail: str = Field(description="Человекочитаемое описание ошибки", examples=["Фильм #42 не найден"])
