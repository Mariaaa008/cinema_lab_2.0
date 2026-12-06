"""Параметры пути с описанием, примерами и ограничениями для OpenAPI."""

from typing import Annotated

from fastapi import Path

from src.dtos.requests import MAX_ID


def id_path(description: str) -> object:
    return Path(gt=0, le=MAX_ID, description=description, examples=[1])


MovieId = Annotated[int, id_path("ID фильма")]
HallId = Annotated[int, id_path("ID зала")]
ScreeningId = Annotated[int, id_path("ID сеанса")]
BookingId = Annotated[int, id_path("ID бронирования")]
