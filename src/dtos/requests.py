"""Схемы ВХОДЯЩИХ данных.

Pydantic проверяет их до того, как данные попадут в сервисы:
* Field — статические ограничения (длина, диапазон, шаблон), описание и примеры для OpenAPI;
* field_validator — логика одного поля (обрезать пробелы, запретить пустую строку);
* model_validator — правила, связывающие несколько полей.
Ошибки валидации превращаются в ответ 422 с понятным текстом (см. src/api/errors.py).
"""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, field_validator, model_validator

from src.models.booking import MAX_SEATS_PER_BOOKING

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
SEAT_ID_PATTERN = r"^\d+-\d+$"
# Столбцы id в PostgreSQL имеют тип INTEGER: большее число вызвало бы ошибку БД (500).
MAX_ID = 2_147_483_647
ALLOWED_AGE_LIMITS = (0, 6, 12, 16, 18)

SeatId = Annotated[
    str,
    Field(pattern=SEAT_ID_PATTERN, description="Место в формате «ряд-место»", examples=["1-5"]),
]


def strip_and_require_text(value: str) -> str:
    """Обрезает пробелы по краям и запрещает строку только из пробелов."""
    stripped = value.strip()
    if not stripped:
        raise ValueError("не может состоять только из пробелов")
    return stripped


def lowercase_email(value: object) -> object:
    return value.strip().lower() if isinstance(value, str) else value


# ------------------------------------------------------------------ авторизация
class RegisterRequest(BaseModel):
    email: str = Field(
        pattern=EMAIL_PATTERN,
        max_length=255,
        description="Email пользователя; приводится к нижнему регистру",
        examples=["user@mail.ru"],
    )
    password: str = Field(
        min_length=4,
        max_length=128,
        description="Пароль, от 4 до 128 символов",
        examples=["qwerty123"],
    )

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return lowercase_email(value)

    @model_validator(mode="after")
    def check_password_differs_from_email(self) -> "RegisterRequest":
        login = self.email.split("@")[0]
        if self.password.lower() in (self.email, login):
            raise ValueError("Пароль не должен совпадать с email или его частью до «@»")
        return self


class LoginRequest(BaseModel):
    email: str = Field(
        pattern=EMAIL_PATTERN,
        max_length=255,
        description="Email, указанный при регистрации",
        examples=["admin@cinema.local"],
    )
    password: str = Field(min_length=1, max_length=128, description="Пароль", examples=["admin123"])

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return lowercase_email(value)


# ------------------------------------------------------------------ каталог
class MovieCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255, description="Название фильма", examples=["Дюна: Часть вторая"])
    description: str = Field(
        default="",
        max_length=5000,
        description="Краткое описание",
        examples=["Продолжение истории Пола Атрейдеса"],
    )
    duration_min: int = Field(gt=0, le=600, description="Длительность в минутах, от 1 до 600", examples=[166])
    age_limit: int = Field(
        ge=0,
        le=18,
        description="Возрастное ограничение: 0, 6, 12, 16 или 18",
        examples=[12],
    )

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        return strip_and_require_text(value)

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        return value.strip()

    @field_validator("age_limit")
    @classmethod
    def check_age_rating(cls, value: int) -> int:
        if value not in ALLOWED_AGE_LIMITS:
            allowed = ", ".join(str(age) for age in ALLOWED_AGE_LIMITS)
            raise ValueError(f"допустимые значения: {allowed}")
        return value


class HallCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="Название зала", examples=["Зал 1 (IMAX)"])
    rows: int = Field(gt=0, le=50, description="Количество рядов, от 1 до 50", examples=[10])
    seats_per_row: int = Field(gt=0, le=50, description="Мест в ряду, от 1 до 50", examples=[15])

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return strip_and_require_text(value)


class ScreeningCreateRequest(BaseModel):
    movie_id: int = Field(gt=0, le=MAX_ID, description="ID фильма", examples=[1])
    hall_id: int = Field(gt=0, le=MAX_ID, description="ID зала", examples=[1])
    start_time: datetime = Field(
        description="Начало сеанса (локальное время); не может быть в прошлом",
        examples=["2026-12-31T19:30:00"],
    )

    @field_validator("start_time")
    @classmethod
    def drop_seconds(cls, value: datetime) -> datetime:
        """Сеансы начинаются в целую минуту."""
        return value.replace(second=0, microsecond=0)


# ------------------------------------------------------------------ бронирование
class BookingCreateRequest(BaseModel):
    screening_id: int = Field(gt=0, le=MAX_ID, description="ID сеанса", examples=[1])
    seat_ids: list[SeatId] = Field(
        min_length=1,
        max_length=MAX_SEATS_PER_BOOKING,
        description=f"Выбранные места, от 1 до {MAX_SEATS_PER_BOOKING} за одну покупку",
        examples=[["1-1", "1-2"]],
    )

    @model_validator(mode="after")
    def check_seats_are_unique(self) -> "BookingCreateRequest":
        duplicates = sorted({seat for seat in self.seat_ids if self.seat_ids.count(seat) > 1})
        if duplicates:
            raise ValueError(f"Места указаны повторно: {', '.join(duplicates)}")
        return self
