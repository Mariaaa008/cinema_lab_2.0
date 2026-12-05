import pytest

from src.models import UserRole
from src.services import AuthService, ConflictError


def test_register_creates_client(auth_service: AuthService, unit_of_work) -> None:
    user = auth_service.register("new@test.ru", "secret")

    assert user.id is not None
    assert user.role == UserRole.CLIENT
    assert unit_of_work.commit_count == 1


@pytest.mark.parametrize(
    "raw_email",
    ["User@Test.ru", "  user@test.ru  ", "USER@TEST.RU"],
)
def test_register_normalizes_email(auth_service: AuthService, raw_email: str) -> None:
    user = auth_service.register(raw_email, "secret")

    assert user.email == "user@test.ru"


def test_register_duplicate_email_raises_conflict(auth_service: AuthService, unit_of_work) -> None:
    auth_service.register("user@test.ru", "secret")

    with pytest.raises(ConflictError, match="уже существует"):
        auth_service.register("USER@test.ru", "another")
    assert unit_of_work.commit_count == 1  # второй пользователь не сохранён


def test_login_with_correct_password_returns_user(auth_service: AuthService, client_user) -> None:
    assert auth_service.login("client@test.ru", "client123") == client_user


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("client@test.ru", "wrong"),
        ("client@test.ru", ""),
        ("unknown@test.ru", "client123"),
    ],
)
def test_login_with_wrong_credentials_returns_none(
    auth_service: AuthService, client_user, email: str, password: str
) -> None:
    assert auth_service.login(email, password) is None


def test_ensure_admin_exists_creates_admin_only_once(auth_service: AuthService, unit_of_work) -> None:
    auth_service.ensure_admin_exists("admin@cinema.local", "pass")
    auth_service.ensure_admin_exists("admin@cinema.local", "pass")

    admin = auth_service.login("admin@cinema.local", "pass")
    assert admin is not None
    assert admin.role == UserRole.ADMIN
    assert unit_of_work.commit_count == 1


@pytest.mark.parametrize("user_id", [0, -1, 999])
def test_get_unknown_user_returns_none(auth_service: AuthService, user_id: int) -> None:
    assert auth_service.get_user(user_id) is None
