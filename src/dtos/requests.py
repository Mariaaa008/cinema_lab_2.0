"""Схемы ВХОДЯЩИХ данных. Pydantic проверяет их до того, как данные попадут в сервисы."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
SEAT_ID_PATTERN = r"^\d+-\d+$"

SeatId = Annotated[str, Field(pattern=SEAT_ID_PATTERN, examples=["1-5"])]


class RegisterRequest(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255, examples=["user@mail.ru"])
    password: str = Field(min_length=4, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class MovieCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=5000)
    duration_min: int = Field(gt=0, le=600, description="Длительность в минутах")
    age_limit: int = Field(ge=0, le=18, description="Возрастное ограничение")


class HallCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    rows: int = Field(gt=0, le=50)
    seats_per_row: int = Field(gt=0, le=50)


class ScreeningCreateRequest(BaseModel):
    movie_id: int = Field(gt=0)
    hall_id: int = Field(gt=0)
    start_time: datetime = Field(examples=["2026-12-31T19:30:00"])


class BookingCreateRequest(BaseModel):
    screening_id: int = Field(gt=0)
    seat_ids: list[SeatId] = Field(min_length=1, examples=[["1-1", "1-2"]])
