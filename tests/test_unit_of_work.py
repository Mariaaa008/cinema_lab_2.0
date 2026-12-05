from unittest.mock import Mock

import pytest

from src.repositories import InMemoryRepositoryFactory, SQLAlchemyRepositoryFactory
from src.unit_of_work import InMemoryUnitOfWork, SQLAlchemyUnitOfWork


# ------------------------------------------------------------- Unit of Work
def test_successful_block_commits_session() -> None:
    session = Mock()  # настоящая Session = БД, поэтому подменяем

    with SQLAlchemyUnitOfWork(session):
        pass

    session.commit.assert_called_once()
    session.rollback.assert_not_called()


def test_error_in_block_rolls_back_and_is_reraised() -> None:
    session = Mock()

    with pytest.raises(ValueError, match="ошибка"):
        with SQLAlchemyUnitOfWork(session):
            raise ValueError("ошибка")

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_in_memory_unit_of_work_does_nothing() -> None:
    with InMemoryUnitOfWork():
        pass  # не должно быть исключений


# ------------------------------------------------------------- Abstract Factory
def test_in_memory_factory_returns_same_repository_instances() -> None:
    factory = InMemoryRepositoryFactory()

    assert factory.create_user_repository() is factory.create_user_repository()
    assert factory.create_screening_repository() is factory.create_screening_repository()


def test_two_in_memory_factories_do_not_share_data() -> None:
    first = InMemoryRepositoryFactory()
    second = InMemoryRepositoryFactory()

    assert first.create_movie_repository() is not second.create_movie_repository()


@pytest.mark.parametrize(
    "create_method",
    [
        "create_user_repository",
        "create_movie_repository",
        "create_hall_repository",
        "create_screening_repository",
        "create_booking_repository",
    ],
)
def test_sqlalchemy_factory_gives_all_repositories_one_session(create_method: str) -> None:
    session = Mock()
    factory = SQLAlchemyRepositoryFactory(session)

    repository = getattr(factory, create_method)()

    assert repository.session is session
