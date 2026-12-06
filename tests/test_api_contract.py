"""ЛР7: контракт API — коды ответов, формат ошибок и схема OpenAPI.

Проверяем, что:
* все ошибки возвращаются в одном формате {"detail": "<строка>"};
* 422 содержит понятный текст с названием поля;
* ни один «кривой» запрос не приводит к 500;
* IntegrityError превращается в 409, непредвиденная ошибка — в 500 без подробностей;
* /openapi.json описывает маршруты, теги, схемы и коды ответов.
"""

from collections.abc import Iterator
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from main import app
from src.api.dependencies import get_repository_factory, get_unit_of_work
from src.unit_of_work import UnitOfWork

HUGE_ID = 10**12
TAGS = ["Авторизация", "Фильмы", "Залы", "Сеансы", "Бронирования"]


@pytest.fixture
def api_client(repository_factory, unit_of_work) -> Iterator[TestClient]:
    app.dependency_overrides[get_repository_factory] = lambda: repository_factory
    app.dependency_overrides[get_unit_of_work] = lambda: unit_of_work
    # raise_server_exceptions=False — клиент получает ответ 500, как настоящий браузер.
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def openapi(api_client: TestClient) -> dict:
    response = api_client.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


def as_user(user) -> dict[str, str]:
    return {"X-User-Id": str(user.id)}


def assert_error(response, status_code: int) -> str:
    """Проверяет код и единый формат ошибки, возвращает текст detail."""
    assert response.status_code == status_code
    body = response.json()
    assert list(body) == ["detail"]
    assert isinstance(body["detail"], str) and body["detail"]
    return body["detail"]


# ------------------------------------------------------------- 201 / 204 / 404 / 409
def test_create_hall_returns_201(api_client: TestClient, admin_user) -> None:
    payload = {"name": "Зал 2", "rows": 5, "seats_per_row": 8}

    response = api_client.post("/api/v1/halls", json=payload, headers=as_user(admin_user))

    assert response.status_code == 201
    assert response.json() == {"id": 1, **payload}


def test_delete_screening_returns_204_without_body(api_client: TestClient, admin_user, screening) -> None:
    response = api_client.delete(f"/api/v1/screenings/{screening.id}", headers=as_user(admin_user))

    assert response.status_code == 204
    assert response.content == b""
    assert_error(api_client.get(f"/api/v1/screenings/{screening.id}"), 404)


def test_delete_movie_returns_204(api_client: TestClient, admin_user, movie) -> None:
    response = api_client.delete(f"/api/v1/movies/{movie.id}", headers=as_user(admin_user))

    assert response.status_code == 204
    assert response.content == b""


def test_delete_screening_with_sold_tickets_returns_400(
    api_client: TestClient, admin_user, booking_service, client_user, screening
) -> None:
    booking_service.book_seats(client_user.id, screening.id, ["1-1"])

    response = api_client.delete(f"/api/v1/screenings/{screening.id}", headers=as_user(admin_user))

    assert "проданы" in assert_error(response, 400)


@pytest.mark.parametrize(
    "url",
    ["/api/v1/movies/999", "/api/v1/halls/999", "/api/v1/screenings/999", "/api/v1/movies/999/screenings"],
)
def test_missing_objects_return_404_with_detail(api_client: TestClient, url: str) -> None:
    assert "не найден" in assert_error(api_client.get(url), 404)


def test_booking_taken_seat_returns_409_with_detail(api_client: TestClient, client_user, screening) -> None:
    payload = {"screening_id": screening.id, "seat_ids": ["1-1"]}
    api_client.post("/api/v1/bookings", json=payload, headers=as_user(client_user))

    response = api_client.post("/api/v1/bookings", json=payload, headers=as_user(client_user))

    assert assert_error(response, 409) == "Место 1-1 уже занято"


def test_unknown_url_returns_404_in_same_format(api_client: TestClient) -> None:
    assert_error(api_client.get("/api/v1/nothing-here"), 404)


def test_unauthorized_keeps_detail_format(api_client: TestClient) -> None:
    assert_error(api_client.get("/api/v1/bookings/my"), 401)


