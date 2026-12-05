"""Исключения сервисного слоя.

Сервисы не знают про HTTP: они бросают эти исключения,
а FastAPI превращает их в коды ответа (см. src/api/errors.py).
"""


class ServiceError(Exception):
    """Базовая ошибка бизнес-логики."""


class NotFoundError(ServiceError):
    """Объект не найден (HTTP 404)."""


class ConflictError(ServiceError):
    """Конфликт с текущим состоянием: место занято, email занят (HTTP 409)."""


class BusinessRuleError(ServiceError):
    """Нарушено бизнес-правило (HTTP 400)."""


class PermissionDeniedError(ServiceError):
    """Действие запрещено для этого пользователя (HTTP 403)."""
