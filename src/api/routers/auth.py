from fastapi import APIRouter, HTTPException, status

from src.api.dependencies import AuthServiceDep, CurrentUserDep
from src.api.responses import AUTHENTICATED, VALIDATION_ERROR, error_response, success_response
from src.dtos import LoginRequest, RegisterRequest, UserResponse
from src.models import User

router = APIRouter(prefix="/auth", tags=["Авторизация"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация клиента",
    response_description="Созданный пользователь (без пароля)",
    responses={
        **success_response(201, "Созданный пользователь (без пароля)"),
        409: error_response("Email уже занят", "Пользователь с таким email уже существует"),
        **VALIDATION_ERROR,
    },
)
def register_user(request: RegisterRequest, auth_service: AuthServiceDep) -> User:
    """Создаёт пользователя с ролью **client**.

    Email приводится к нижнему регистру, пароль не может совпадать с email.
    Полученный `id` используется в заголовке `X-User-Id` для остальных запросов.
    """
    return auth_service.register(request.email, request.password)


@router.post(
    "/login",
    response_model=UserResponse,
    summary="Вход",
    response_description="Данные вошедшего пользователя",
    responses={
        **success_response(200, "Данные вошедшего пользователя"),
        401: error_response("Неверный email или пароль", "Неверный email или пароль"),
        **VALIDATION_ERROR,
    },
)
def login_user(request: LoginRequest, auth_service: AuthServiceDep) -> User:
    """Проверяет email и пароль и возвращает пользователя.

    Учебное упрощение: вместо токена клиент передаёт полученный `id` в заголовке `X-User-Id`.
    """
    user = auth_service.login(request.email, request.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный email или пароль")
    return user


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Текущий пользователь",
    response_description="Пользователь, указанный в X-User-Id",
    responses={**success_response(200, "Пользователь, указанный в X-User-Id"), **AUTHENTICATED},
)
def read_current_user(user: CurrentUserDep) -> User:
    """Возвращает пользователя, чей `id` передан в заголовке `X-User-Id` или cookie."""
    return user
