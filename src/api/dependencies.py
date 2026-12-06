"""Внедрение зависимостей через FastAPI Depends.

Цепочка на каждый HTTP-запрос:
    get_session -> (фабрика репозиториев, Unit of Work) -> сервисы -> маршрут.
FastAPI кэширует зависимости в пределах запроса, поэтому все сервисы
одного запроса получают ОДНУ и ту же Session (одну единицу работы).
"""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from db.session import SessionLocal
from src.dtos.requests import MAX_ID
from src.models import User, UserRole
from src.repositories import RepositoryFactory, SQLAlchemyRepositoryFactory
from src.services import (
    AuthService,
    BookingNotificationObserver,
    BookingService,
    CatalogService,
    ScheduleService,
    create_notification_sender,
)
from src.unit_of_work import SQLAlchemyUnitOfWork, UnitOfWork


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


SessionDep = Annotated[Session, Depends(get_session)]


def get_repository_factory(session: SessionDep) -> RepositoryFactory:
    return SQLAlchemyRepositoryFactory(session)


def get_unit_of_work(session: SessionDep) -> UnitOfWork:
    return SQLAlchemyUnitOfWork(session)


RepositoryFactoryDep = Annotated[RepositoryFactory, Depends(get_repository_factory)]
UnitOfWorkDep = Annotated[UnitOfWork, Depends(get_unit_of_work)]


def get_auth_service(factory: RepositoryFactoryDep, unit_of_work: UnitOfWorkDep) -> AuthService:
    return AuthService(factory.create_user_repository(), unit_of_work)


def get_catalog_service(factory: RepositoryFactoryDep, unit_of_work: UnitOfWorkDep) -> CatalogService:
    return CatalogService(
        movie_repository=factory.create_movie_repository(),
        hall_repository=factory.create_hall_repository(),
        unit_of_work=unit_of_work,
    )


CatalogServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]


def get_schedule_service(
    factory: RepositoryFactoryDep,
    unit_of_work: UnitOfWorkDep,
    catalog: CatalogServiceDep,
) -> ScheduleService:
    return ScheduleService(
        catalog=catalog,
        screening_repository=factory.create_screening_repository(),
        unit_of_work=unit_of_work,
    )


def get_booking_service(factory: RepositoryFactoryDep, unit_of_work: UnitOfWorkDep) -> BookingService:
    booking_service = BookingService(
        booking_repository=factory.create_booking_repository(),
        screening_repository=factory.create_screening_repository(),
        user_repository=factory.create_user_repository(),
        unit_of_work=unit_of_work,
    )
    booking_service.subscribe(BookingNotificationObserver(create_notification_sender()))
    return booking_service


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
ScheduleServiceDep = Annotated[ScheduleService, Depends(get_schedule_service)]
BookingServiceDep = Annotated[BookingService, Depends(get_booking_service)]


def get_optional_user(
    auth_service: AuthServiceDep,
    user_id_from_cookie: Annotated[
        str | None,
        Cookie(alias="user_id", description="ID пользователя (ставится веб-интерфейсом при входе)"),
    ] = None,
    user_id_from_header: Annotated[
        str | None,
        Header(
            alias="X-User-Id",
            description="ID вошедшего пользователя (из ответа /api/v1/auth/login)",
            examples=["1"],
        ),
    ] = None,
) -> User | None:
    """Текущий пользователь или None.

    Упрощение учебного проекта: id пользователя хранится в cookie (веб-интерфейс)
    или передаётся в заголовке X-User-Id (Swagger / API-клиенты).
    Некорректный или слишком большой id трактуется как «не вошёл», а не как ошибка 500.
    """
    raw_user_id = (user_id_from_header or user_id_from_cookie or "").strip()
    if not (raw_user_id.isascii() and raw_user_id.isdigit()) or int(raw_user_id) > MAX_ID:
        return None
    return auth_service.get_user(int(raw_user_id))


OptionalUserDep = Annotated[User | None, Depends(get_optional_user)]


def get_current_user(user: OptionalUserDep) -> User:
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Требуется вход в систему")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def get_admin_user(user: CurrentUserDep) -> User:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Только для администратора")
    return user


AdminUserDep = Annotated[User, Depends(get_admin_user)]
