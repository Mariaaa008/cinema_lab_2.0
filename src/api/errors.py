"""Глобальные обработчики ошибок.

Все ошибки API имеют один формат: {"detail": "<человекочитаемый текст>"}.

| Исключение                        | Код | Откуда                                   |
| --------------------------------- | --- | ---------------------------------------- |
| RequestValidationError            | 422 | Pydantic: запрос не прошёл проверку схемы |
| NotFoundError                     | 404 | сервис: объект не найден                 |
| ConflictError                     | 409 | сервис: место занято, email занят        |
| BusinessRuleError                 | 400 | сервис: нарушено бизнес-правило          |
| PermissionDeniedError             | 403 | сервис: чужое бронирование               |
| HTTPException (401, 403, 404 ...) | как есть | зависимости и FastAPI               |
| IntegrityError                    | 409 | БД: нарушено ограничение (без текста SQL) |
| Exception                         | 500 | непредвиденная ошибка = баг; пишется в лог |
"""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.services import BusinessRuleError, ConflictError, NotFoundError, PermissionDeniedError, ServiceError

logger = logging.getLogger("cinema.api")

STATUS_BY_ERROR: dict[type[ServiceError], int] = {
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
    BusinessRuleError: status.HTTP_400_BAD_REQUEST,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
}

REQUEST_PARTS = {"body", "query", "path", "header", "cookie"}

# Перевод самых частых ошибок Pydantic на понятный русский текст.
VALIDATION_MESSAGES: dict[str, str] = {
    "missing": "обязательное поле",
    "string_too_short": "минимальная длина — {min_length} символ(ов)",
    "string_too_long": "максимальная длина — {max_length} символ(ов)",
    "string_pattern_mismatch": "неверный формат",
    "string_type": "ожидается строка",
    "greater_than": "должно быть больше {gt}",
    "greater_than_equal": "должно быть не меньше {ge}",
    "less_than": "должно быть меньше {lt}",
    "less_than_equal": "должно быть не больше {le}",
    "int_parsing": "ожидается целое число",
    "int_type": "ожидается целое число",
    "int_from_float": "ожидается целое число",
    "datetime_parsing": "неверный формат даты и времени, пример: 2026-12-31T19:30:00",
    "datetime_from_date_parsing": "неверный формат даты и времени, пример: 2026-12-31T19:30:00",
    "datetime_type": "ожидается дата и время, пример: 2026-12-31T19:30:00",
    "too_short": "нужно не меньше {min_length} элемент(ов)",
    "too_long": "можно не больше {max_length} элемент(ов)",
    "list_type": "ожидается список",
    "json_invalid": "некорректный JSON",
    "model_attributes_type": "ожидается JSON-объект",
    "dict_type": "ожидается JSON-объект",
}


def describe_validation_error(error: dict[str, Any]) -> str:
    """Одна ошибка Pydantic -> «Поле «email»: неверный формат»."""
    template = VALIDATION_MESSAGES.get(error.get("type", ""))
    if template is not None:
        try:
            message = template.format(**error.get("ctx", {}))
        except (KeyError, IndexError):
            message = error.get("msg", "некорректное значение")
    else:
        message = str(error.get("msg", "некорректное значение")).removeprefix("Value error, ")

    if error.get("type") == "json_invalid":
        return message
    field_path = [str(part) for part in error.get("loc", ()) if part not in REQUEST_PARTS]
    if not field_path:
        return message
    return f"Поле «{' → '.join(field_path)}»: {message}"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        detail = "; ".join(describe_validation_error(item) for item in error.errors())
        return JSONResponse(
            status_code=422,  # константа HTTP_422_... в новых Starlette переименована
            content={"detail": detail or "Некорректный запрос"},
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, error: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content={"detail": str(error.detail)},
            headers=getattr(error, "headers", None),
        )

    @app.exception_handler(ServiceError)
    async def handle_service_error(request: Request, error: ServiceError) -> JSONResponse:
        status_code = STATUS_BY_ERROR.get(type(error), status.HTTP_400_BAD_REQUEST)
        return JSONResponse(status_code=status_code, content={"detail": str(error)})

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(request: Request, error: IntegrityError) -> JSONResponse:
        logger.warning("Нарушено ограничение БД: %s", error.orig)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "Конфликт данных: такая запись уже существует или связана с другими"},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
        # Страховка: сюда не должен попадать ни один предусмотренный сценарий.
        logger.exception("Непредвиденная ошибка при обработке %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Внутренняя ошибка сервера. Попробуйте позже"},
        )
