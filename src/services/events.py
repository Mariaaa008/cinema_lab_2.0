"""GoF: Observer — подписчики на события бронирования.

Обоснование: после покупки/отмены билета нужно выполнить побочные действия
(письмо клиенту, в будущем — лог, аналитика, SMS). Если вызывать их прямо
из BookingService, сервис станет зависеть от каждого такого канала.
С Observer BookingService лишь оповещает подписчиков, а новые реакции
добавляются без изменения кода бронирования (принцип открытости/закрытости).
"""

from abc import ABC, abstractmethod

from src.models import Booking, User


class BookingObserver(ABC):
    """Наблюдатель за событиями бронирования."""

    @abstractmethod
    def on_booking_created(self, booking: Booking, user: User) -> None:
        pass

    @abstractmethod
    def on_booking_cancelled(self, booking: Booking, user: User) -> None:
        pass
