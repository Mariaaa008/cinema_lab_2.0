from datetime import datetime

from src.models import Screening, SeatStatus
from src.repositories import ScreeningRepository
from src.services.catalog import CatalogService
from src.services.exceptions import BusinessRuleError, NotFoundError
from src.unit_of_work import UnitOfWork


class ScheduleService:
    """Сервис управления расписанием сеансов."""

    def __init__(
        self,
        catalog: CatalogService,
        screening_repository: ScreeningRepository,
        unit_of_work: UnitOfWork,
    ) -> None:
        self.catalog = catalog
        self.screening_repository = screening_repository
        self.unit_of_work = unit_of_work

    def create_screening(self, movie_id: int, hall_id: int, start_time: datetime) -> Screening:
        self.catalog.get_movie(movie_id)  # бросит NotFoundError, если фильма нет
        hall = self.catalog.get_hall(hall_id)
        if start_time.tzinfo is not None:
            # В БД хранится локальное время без часового пояса.
            start_time = start_time.astimezone().replace(tzinfo=None)
        if start_time < datetime.now():
            raise BusinessRuleError("Нельзя создать сеанс в прошлом")

        seat_map = {
            hall.get_seat_id(row_number, seat_number): SeatStatus.FREE
            for row_number in range(1, hall.rows + 1)
            for seat_number in range(1, hall.seats_per_row + 1)
        }
        with self.unit_of_work:
            screening = Screening(
                id=None,
                movie_id=movie_id,
                hall_id=hall_id,
                start_time=start_time,
                seat_map=seat_map,
            )
            return self.screening_repository.add(screening)

    def get_screenings(self) -> list[Screening]:
        return self.screening_repository.get_all()

    def get_screening(self, screening_id: int) -> Screening:
        screening = self.screening_repository.get(screening_id)
        if screening is None:
            raise NotFoundError(f"Сеанс #{screening_id} не найден")
        return screening

    def delete_screening(self, screening_id: int) -> None:
        """Удаляет сеанс, если на него ещё не продано ни одного билета."""
        screening = self.get_screening(screening_id)
        if any(status == SeatStatus.BOOKED for status in screening.seat_map.values()):
            raise BusinessRuleError("Нельзя удалить сеанс: на него уже проданы билеты")
        with self.unit_of_work:
            self.screening_repository.delete(screening_id)

    def get_screenings_by_movie(self, movie_id: int) -> list[Screening]:
        self.catalog.get_movie(movie_id)  # NotFoundError, если фильма нет
        return self.screening_repository.get_screenings_by_movie(movie_id)
