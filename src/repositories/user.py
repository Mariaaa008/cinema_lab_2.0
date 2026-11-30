# src/repositories/user.py
from abc import ABC, abstractmethod
from typing import Optional, List, Any
from sqlalchemy.orm import Session
from sqlalchemy import select

from src.models import User, UserRole
from src.mappers import UserMapper
from db.models import DBUser


# ========== АБСТРАКТНЫЙ РЕПОЗИТОРИЙ ==========
class UserRepository(ABC):
    """Абстрактный репозиторий для работы с пользователями."""

    @abstractmethod
    def get(self, entity_id: int) -> Optional[User]:
        pass

    @abstractmethod
    def get_all(self) -> List[User]:
        pass

    @abstractmethod
    def add(self, entity: User) -> User:
        pass

    @abstractmethod
    def update(self, entity_id: int, **kwargs: Any) -> Optional[User]:
        pass

    @abstractmethod
    def delete(self, entity_id: int) -> bool:
        pass

    @abstractmethod
    def get_by_email(self, email: str) -> Optional[User]:
        pass


# ========== INMEMORY РЕАЛИЗАЦИЯ ==========
class InMemoryUserRepository(UserRepository):
    """InMemory-реализация репозитория пользователей."""

    def __init__(self) -> None:
        self._users: dict[int, User] = {}
        self._next_id: int = 1

    def get(self, entity_id: int) -> Optional[User]:
        return self._users.get(entity_id)

    def get_all(self) -> List[User]:
        return list(self._users.values())

    def add(self, entity: User) -> User:
        entity.id = self._next_id
        self._next_id += 1
        self._users[entity.id] = entity
        return entity

    def update(self, entity_id: int, **kwargs: Any) -> Optional[User]:
        user = self._users.get(entity_id)
        if user:
            for key, value in kwargs.items():
                setattr(user, key, value)
        return user

    def delete(self, entity_id: int) -> bool:
        if entity_id in self._users:
            del self._users[entity_id]
            return True
        return False

    def get_by_email(self, email: str) -> Optional[User]:
        for user in self._users.values():
            if user.email == email:
                return user
        return None


# ========== SQLALCHEMY РЕАЛИЗАЦИЯ ==========
class SQLAlchemyUserRepository(UserRepository):
    """SQLAlchemy-реализация репозитория пользователей."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, entity_id: int) -> Optional[User]:
        db_user = self.session.get(DBUser, entity_id)
        return UserMapper.to_domain(db_user) if db_user else None

    def get_all(self) -> List[User]:
        db_users = self.session.scalars(select(DBUser)).all()
        return [UserMapper.to_domain(u) for u in db_users]

    def add(self, entity: User) -> User:
        db_user = UserMapper.to_db(entity)
        self.session.add(db_user)
        self.session.commit()
        self.session.refresh(db_user)
        return UserMapper.to_domain(db_user)

    def update(self, entity_id: int, **kwargs: Any) -> Optional[User]:
        user = self.get(entity_id)
        if not user:
            return None
        for key, value in kwargs.items():
            setattr(user, key, value)
        db_user = UserMapper.to_db(user)
        self.session.merge(db_user)
        self.session.commit()
        return user

    def delete(self, entity_id: int) -> bool:
        db_user = self.session.get(DBUser, entity_id)
        if db_user:
            self.session.delete(db_user)
            self.session.commit()
            return True
        return False

    def get_by_email(self, email: str) -> Optional[User]:
        db_user = self.session.scalar(select(DBUser).where(DBUser.email == email))
        return UserMapper.to_domain(db_user) if db_user else None