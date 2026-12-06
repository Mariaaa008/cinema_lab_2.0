"""Тесты HTTP API через FastAPI TestClient.

Настоящая БД не используется: через app.dependency_overrides подменяем
фабрику репозиториев (InMemory) и Unit of Work (SpyUnitOfWork).
Всё остальное — маршруты, DTO, сервисы, обработка ошибок — работает по-настоящему.
"""

from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from main import app
from src.api.dependencies import get_repository_factory, get_unit_of_work


@pytest.fixture
def api_client(repository_factory, unit_of_work) -> Iterator[TestClient]:
    app.dependency_overrides[get_repository_factory] = lambda: repository_factory
    app.dependency_overrides[get_unit_of_work] = lambda: unit_of_work
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def as_user(user) -> dict[str, str]:
    return {"X-User-Id": str(user.id)}


# ------------------------------------------------------------- авторизация
def test_register_returns_user_without_password(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/auth/register", json={"email": "new@test.ru", "password": "1234"})

    assert response.status_code == 201
    assert response.json() == {"id": 1, "email": "new@test.ru", "role": "client"}


def test_register_same_email_twice_returns_409(api_client: TestClient) -> None:
    payload = {"email": "new@test.ru", "password": "1234"}
    api_client.post("/api/v1/auth/register", json=payload)

    response = api_client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": "1234"},
        {"email": "a@b.ru", "password": "123"},
        {"email": "a@b.ru"},
        {},
    ],
)
def test_register_with_invalid_data_returns_422(api_client: TestClient, payload: dict) -> None:
    assert api_client.post("/api/v1/auth/register", json=payload).status_code == 422


def test_login_with_wrong_password_returns_401(api_client: TestClient, client_user) -> None:
    response = api_client.post("/api/v1/auth/login", json={"email": "client@test.ru", "password": "wrong"})

    assert response.status_code == 401


def test_me_without_user_returns_401(api_client: TestClient) -> None:
    assert api_client.get("/api/v1/auth/me").status_code == 401


# ------------------------------------------------------------- фильмы
def test_movies_list_is_empty_at_start(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/movies")

    assert response.status_code == 200
    assert response.json() == []


def test_unknown_movie_returns_404(api_client: TestClient) -> None:
    assert api_client.get("/api/v1/movies/999").status_code == 404


MOVIE_PAYLOAD = {"title": "Дюна", "description": "", "duration_min": 155, "age_limit": 12}


def test_admin_can_create_movie(api_client: TestClient, admin_user) -> None:
    response = api_client.post("/api/v1/movies", json=MOVIE_PAYLOAD, headers=as_user(admin_user))

    assert response.status_code == 201
    assert response.json()["title"] == "Дюна"


def test_anonymous_cannot_create_movie(api_client: TestClient) -> None:
    assert api_client.post("/api/v1/movies", json=MOVIE_PAYLOAD).status_code == 401


def test_client_cannot_create_movie(api_client: TestClient, client_user) -> None:
    response = api_client.post("/api/v1/movies", json=MOVIE_PAYLOAD, headers=as_user(client_user))

    assert response.status_code == 403


# ------------------------------------------------------------- сеансы
def test_admin_creates_screening(api_client: TestClient, admin_user, movie, hall, frozen_now) -> None:
    payload = {"movie_id": movie.id, "hall_id": hall.id, "start_time": (frozen_now + timedelta(days=1)).isoformat()}

    response = api_client.post("/api/v1/screenings", json=payload, headers=as_user(admin_user))

    assert response.status_code == 201
    assert len(response.json()["seat_map"]) == 6


def test_screening_in_past_returns_400(api_client: TestClient, admin_user, movie, hall, frozen_now) -> None:
    payload = {"movie_id": movie.id, "hall_id": hall.id, "start_time": (frozen_now - timedelta(days=1)).isoformat()}

    response = api_client.post("/api/v1/screenings", json=payload, headers=as_user(admin_user))

    assert response.status_code == 400


# ------------------------------------------------------------- бронирования
def test_full_booking_flow(api_client: TestClient, client_user, screening) -> None:
    headers = as_user(client_user)

    created = api_client.post(
        "/api/v1/bookings", json={"screening_id": screening.id, "seat_ids": ["1-1"]}, headers=headers
    )
    assert created.status_code == 201
    booking_id = created.json()["id"]

    taken_again = api_client.post(
        "/api/v1/bookings", json={"screening_id": screening.id, "seat_ids": ["1-1"]}, headers=headers
    )
    assert taken_again.status_code == 409

    my_bookings = api_client.get("/api/v1/bookings/my", headers=headers)
    assert [booking["id"] for booking in my_bookings.json()] == [booking_id]

    cancelled = api_client.delete(f"/api/v1/bookings/{booking_id}", headers=headers)
    assert cancelled.status_code == 204
    assert cancelled.content == b""
    assert api_client.get("/api/v1/bookings/my", headers=headers).json() == []


def test_booking_with_empty_seats_returns_422(api_client: TestClient, client_user, screening) -> None:
    response = api_client.post(
        "/api/v1/bookings", json={"screening_id": screening.id, "seat_ids": []}, headers=as_user(client_user)
    )

    assert response.status_code == 422


def test_cancel_foreign_booking_returns_403(
    api_client: TestClient, booking_service, client_user, other_user, screening
) -> None:
    booking = booking_service.book_seats(client_user.id, screening.id, ["1-1"])

    response = api_client.delete(f"/api/v1/bookings/{booking.id}", headers=as_user(other_user))

    assert response.status_code == 403


# ------------------------------------------------------------- веб-страницы
def test_afisha_page_is_rendered(api_client: TestClient, movie) -> None:
    response = api_client.get("/")

    assert response.status_code == 200
    assert "Афиша" in response.text
    assert "Дюна" in response.text
