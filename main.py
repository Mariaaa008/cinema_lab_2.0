"""Единая точка входа: python main.py

1. Применяет миграции Alembic (создаёт таблицы, если их нет).
2. Создаёт администратора из переменных окружения ADMIN_EMAIL / ADMIN_PASSWORD.
3. Поднимает FastAPI-сервер (веб-интерфейс + REST API + Swagger на /docs).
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


def create_app() -> FastAPI:
    application = FastAPI(
        title="Cinema Booking System",
        description="Бронирование билетов в кинотеатр: веб-интерфейс на `/`, API на `/api`.",
        version="2.0.0",
    )
    register_exception_handlers(application)
    for api_router in api_routers:
        application.include_router(api_router)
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
