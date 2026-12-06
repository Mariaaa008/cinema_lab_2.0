"""Единая точка входа: python main.py

1. Применяет миграции Alembic (создаёт таблицы, если их нет).
2. Создаёт администратора из переменных окружения ADMIN_EMAIL / ADMIN_PASSWORD.
3. Поднимает FastAPI-сервер (веб-интерфейс + REST API /api/v1 + Swagger на /docs).
"""

import os
from pathlib import Path

import uvicorn
from alembic.config import Config
from fastapi import FastAPI

from alembic import command
from db.session import SessionLocal
from src.api.errors import register_exception_handlers
from src.api.routers import api_routers
from src.repositories import SQLAlchemyRepositoryFactory
from src.services import AuthService
from src.unit_of_work import SQLAlchemyUnitOfWork
from src.web.routes import router as web_router

PROJECT_ROOT = Path(__file__).resolve().parent


API_PREFIX = "/api/v1"

API_DESCRIPTION = """
Бронирование билетов в кинотеатр.

* **Веб-интерфейс** — `/`
* **REST API** — `/api/v1/...`
* **Документация** — Swagger UI `/docs`, ReDoc `/redoc`, схема `/openapi.json`

### Как авторизоваться в API
1. `POST /api/v1/auth/register` или `POST /api/v1/auth/login` — получить `id` пользователя.
2. Передавать этот `id` в заголовке `X-User-Id` (в Swagger — поле *X-User-Id* у запроса).

### Формат ошибок
Любая ошибка возвращается одинаково: `{"detail": "понятное описание"}`.

| Код | Когда |
| --- | --- |
| 400 | нарушено бизнес-правило (сеанс в прошлом, места нет в зале) |
| 401 | пользователь не указан или неверный пароль |
| 403 | нет прав (не администратор, чужое бронирование) |
| 404 | объект не найден |
| 409 | конфликт (место уже занято, email уже зарегистрирован) |
| 422 | запрос не прошёл валидацию (в `detail` указано поле) |
"""

OPENAPI_TAGS = [
    {"name": "Авторизация", "description": "Регистрация, вход и текущий пользователь."},
    {"name": "Фильмы", "description": "Каталог фильмов и их сеансы. Изменение — только администратор."},
    {"name": "Залы", "description": "Залы кинотеатра. Добавление — только администратор."},
    {"name": "Сеансы", "description": "Расписание и карта мест. Изменение — только администратор."},
    {"name": "Бронирования", "description": "Покупка, просмотр и отмена билетов, QR-код билета."},
]


def create_app() -> FastAPI:
    application = FastAPI(
        title="Cinema Booking System",
        summary="API онлайн-бронирования билетов в кинотеатр",
        description=API_DESCRIPTION,
        version="3.0.0",
        contact={"name": "Команда проекта cinema_lab_2.0", "url": "https://github.com/Mariaaa008/cinema_lab_2.0"},
        openapi_tags=OPENAPI_TAGS,
    )
    register_exception_handlers(application)
    for api_router in api_routers:
        application.include_router(api_router, prefix=API_PREFIX)
    application.include_router(web_router)
    return application


app = create_app()


def run_migrations() -> None:
    alembic_config = Config(str(PROJECT_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    command.upgrade(alembic_config, "head")


def create_default_admin() -> None:
    admin_email = os.getenv("ADMIN_EMAIL")
    admin_password = os.getenv("ADMIN_PASSWORD")
    if not admin_email or not admin_password:
        print("ADMIN_EMAIL/ADMIN_PASSWORD не заданы — администратор не создан.")
        return
    session = SessionLocal()
    try:
        factory = SQLAlchemyRepositoryFactory(session)
        auth_service = AuthService(factory.create_user_repository(), SQLAlchemyUnitOfWork(session))
        auth_service.ensure_admin_exists(admin_email, admin_password)
    finally:
        session.close()


def main() -> None:
    run_migrations()
    create_default_admin()
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", "8000"))
    print(f"Откройте в браузере: http://localhost:{port}  (Swagger: http://localhost:{port}/docs)")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