# ------------------------------------------------------------- понятная 422
def test_validation_error_names_the_field(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/auth/register", json={"email": "user@mail.ru", "password": "12"})

    detail = assert_error(response, 422)
    assert "password" in detail
    assert "минимальная длина — 4" in detail


def test_missing_field_is_reported(api_client: TestClient) -> None:
    detail = assert_error(api_client.post("/api/v1/auth/register", json={"email": "user@mail.ru"}), 422)

    assert detail == "Поле «password»: обязательное поле"


def test_model_validator_message_is_readable(api_client: TestClient, client_user, screening) -> None:
    payload = {"screening_id": screening.id, "seat_ids": ["1-1", "1-1"]}

    response = api_client.post("/api/v1/bookings", json=payload, headers=as_user(client_user))

    assert "Места указаны повторно: 1-1" in assert_error(response, 422)


def test_broken_json_returns_422(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/auth/login", content="{not json", headers={"Content-Type": "application/json"})

    assert_error(response, 422)


# ------------------------------------------------------------- никаких 500
@pytest.mark.parametrize(
    "url",
    [
        f"/api/v1/movies/{HUGE_ID}",
        f"/api/v1/halls/{HUGE_ID}",
        f"/api/v1/screenings/{HUGE_ID}",
        "/api/v1/movies/0",
        "/api/v1/movies/-1",
        "/api/v1/movies/abc",
    ],
)
def test_bad_path_ids_return_422_not_500(api_client: TestClient, url: str) -> None:
    assert_error(api_client.get(url), 422)


def test_huge_id_in_body_returns_422(api_client: TestClient, client_user) -> None:
    response = api_client.post(
        "/api/v1/bookings", json={"screening_id": HUGE_ID, "seat_ids": ["1-1"]}, headers=as_user(client_user)
    )

    assert_error(response, 422)


@pytest.mark.parametrize("header_value", [str(HUGE_ID), "abc", "-1", "1.5", "0"])
def test_bad_user_header_returns_401_not_500(api_client: TestClient, header_value: str) -> None:
    assert_error(api_client.get("/api/v1/auth/me", headers={"X-User-Id": header_value}), 401)


@pytest.mark.parametrize("url", [f"/screenings/{HUGE_ID}", f"/tickets/{HUGE_ID}/qr.png"])
def test_web_pages_with_huge_id_do_not_fail(api_client: TestClient, url: str) -> None:
    assert api_client.get(url).status_code < 500


class FailingUnitOfWork(UnitOfWork):
    """Unit of Work, у которого commit падает заданным исключением."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def commit(self) -> None:
        raise self.error

    def rollback(self) -> None:
        pass


def test_integrity_error_becomes_409_without_sql(api_client: TestClient) -> None:
    error = IntegrityError("INSERT INTO users ...", {}, Exception("duplicate key value violates unique constraint"))
    app.dependency_overrides[get_unit_of_work] = lambda: FailingUnitOfWork(error)

    response = api_client.post("/api/v1/auth/register", json={"email": "new@test.ru", "password": "1234"})

    detail = assert_error(response, 409)
    assert "INSERT" not in detail and "duplicate" not in detail


def test_unexpected_error_becomes_generic_500(api_client: TestClient) -> None:
    app.dependency_overrides[get_unit_of_work] = lambda: FailingUnitOfWork(RuntimeError("секретная подробность"))

    response = api_client.post("/api/v1/auth/register", json={"email": "new@test.ru", "password": "1234"})

    assert assert_error(response, 500) == "Внутренняя ошибка сервера. Попробуйте позже"


# ------------------------------------------------------------- OpenAPI
def test_openapi_has_metadata_and_tags(openapi: dict) -> None:
    assert openapi["info"]["title"] == "Cinema Booking System"
    assert openapi["info"]["summary"]
    assert openapi["info"]["contact"]
    assert [tag["name"] for tag in openapi["tags"]] == TAGS


def test_all_api_routes_are_versioned_and_web_pages_are_hidden(openapi: dict) -> None:
    assert openapi["paths"]
    assert all(path.startswith("/api/v1/") for path in openapi["paths"])


def test_every_operation_is_documented(openapi: dict) -> None:
    for path, operations in openapi["paths"].items():
        for method, operation in operations.items():
            name = f"{method.upper()} {path}"
            assert operation.get("summary"), name
            assert operation.get("description"), name
            assert set(operation.get("tags", [])) <= set(TAGS) and operation.get("tags"), name
            for parameter in operation.get("parameters", []):
                assert parameter.get("description"), f"{name}: {parameter['name']}"


def test_every_error_response_uses_error_schema(openapi: dict) -> None:
    for path, operations in openapi["paths"].items():
        for method, operation in operations.items():
            for code, response in operation["responses"].items():
                if code.startswith(("4", "5")):
                    schema = response["content"]["application/json"]["schema"]
                    assert schema == {"$ref": "#/components/schemas/ErrorResponse"}, f"{method} {path} {code}"


def test_schema_fields_have_description_and_examples(openapi: dict) -> None:
    schemas = openapi["components"]["schemas"]
    for name, schema in schemas.items():
        if name.startswith(("HTTPValidationError", "ValidationError")):
            continue
        for field_name, field in schema.get("properties", {}).items():
            assert field.get("description"), f"{name}.{field_name}"
            assert field.get("examples") or field.get("example") is not None, f"{name}.{field_name}"


def test_constraints_are_visible_in_schema(openapi: dict) -> None:
    schemas = openapi["components"]["schemas"]
    duration = schemas["MovieCreateRequest"]["properties"]["duration_min"]
    seats = schemas["BookingCreateRequest"]["properties"]["seat_ids"]

    assert duration["exclusiveMinimum"] == 0 and duration["maximum"] == 600
    assert seats["minItems"] == 1 and seats["maxItems"] == 10


@pytest.mark.parametrize(
    ("method", "path", "codes"),
    [
        ("post", "/api/v1/auth/register", {"201", "409", "422"}),
        ("post", "/api/v1/movies", {"201", "401", "403", "422"}),
        ("delete", "/api/v1/movies/{movie_id}", {"204", "401", "403", "404", "422"}),
        ("post", "/api/v1/bookings", {"201", "400", "401", "404", "409", "422"}),
        ("delete", "/api/v1/screenings/{screening_id}", {"204", "400", "401", "403", "404", "422"}),
    ],
)
def test_documented_status_codes(openapi: dict, method: str, path: str, codes: set[str]) -> None:
    assert set(openapi["paths"][path][method]["responses"]) == codes


def test_screening_create_in_future_is_201(api_client: TestClient, admin_user, movie, hall, frozen_now) -> None:
    payload = {"movie_id": movie.id, "hall_id": hall.id, "start_time": (frozen_now + timedelta(days=2)).isoformat()}

    assert api_client.post("/api/v1/screenings", json=payload, headers=as_user(admin_user)).status_code == 201
