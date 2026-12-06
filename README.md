# Cinema Booking System

Система бронирования билетов в кинотеатр

## Запуск одной командой (Docker)

```bash
docker compose up --build
```

После запуска:
- веб-интерфейс: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- схема OpenAPI: http://localhost:8000/openapi.json
- администратор: `admin@cinema.local` / `admin123` (меняется через переменные `ADMIN_EMAIL`, `ADMIN_PASSWORD`)

Миграции применяются автоматически при старте (`main.py`).

## Запуск без Docker

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
docker compose up -d db            # или свой PostgreSQL, адрес в DATABASE_URL
python main.py
```

## REST API (`/api/v1`)

Авторизация: `id` из ответа `register`/`login` передаётся в заголовке `X-User-Id`.

| Метод | Путь | Успех | Ошибки |
| --- | --- | --- | --- |
| POST | `/api/v1/auth/register` | 201 | 409, 422 |
| POST | `/api/v1/auth/login` | 200 | 401, 422 |
| GET | `/api/v1/auth/me` | 200 | 401 |
| GET | `/api/v1/movies` | 200 | — |
| GET | `/api/v1/movies/{movie_id}` | 200 | 404, 422 |
| GET | `/api/v1/movies/{movie_id}/screenings` | 200 | 404, 422 |
| POST | `/api/v1/movies` (админ) | 201 | 401, 403, 422 |
| DELETE | `/api/v1/movies/{movie_id}` (админ, снять с проката) | 204 | 401, 403, 404, 422 |
| GET | `/api/v1/halls`, `/api/v1/halls/{hall_id}` | 200 | 404, 422 |
| POST | `/api/v1/halls` (админ) | 201 | 401, 403, 422 |
| GET | `/api/v1/screenings`, `/api/v1/screenings/{screening_id}` | 200 | 404, 422 |
| POST | `/api/v1/screenings` (админ) | 201 | 400, 401, 403, 404, 422 |
| DELETE | `/api/v1/screenings/{screening_id}` (админ) | 204 | 400, 401, 403, 404, 422 |
| POST | `/api/v1/bookings` | 201 | 400, 401, 404, 409, 422 |
| GET | `/api/v1/bookings/my` | 200 | 401 |
| DELETE | `/api/v1/bookings/{booking_id}` | 204 | 401, 403, 404, 422 |
| GET | `/api/v1/bookings/{booking_id}/qr.png` | 200 (PNG) | 401, 403, 404, 422 |

### Формат ошибок

Все ошибки возвращаются одинаково — `{"detail": "понятный текст"}`:

```json
{"detail": "Поле «password»: минимальная длина — 4 символ(ов)"}
```

- 400 — нарушено бизнес-правило (сеанс в прошлом, больше 10 мест);
- 401 / 403 — не указан пользователь / нет прав;
- 404 — объект не найден;
- 409 — конфликт (место занято, email занят, ограничение БД);
- 422 — запрос не прошёл валидацию DTO (в тексте указано поле);
- 500 — только непредвиденная ошибка: клиент видит общий текст, подробности пишутся в лог.

Обработчики — `src/api/errors.py`, описания ответов для Swagger — `src/api/responses.py`,
DTO с `Field` / `field_validator` / `model_validator` — `src/dtos/`.

## Тесты
### Запуск одной командой

```bash
docker compose run --rm tests
```

### Запуск без Docker

В виртуальном окружении с установленными `requirements.txt`:

```bash
python -m pytest
python -m pytest --cov=src --cov-report=term-missing
```


