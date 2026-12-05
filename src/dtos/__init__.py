"""DTO (Data Transfer Objects) — схемы запросов и ответов API на Pydantic."""

from src.dtos.requests import (
    BookingCreateRequest,
    HallCreateRequest,
    LoginRequest,
    MovieCreateRequest,
    RegisterRequest,
    ScreeningCreateRequest,
)
from src.dtos.responses import (
    BookingResponse,
    HallResponse,
    MessageResponse,
    MovieResponse,
    ScreeningResponse,
    UserResponse,
)

__all__ = [
    "RegisterRequest",
    "LoginRequest",
    "MovieCreateRequest",
    "HallCreateRequest",
    "ScreeningCreateRequest",
    "BookingCreateRequest",
    "UserResponse",
    "MovieResponse",
    "HallResponse",
    "ScreeningResponse",
    "BookingResponse",
    "MessageResponse",
]
