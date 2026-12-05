from src.models import Hall, Movie
from src.repositories import HallRepository, MovieRepository
from src.services.exceptions import NotFoundError
from src.unit_of_work import UnitOfWork


class CatalogService:
    """Сервис управления фильмами и залами."""

    def __init__(
        self,
        movie_repository: MovieRepository,
        hall_repository: HallRepository,
        unit_of_work: UnitOfWork,
    ) -> None:
        self.movie_repository = movie_repository
        self.hall_repository = hall_repository
        self.unit_of_work = unit_of_work

    def add_movie(self, title: str, description: str, duration_min: int, age_limit: int) -> Movie:
        with self.unit_of_work:
            movie = Movie(
                id=None,
                title=title,
                description=description,
                duration_min=duration_min,
                age_limit=age_limit,
            )
            return self.movie_repository.add(movie)

    def get_movies(self) -> list[Movie]:
        return self.movie_repository.get_active_movies()

    def get_movie(self, movie_id: int) -> Movie:
        movie = self.movie_repository.get(movie_id)
        if movie is None:
            raise NotFoundError(f"Фильм #{movie_id} не найден")
        return movie

    def remove_movie_from_schedule(self, movie_id: int) -> None:
        """Снимает фильм с проката (мягкое удаление: is_active = False).

        Физически запись не удаляется: на фильм ссылаются сеансы и проданные
        билеты, и история продаж должна сохраниться.
        """
        self.get_movie(movie_id)
        with self.unit_of_work:
            self.movie_repository.update(movie_id, is_active=False)

    def add_hall(self, name: str, rows: int, seats_per_row: int) -> Hall:
        with self.unit_of_work:
            hall = Hall(id=None, name=name, rows=rows, seats_per_row=seats_per_row)
            return self.hall_repository.add(hall)

    def get_halls(self) -> list[Hall]:
        return self.hall_repository.get_all()

    def get_hall(self, hall_id: int) -> Hall:
        hall = self.hall_repository.get(hall_id)
        if hall is None:
            raise NotFoundError(f"Зал #{hall_id} не найден")
        return hall
