from datetime import datetime

import pytest
from pydantic import ValidationError

from src.dtos import (
    BookingCreateRequest,
    HallCreateRequest,
    MovieCreateRequest,
    RegisterRequest,
    ScreeningCreateRequest,
    UserResponse,
)
from src.models import User, UserRole


def make_movie(**overrides) -> MovieCreateRequest:
    data = {"title": "Фильм", "description": "", "duration_min": 120, "age_limit": 12}
    data.update(overrides)
    return MovieCreateRequest(**data)


# ------------------------------------------------------------- фильм
@pytest.mark.parametrize("duration_min", [1, 600])  # минимум и максимум
def test_movie_duration_boundaries_are_valid(duration_min: int) -> None:
    assert make_movie(duration_min=duration_min).duration_min == duration_min


@pytest.mark.parametrize("duration_min", [0, -5, 601])  # сразу за границами
def test_movie_duration_out_of_range_is_rejected(duration_min: int) -> None:
    with pytest.raises(ValidationError):
        make_movie(duration_min=duration_min)


@pytest.mark.parametrize("age_limit", [0, 18])
def test_movie_age_limit_boundaries_are_valid(age_limit: int) -> None:
    assert make_movie(age_limit=age_limit).age_limit == age_limit


@pytest.mark.parametrize("age_limit", [-1, 19])
def test_movie_age_limit_out_of_range_is_rejected(age_limit: int) -> None:
    with pytest.raises(ValidationError):
        make_movie(age_limit=age_limit)


@pytest.mark.parametrize(("title", "is_valid"), [("", False), ("А", True), ("x" * 255, True), ("x" * 256, False)])
def test_movie_title_length(title: str, is_valid: bool) -> None:
    if is_valid:
        assert make_movie(title=title).title == title
    else:
        with pytest.raises(ValidationError):
            make_movie(title=title)


def test_movie_numbers_from_html_form_strings_are_converted() -> None:
    movie = make_movie(duration_min="90", age_limit="6")

    assert (movie.duration_min, movie.age_limit) == (90, 6)


# ------------------------------------------------------------- зал
@pytest.mark.parametrize(("rows", "seats_per_row"), [(1, 1), (50, 50)])
def test_hall_size_boundaries_are_valid(rows: int, seats_per_row: int) -> None:
    hall = HallCreateRequest(name="Зал", rows=rows, seats_per_row=seats_per_row)

    assert (hall.rows, hall.seats_per_row) == (rows, seats_per_row)


@pytest.mark.parametrize(("rows", "seats_per_row"), [(0, 10), (10, 0), (51, 10), (10, 51)])
def test_hall_size_out_of_range_is_rejected(rows: int, seats_per_row: int) -> None:
    with pytest.raises(ValidationError):
        HallCreateRequest(name="Зал", rows=rows, seats_per_row=seats_per_row)


# ------------------------------------------------------------- бронирование
def test_booking_with_one_seat_is_valid() -> None:
    assert BookingCreateRequest(screening_id=1, seat_ids=["1-1"]).seat_ids == ["1-1"]


def test_booking_with_empty_seat_list_is_rejected() -> None:
    with pytest.raises(ValidationError):
        BookingCreateRequest(screening_id=1, seat_ids=[])


@pytest.mark.parametrize("seat_id", ["1", "1-", "-1", "a-1", "1 1", "1-1-1", ""])
def test_booking_with_bad_seat_format_is_rejected(seat_id: str) -> None:
    with pytest.raises(ValidationError):
        BookingCreateRequest(screening_id=1, seat_ids=[seat_id])


@pytest.mark.parametrize("screening_id", [0, -1])
def test_booking_with_non_positive_screening_id_is_rejected(screening_id: int) -> None:
    with pytest.raises(ValidationError):
        BookingCreateRequest(screening_id=screening_id, seat_ids=["1-1"])


# ------------------------------------------------------------- регистрация
@pytest.mark.parametrize("email", ["a@b.ru", "user.name@mail.example.com"])
def test_valid_email_is_accepted(email: str) -> None:
    assert RegisterRequest(email=email, password="1234").email == email


@pytest.mark.parametrize("email", ["", "user", "user@mail", "@mail.ru", "user@@mail.ru", "us er@mail.ru"])
def test_invalid_email_is_rejected(email: str) -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(email=email, password="1234")


@pytest.mark.parametrize(
    ("password", "is_valid"), [("123", False), ("1234", True), ("x" * 128, True), ("x" * 129, False)]
)
def test_password_length_boundaries(password: str, is_valid: bool) -> None:
    if is_valid:
        assert RegisterRequest(email="a@b.ru", password=password).password == password
    else:
        with pytest.raises(ValidationError):
            RegisterRequest(email="a@b.ru", password=password)


# ------------------------------------------------------------- сеанс и ответы
def test_screening_time_from_html_form_is_parsed() -> None:
    request = ScreeningCreateRequest(movie_id=1, hall_id=1, start_time="2026-12-31T19:30")

    assert request.start_time == datetime(2026, 12, 31, 19, 30)


def test_user_response_does_not_contain_password() -> None:
    user = User(id=5, email="a@b.ru", password="secret", role=UserRole.ADMIN)

    data = UserResponse.model_validate(user).model_dump(mode="json")

    assert data == {"id": 5, "email": "a@b.ru", "role": "admin"}
