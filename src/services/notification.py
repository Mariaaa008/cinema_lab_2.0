"""Уведомления.

GoF: Strategy — способ доставки уведомления (NotificationSender).
Обоснование: на защите и при разработке SMTP обычно не настроен, а в
"боевом" режиме нужен e-mail. Алгоритм отправки выбирается один раз
при старте (create_notification_sender), а код, который шлёт уведомления,
не содержит if'ов про SMTP и не меняется при добавлении нового канала.

BookingNotificationObserver — наблюдатель (Observer), который использует
стратегию отправки, чтобы сообщить клиенту о покупке/отмене билета.
"""

import logging
import os
import smtplib
from abc import ABC, abstractmethod
from email.mime.text import MIMEText

from src.models import Booking, User
from src.services.events import BookingObserver

logger = logging.getLogger("cinema.notifications")


class NotificationSender(ABC):
    """Стратегия доставки уведомления."""

    @abstractmethod
    def send(self, recipient_email: str, subject: str, body: str) -> None:
        pass


class ConsoleNotificationSender(NotificationSender):
    """Печатает уведомление в консоль сервера (режим разработки)."""

    def send(self, recipient_email: str, subject: str, body: str) -> None:
        print(f"[УВЕДОМЛЕНИЕ] Кому: {recipient_email} | {subject}\n{body}")


class EmailNotificationSender(NotificationSender):
    """Отправляет письмо через SMTP."""

    def __init__(self, smtp_host: str, smtp_port: int, sender_email: str, sender_password: str) -> None:
        self._smtp_host = smtp_host
        self._smtp_port = smtp_port
        self._sender_email = sender_email
        self._sender_password = sender_password

    def send(self, recipient_email: str, subject: str, body: str) -> None:
        message = MIMEText(body, "plain", "utf-8")
        message["From"] = self._sender_email
        message["To"] = recipient_email
        message["Subject"] = subject
        with smtplib.SMTP(self._smtp_host, self._smtp_port, timeout=10) as server:
            server.starttls()
            server.login(self._sender_email, self._sender_password)
            server.send_message(message)


def create_notification_sender() -> NotificationSender:
    """Выбирает стратегию по переменным окружения."""
    smtp_host = os.getenv("SMTP_HOST")
    sender_email = os.getenv("SENDER_EMAIL")
    sender_password = os.getenv("SENDER_PASSWORD")
    if smtp_host and sender_email and sender_password:
        return EmailNotificationSender(
            smtp_host=smtp_host,
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            sender_email=sender_email,
            sender_password=sender_password,
        )
    return ConsoleNotificationSender()


class BookingNotificationObserver(BookingObserver):
    """Наблюдатель: сообщает клиенту о покупке и отмене билета."""

    def __init__(self, sender: NotificationSender) -> None:
        self.sender = sender

    def on_booking_created(self, booking: Booking, user: User) -> None:
        body = (
            f"Ваше бронирование #{booking.id} подтверждено!\n"
            f"Сеанс: #{booking.screening_id}\n"
            f"Места: {', '.join(booking.seats)}\n"
            f"Код билета: {booking.qr_code}"
        )
        self._send_safely(user.email, "Подтверждение бронирования", body)

    def on_booking_cancelled(self, booking: Booking, user: User) -> None:
        body = f"Бронирование #{booking.id} (места {', '.join(booking.seats)}) отменено."
        self._send_safely(user.email, "Отмена бронирования", body)

    def _send_safely(self, recipient_email: str, subject: str, body: str) -> None:
        # Ошибка почты не должна отменять уже оплаченный билет.
        try:
            self.sender.send(recipient_email, subject, body)
        except (OSError, smtplib.SMTPException) as error:
            logger.warning("Не удалось отправить уведомление: %s", error)
