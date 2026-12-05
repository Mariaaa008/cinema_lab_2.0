import smtplib
from unittest.mock import Mock, patch

import pytest

from src.models import Booking, User, UserRole
from src.services import (
    BookingNotificationObserver,
    ConsoleNotificationSender,
    EmailNotificationSender,
    NotificationSender,
    create_notification_sender,
)

SMTP_VARIABLES = ("SMTP_HOST", "SENDER_EMAIL", "SENDER_PASSWORD", "SMTP_PORT")


@pytest.fixture
def clean_smtp_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Убирает SMTP-переменные, чтобы тест не зависел от настроек компьютера."""
    for name in SMTP_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.fixture
def user() -> User:
    return User(id=1, email="client@test.ru", password="x", role=UserRole.CLIENT)


@pytest.fixture
def booking() -> Booking:
    return Booking(id=7, user_id=1, screening_id=3, seats=["1-1", "1-2"], qr_code="CODE")


# ------------------------------------------------------------- выбор стратегии
def test_without_smtp_settings_console_strategy_is_used(clean_smtp_env) -> None:
    assert isinstance(create_notification_sender(), ConsoleNotificationSender)


def test_with_smtp_settings_email_strategy_is_used(clean_smtp_env) -> None:
    clean_smtp_env.setenv("SMTP_HOST", "smtp.test.ru")
    clean_smtp_env.setenv("SENDER_EMAIL", "cinema@test.ru")
    clean_smtp_env.setenv("SENDER_PASSWORD", "secret")

    assert isinstance(create_notification_sender(), EmailNotificationSender)


@pytest.mark.parametrize("missing_variable", ["SMTP_HOST", "SENDER_EMAIL", "SENDER_PASSWORD"])
def test_incomplete_smtp_settings_fall_back_to_console(clean_smtp_env, missing_variable: str) -> None:
    for name, value in {"SMTP_HOST": "smtp.test.ru", "SENDER_EMAIL": "a@b.ru", "SENDER_PASSWORD": "p"}.items():
        if name != missing_variable:
            clean_smtp_env.setenv(name, value)

    assert isinstance(create_notification_sender(), ConsoleNotificationSender)


# ------------------------------------------------------------- стратегии отправки
def test_console_sender_prints_message(capsys: pytest.CaptureFixture[str]) -> None:
    ConsoleNotificationSender().send("client@test.ru", "Тема", "Текст")

    output = capsys.readouterr().out
    assert "client@test.ru" in output
    assert "Тема" in output


def test_email_sender_sends_letter_via_smtp() -> None:
    """Сеть — внешняя зависимость: подменяем smtplib.SMTP, настоящее письмо не уходит."""
    sender = EmailNotificationSender("smtp.test.ru", 587, "cinema@test.ru", "secret")

    with patch("src.services.notification.smtplib.SMTP") as smtp_class:
        sender.send("client@test.ru", "Тема", "Текст")

    smtp_class.assert_called_once_with("smtp.test.ru", 587, timeout=10)
    server = smtp_class.return_value.__enter__.return_value
    server.starttls.assert_called_once()
    server.login.assert_called_once_with("cinema@test.ru", "secret")
    sent_message = server.send_message.call_args.args[0]
    assert sent_message["To"] == "client@test.ru"
    assert sent_message["Subject"] == "Тема"


# ------------------------------------------------------------- наблюдатель
def test_observer_sends_confirmation_on_booking(user: User, booking: Booking) -> None:
    sender = Mock(spec=NotificationSender)

    BookingNotificationObserver(sender).on_booking_created(booking, user)

    recipient, subject, body = sender.send.call_args.args
    assert recipient == "client@test.ru"
    assert subject == "Подтверждение бронирования"
    assert "1-1, 1-2" in body


def test_observer_sends_notice_on_cancellation(user: User, booking: Booking) -> None:
    sender = Mock(spec=NotificationSender)

    BookingNotificationObserver(sender).on_booking_cancelled(booking, user)

    assert sender.send.call_args.args[1] == "Отмена бронирования"


@pytest.mark.parametrize("error", [OSError("нет сети"), smtplib.SMTPException("SMTP упал")])
def test_observer_does_not_fail_when_mail_is_unavailable(user: User, booking: Booking, error: Exception) -> None:
    sender = Mock(spec=NotificationSender)
    sender.send.side_effect = error

    BookingNotificationObserver(sender).on_booking_created(booking, user)  # не должно бросить исключение

    sender.send.assert_called_once()
