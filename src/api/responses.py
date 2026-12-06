"""Общие описания ответов с ошибками для параметра `responses` маршрутов.

Каждая константа — кусок словаря {код: описание}. В маршруте они собираются
через распаковку: responses={**NOT_FOUND, **VALIDATION_ERROR}.
Описание в `responses` только документирует ответ: соответствующую ошибку
действительно бросает сервис или зависимость (см. src/api/errors.py).
"""

from typing import Any

from src.dtos import ErrorResponse

ResponsesDict = dict[int | str, dict[str, Any]]


def error_response(description: str, example_detail: str) -> dict[str, Any]:
    return {
        "model": ErrorResponse,
        "description": description,
        "content": {"application/json": {"example": {"detail": example_detail}}},
    }


def success_response(status_code: int, description: str) -> ResponsesDict:
    """Успешный ответ. Схему тела FastAPI берёт из response_model маршрута."""
    return {status_code: {"description": description}}


BAD_REQUEST: ResponsesDict = {
    400: error_response("Нарушено бизнес-правило", "Нельзя создать сеанс в прошлом"),
}
UNAUTHORIZED: ResponsesDict = {
    401: error_response("Пользователь не определён: нет заголовка X-User-Id или cookie", "Требуется вход в систему"),
}
FORBIDDEN: ResponsesDict = {
    403: error_response("Недостаточно прав", "Только для администратора"),
}
NOT_FOUND: ResponsesDict = {
    404: error_response("Объект не найден", "Фильм #42 не найден"),
}
CONFLICT: ResponsesDict = {
    409: error_response("Конфликт с текущим состоянием данных", "Место 1-1 уже занято"),
}
VALIDATION_ERROR: ResponsesDict = {
    422: error_response(
        "Данные запроса не прошли проверку схемы",
        "Поле «seat_ids → 0»: неверный формат",
    ),
}

# Готовые наборы для типовых маршрутов
AUTHENTICATED: ResponsesDict = {**UNAUTHORIZED, **VALIDATION_ERROR}
ADMIN_ONLY: ResponsesDict = {**UNAUTHORIZED, **FORBIDDEN, **VALIDATION_ERROR}
