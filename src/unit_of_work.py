"""Unit of Work: одна бизнес-операция = одна транзакция.

Репозитории только добавляют/меняют объекты в сессии (session.flush()),
а фиксирует изменения (commit) или откатывает их (rollback) Unit of Work.
Роль Unit of Work выполняет Session SQLAlchemy — этот класс лишь
даёт сервисам удобный интерфейс `with self.unit_of_work: ...`.
"""

from abc import ABC, abstractmethod
from types import TracebackType

from sqlalchemy.orm import Session


class UnitOfWork(ABC):
    """Абстрактная единица работы. Используется как контекстный менеджер."""

    @abstractmethod
    def commit(self) -> None:
        pass

    @abstractmethod
    def rollback(self) -> None:
        pass

    def __enter__(self) -> "UnitOfWork":
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        # Ошибки внутри блока with -> откат всей операции, иначе фиксация.
        if exception_type is None:
            self.commit()
        else:
            self.rollback()


class SQLAlchemyUnitOfWork(UnitOfWork):
    """Unit of Work поверх Session SQLAlchemy."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()


class InMemoryUnitOfWork(UnitOfWork):
    """Пустая реализация для InMemory-репозиториев (тесты, демо без БД)."""

    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass
