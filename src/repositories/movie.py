# src/repositories/movie.py
from abc import ABC, abstractmethod
from typing import Optional, List, Any
from sqlalchemy.orm import Session
from sqlalchemy import select

from src.models import Movie
from src.mappers import MovieMapper
from db.models import DBMovie


# ========== АБСТРАКТНЫЙ РЕПОЗИТОРИЙ ==========
class MovieRepository(ABC):
    """Абстрактный репозиторий для работы с фильмами."""

    @abstractmethod
    def get(self, entity_id: int) -> Optional[Movie]:
        pass

    @abstractmethod
    def get_all(self) -> List[Movie]:
        pass

    @abstractmethod
    def add(self, entity: Movie) -> Movie:
        pass

    @abstractmethod
    def update(self, entity_id: int, **kwargs: Any) -> Optional[Movie]:
        pass

    @abstractmethod
    def delete(self, entity_id: int) -> bool:
        pass

    @abstractmethod
    def get_active_movies(self) -> List[Movie]:
        pass


# ========== INMEMORY РЕАЛИЗАЦИЯ ==========
class InMemoryMovieRepository(MovieRepository):
    """InMemory-реализация репозитория фильмов."""

    def __init__(self) -> None:
        self._movies: dict[int, Movie] = {}
        self._next_id: int = 1

    def get(self, entity_id: int) -> Optional[Movie]:
        return self._movies.get(entity_id)

    def get_all(self) -> List[Movie]:
        return list(self._movies.values())

    def add(self, entity: Movie) -> Movie:
        entity.id = self._next_id
        self._next_id += 1
        self._movies[entity.id] = entity
        return entity

    def update(self, entity_id: int, **kwargs: Any) -> Optional[Movie]:
        movie = self._movies.get(entity_id)
        if movie:
            for key, value in kwargs.items():
                setattr(movie, key, value)
        return movie

    def delete(self, entity_id: int) -> bool:
        if entity_id in self._movies:
            del self._movies[entity_id]
            return True
        return False

    def get_active_movies(self) -> List[Movie]:
        return [m for m in self._movies.values() if m.is_active]


# ========== SQLALCHEMY РЕАЛИЗАЦИЯ ==========
class SQLAlchemyMovieRepository(MovieRepository):
    """SQLAlchemy-реализация репозитория фильмов."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, entity_id: int) -> Optional[Movie]:
        db_movie = self.session.get(DBMovie, entity_id)
        return MovieMapper.to_domain(db_movie) if db_movie else None

    def get_all(self) -> List[Movie]:
        db_movies = self.session.scalars(select(DBMovie)).all()
        return [MovieMapper.to_domain(m) for m in db_movies]

    def add(self, entity: Movie) -> Movie:
        db_movie = MovieMapper.to_db(entity)
        self.session.add(db_movie)
        self.session.commit()
        self.session.refresh(db_movie)
        return MovieMapper.to_domain(db_movie)

    def update(self, entity_id: int, **kwargs: Any) -> Optional[Movie]:
        movie = self.get(entity_id)
        if not movie:
            return None
        for key, value in kwargs.items():
            setattr(movie, key, value)
        db_movie = MovieMapper.to_db(movie)
        self.session.merge(db_movie)
        self.session.commit()
        return movie

    def delete(self, entity_id: int) -> bool:
        db_movie = self.session.get(DBMovie, entity_id)
        if db_movie:
            self.session.delete(db_movie)
            self.session.commit()
            return True
        return False

    def get_active_movies(self) -> List[Movie]:
        db_movies = self.session.scalars(
            select(DBMovie).where(DBMovie.is_active == True)
        ).all()
        return [MovieMapper.to_domain(m) for m in db_movies]