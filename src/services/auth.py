from src.models import User, UserRole
from src.repositories import UserRepository
from src.services.exceptions import ConflictError
from src.unit_of_work import UnitOfWork


class AuthService:
    """Сервис аутентификации и управления пользователями."""

    def __init__(self, user_repository: UserRepository, unit_of_work: UnitOfWork) -> None:
        self.user_repository = user_repository
        self.unit_of_work = unit_of_work

    def register(self, email: str, password: str, role: UserRole = UserRole.CLIENT) -> User:
        normalized_email = email.strip().lower()
        if self.user_repository.get_by_email(normalized_email):
            raise ConflictError("Пользователь с таким email уже существует")
        with self.unit_of_work:
            user = User(id=None, email=normalized_email, password=password, role=role)
            return self.user_repository.add(user)

    def ensure_admin_exists(self, email: str, password: str) -> None:
        """Создаёт администратора при первом запуске (данные берутся из .env)."""
        if self.user_repository.get_by_email(email.strip().lower()) is None:
            self.register(email, password, UserRole.ADMIN)

    def login(self, email: str, password: str) -> User | None:
        user = self.user_repository.get_by_email(email.strip().lower())
        if user and user.password == password:
            return user
        return None

    def get_user(self, user_id: int) -> User | None:
        return self.user_repository.get(user_id)
