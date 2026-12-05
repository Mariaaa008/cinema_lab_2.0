"""Тестовая БД: SQLite в оперативной памяти.

StaticPool нужен, чтобы все соединения работали с ОДНОЙ базой в памяти
(иначе каждое новое соединение получало бы пустую БД).
create_all используется только в тестах — в приложении схему создаёт Alembic.
"""

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

import db.models  # noqa: F401 — регистрирует все таблицы в Base.metadata
from db.base import Base


def create_test_engine() -> Engine:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine
