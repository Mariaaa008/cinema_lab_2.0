from datetime import timedelta
from unittest.mock import Mock

import pytest

from src.models import SeatStatus
from src.services import (
    BookingService,
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)


def seat_status(schedule_service, screening_id: int, seat_id: str) -> SeatStatus:
    return schedule_service.get_screening(screening_id).seat_map[seat_id]


# ------------------------------------------------------------------ покупка
def test_book_seats_marks_seats_and_saves_booking(
    booking_service: BookingService, schedule_service, screening, client_user, unit_of_work, booking_observer: Mock
) -> None:
    commits_before = unit_of_work.commit_count

    booking = booking_service.book_seats(client_user.id, screening.id, ["1-1", "1-2"])

    assert booking.id is not None
    assert booking.seats == ["1-1", "1-2"]
    assert booking.qr_code == f"CINEMA|USER:{client_user.id}|SCREENING:{screening.id}|SEATS:1-1,1-2"
    assert seat_status(schedule_service, screening.id, "1-1") == SeatStatus.BOOKED
    assert seat_status(schedule_service, screening.id, "1-3") == SeatStatus.FREE
    assert booking_service.get_user_bookings(client_user.id) == [booking]
    # изменение карты мест и создание брони — ОДНА транзакция
    assert unit_of_work.commit_count == commits_before + 1
    booking_observer.on_booking_created.assert_called_once_with(booking, client_user)


def test_book_seats_removes_duplicates_and_spaces(booking_service: BookingService, screening, client_user) -> None:
    booking = booking_service.book_seats(client_user.id, screening.id, ["1-1", " 1-1 ", "1-2"])

    assert booking.seats == ["1-1", "1-2"]


@pytest.mark.parametrize("seat_id", ["1-1", "2-3"])  # первое и последнее место зала
def test_book_boundary_seats(booking_service: BookingService, screening, client_user, seat_id: str) -> None:
    booking = booking_service.book_seats(client_user.id, screening.id, [seat_id])

    assert booking.seats == [seat_id]


@pytest.mark.parametrize("seat_id", ["0-1", "1-0", "3-1", "1-4", "abc"])  # сразу за границами зала 2×3
def test_book_nonexistent_seat_raises(
    booking_service: BookingService, screening, client_user, booking_observer: Mock, seat_id: str
) -> None:
    with pytest.raises(BusinessRuleError, match="нет в этом зале"):
        booking_service.book_seats(client_user.id, screening.id, [seat_id])
    booking_observer.on_booking_created.assert_not_called()


@pytest.mark.parametrize("seat_ids", [[], [""], ["   "]])  # пустые коллекции
def test_book_without_seats_raises(booking_service: BookingService, screening, client_user, seat_ids) -> None:
    with pytest.raises(BusinessRuleError, match="Не выбрано"):
        booking_service.book_seats(client_user.id, screening.id, seat_ids)


def test_book_all_seats_then_hall_is_full(
    booking_service: BookingService, schedule_service, screening, client_user, other_user
) -> None:
    all_seats = list(screening.seat_map)
    booking_service.book_seats(client_user.id, screening.id, all_seats)

    hall_map = schedule_service.get_screening(screening.id).seat_map
    assert all(status == SeatStatus.BOOKED for status in hall_map.values())
    with pytest.raises(ConflictError):
        booking_service.book_seats(other_user.id, screening.id, ["1-1"])


def test_book_taken_seat_raises_and_changes_nothing(
    booking_service: BookingService, schedule_service, screening, client_user, other_user, booking_observer: Mock
) -> None:
    booking_service.book_seats(client_user.id, screening.id, ["1-1"])
    booking_observer.reset_mock()

    with pytest.raises(ConflictError, match="1-1 уже занято"):
        booking_service.book_seats(other_user.id, screening.id, ["1-3", "1-1"])

    # свободное место из того же запроса НЕ должно остаться занятым
    assert seat_status(schedule_service, screening.id, "1-3") == SeatStatus.FREE
    assert booking_service.get_user_bookings(other_user.id) == []
    booking_observer.on_booking_created.assert_not_called()


def test_book_for_unknown_screening_raises(booking_service: BookingService, client_user) -> None:
    with pytest.raises(NotFoundError, match="Сеанс"):
        booking_service.book_seats(client_user.id, 999, ["1-1"])


def test_book_for_unknown_user_raises(booking_service: BookingService, screening) -> None:
    with pytest.raises(NotFoundError, match="Пользователь"):
        booking_service.book_seats(999, screening.id, ["1-1"])


def test_database_failure_rolls_back_and_does_not_notify(
    booking_service: BookingService, screening, client_user, unit_of_work, booking_observer: Mock, monkeypatch
) -> None:
    """Сбой БД (внешняя зависимость) при сохранении брони -> rollback, письмо не уходит."""
    monkeypatch.setattr(booking_service.booking_repository, "add", Mock(side_effect=RuntimeError("БД недоступна")))
    commits_before = unit_of_work.commit_count

    with pytest.raises(RuntimeError, match="БД недоступна"):
        booking_service.book_seats(client_user.id, screening.id, ["1-1"])

    assert unit_of_work.rollback_count == 1
    assert unit_of_work.commit_count == commits_before
    booking_observer.on_booking_created.assert_not_called()


def test_user_without_bookings_gets_empty_list(booking_service: BookingService, client_user) -> None:
    assert booking_service.get_user_bookings(client_user.id) == []


# ------------------------------------------------------------------ отмена
def test_cancel_booking_frees_seats(
    booking_service: BookingService, schedule_service, screening, client_user, booking_observer: Mock
) -> None:
    booking = booking_service.book_seats(client_user.id, screening.id, ["2-1", "2-2"])

    booking_service.cancel_booking(booking.id, client_user.id)

    assert seat_status(schedule_service, screening.id, "2-1") == SeatStatus.FREE
    assert seat_status(schedule_service, screening.id, "2-2") == SeatStatus.FREE
    assert booking_service.get_user_bookings(client_user.id) == []
    booking_observer.on_booking_cancelled.assert_called_once_with(booking, client_user)


def test_cancel_foreign_booking_is_forbidden(
    booking_service: BookingService, schedule_service, screening, client_user, other_user
) -> None:
    booking = booking_service.book_seats(client_user.id, screening.id, ["1-1"])

    with pytest.raises(PermissionDeniedError):
        booking_service.cancel_booking(booking.id, other_user.id)
    assert seat_status(schedule_service, screening.id, "1-1") == SeatStatus.BOOKED


def test_cancel_unknown_booking_raises(booking_service: BookingService, client_user) -> None:
    with pytest.raises(NotFoundError, match="Бронирование"):
        booking_service.cancel_booking(999, client_user.id)


# ------------------------------------------------------------------ QR-код
def test_render_ticket_qr_png_uses_ticket_code(
    booking_service: BookingService, screening, client_user, monkeypatch
) -> None:
    """Библиотека qrcode — внешняя зависимость, подменяем её через monkeypatch."""
    fake_qrcode = Mock()
    fake_qrcode.make.return_value.save.side_effect = lambda buffer: buffer.write(b"PNG-DATA")
    monkeypatch.setattr("src.services.booking.qrcode", fake_qrcode)
    booking = booking_service.book_seats(client_user.id, screening.id, ["1-1"])

    png_bytes = booking_service.render_ticket_qr_png(booking.id, client_user.id)

    assert png_bytes == b"PNG-DATA"
    fake_qrcode.make.assert_called_once_with(booking.qr_code)


def test_render_qr_for_foreign_booking_is_forbidden(
    booking_service: BookingService, screening, client_user, other_user
) -> None:
    booking = booking_service.book_seats(client_user.id, screening.id, ["1-1"])

    with pytest.raises(PermissionDeniedError):
        booking_service.render_ticket_qr_png(booking.id, other_user.id)


def test_book_more_than_limit_raises(
    booking_service: BookingService, catalog_service, schedule_service, client_user, movie, frozen_now
) -> None:
    big_hall = catalog_service.add_hall("Большой", rows=1, seats_per_row=20)
    big_screening = schedule_service.create_screening(movie.id, big_hall.id, frozen_now + timedelta(days=1))
    seats = [f"1-{number}" for number in range(1, 12)]

    with pytest.raises(BusinessRuleError, match="не больше 10 мест"):
        booking_service.book_seats(client_user.id, big_screening.id, seats)

    assert booking_service.get_user_bookings(client_user.id) == []
