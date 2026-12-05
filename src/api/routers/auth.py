from fastapi import APIRouter, HTTPException, status

from src.api.dependencies import AuthServiceDep, CurrentUserDep
from src.dtos import LoginRequest, RegisterRequest, UserResponse
from src.models import User

router = APIRouter(prefix="/api/auth", tags=["Авторизация"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(request: RegisterRequest, auth_service: AuthServiceDep) -> User:
    return auth_service.register(request.email, request.password)


@router.post("/login", response_model=UserResponse)
def login_user(request: LoginRequest, auth_service: AuthServiceDep) -> User:
    user = auth_service.login(request.email, request.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный email или пароль")
    return user


@router.get("/me", response_model=UserResponse)
def read_current_user(user: CurrentUserDep) -> User:
    return user
