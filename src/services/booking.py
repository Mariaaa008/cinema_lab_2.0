import io

import qrcode

from src.models import Booking, SeatStatus, User
from src.models.booking import MAX_SEATS_PER_BOOKING
from src.repositories import BookingRepository, ScreeningRepository, UserRepository
from src.services.events import BookingObserver
from src.services.exceptions import BusinessRuleError, ConflictError, NotFoundError, PermissionDeniedError
from src.unit_of_work import UnitOfWork


class BookingService:
    """Сервис бронирования билетов.

    Здесь живут бизнес-правила: место должно существовать и быть свободным,
    отменить бронь может только её владелец. Изменение карты мест и создание
    брони выполняются в ОДНОЙ транзакции (Unit of Work): либо сохраняется всё,
    либо ничего.
    """

    def __init__(
        self,
        booking_repository: BookingRepository,
        screening_repository: ScreeningRepository,
        user_repository: UserRepository,
        unit_of_work: UnitOfWork,
    ) -> None:
        self.booking_repository = booking_repository
        self.screening_repository = screening_repository
        self.user_repository = user_repository
        self.unit_of_work = unit_of_work
        self._observers: list[BookingObserver] = []

    # --- Observer ---------------------------------------------------------
    def subscribe(self, observer: BookingObserver) -> None:
        self._observers.append(observer)

    def _notify_created(self, booking: Booking, user: User) -> None:
        for observer in self._observers:
            observer.on_booking_created(booking, user)

    def _notify_cancelled(self, booking: Booking, user: User) -> None:
        for observer in self._observers:
            observer.on_booking_cancelled(booking, user)

    # --- Бизнес-операции --------------------------------------------------
    def book_seats(self, user_id: int, screening_id: int, seat_ids: list[str]) -> Booking:
        user = self._get_user(user_id)
        screening = self.screening_repository.get(screening_id)
        if screening is None:
            raise NotFoundError(f"Сеанс #{screening_id} не найден")

        unique_seat_ids = list(dict.fromkeys(seat_id.strip() for seat_id in seat_ids if seat_id.strip()))
        if not unique_seat_ids:
            raise BusinessRuleError("Не выбрано ни одного места")
        if len(unique_seat_ids) > MAX_SEATS_PER_BOOKING:
            raise BusinessRuleError(f"За одну покупку можно выбрать не больше {MAX_SEATS_PER_BOOKING} мест")
        for seat_id in unique_seat_ids:
            status = screening.seat_map.get(seat_id)
            if status is None:
                raise BusinessRuleError(f"Места {seat_id} нет в этом зале")
            if status == SeatStatus.BOOKED:
                raise ConflictError(f"Место {seat_id} уже занято")

        with self.unit_of_work:
            for seat_id in unique_seat_ids:
                screening.seat_map[seat_id] = SeatStatus.BOOKED
            self.screening_repository.update(screening_id, seat_map=screening.seat_map)
            booking = self.booking_repository.add(
                Booking(
                    id=None,
                    user_id=user_id,
                    screening_id=screening_id,
                    seats=unique_seat_ids,
                    qr_code=self._build_ticket_code(user_id, screening_id, unique_seat_ids),
                )
            )

        self._notify_created(booking, user)
        return booking

    def get_user_bookings(self, user_id: int) -> list[Booking]:
        return self.booking_repository.get_by_user(user_id)

    def get_user_booking(self, booking_id: int, user_id: int) -> Booking:
        booking = self.booking_repository.get(booking_id)
        if booking is None:
            raise NotFoundError(f"Бронирование #{booking_id} не найдено")
        if booking.user_id != user_id:
            raise PermissionDeniedError("Это чужое бронирование")
        return booking

    def cancel_booking(self, booking_id: int, user_id: int) -> None:
        user = self._get_user(user_id)
        booking = self.get_user_booking(booking_id, user_id)

        with self.unit_of_work:
            screening = self.screening_repository.get(booking.screening_id)
            if screening is not None:
                for seat_id in booking.seats:
                    screening.seat_map[seat_id] = SeatStatus.FREE
                self.screening_repository.update(screening.id, seat_map=screening.seat_map)
            self.booking_repository.delete(booking_id)

        self._notify_cancelled(booking, user)

    def render_ticket_qr_png(self, booking_id: int, user_id: int) -> bytes:
        """Возвращает PNG с QR-кодом билета."""
        booking = self.get_user_booking(booking_id, user_id)
        image = qrcode.make(booking.qr_code)
        buffer = io.BytesIO()
        image.save(buffer)
        return buffer.getvalue()

    # --- Вспомогательные методы ------------------------------------------
    def _get_user(self, user_id: int) -> User:
        user = self.user_repository.get(user_id)
        if user is None:
            raise NotFoundError(f"Пользователь #{user_id} не найден")
        return user

    @staticmethod
    def _build_ticket_code(user_id: int, screening_id: int, seat_ids: list[str]) -> str:
        return f"CINEMA|USER:{user_id}|SCREENING:{screening_id}|SEATS:{','.join(seat_ids)}"
