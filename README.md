# Cinema Booking System

Система бронирования билетов в кинотеатр: FastAPI + SQLAlchemy + PostgreSQL + Jinja2.

## Запуск одной командой (Docker)

```bash
docker compose up --build
```

После запуска:
- веб-интерфейс: http://localhost:8000
- Swagger (документация API): http://localhost:8000/docs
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

## Структура

```
main.py                  единая точка входа: миграции -> админ -> uvicorn
db/                      SQLAlchemy: Base, ORM-модели, Session, настройки
alembic/                 миграции
src/models/              доменные модели (dataclass)
src/mappers.py           ORM <-> доменные модели
src/repositories/        Repository + Abstract Factory репозиториев
src/unit_of_work.py      Unit of Work поверх Session
src/services/            Service Layer (бизнес-правила), Observer, Strategy
src/dtos/                Pydantic-схемы: requests.py, responses.py
src/api/                 FastAPI: dependencies.py (Depends), routers/, errors.py
src/web/                 веб-интерфейс на Jinja2 (routes.py, templates/)
docs/patterns.md         какие паттерны применены и почему
```

## API

| Метод | Путь | Доступ |
| :--- | :--- | :--- |
| POST | `/api/auth/register`, `/api/auth/login` | все |
| GET | `/api/auth/me` | вошедший пользователь |
| GET | `/api/movies`, `/api/movies/{id}`, `/api/movies/{id}/screenings` | все |
| POST | `/api/movies`, `/api/halls`, `/api/screenings` | админ |
| GET | `/api/halls`, `/api/screenings`, `/api/screenings/{id}` | все |
| POST | `/api/bookings` | вошедший пользователь |
| GET | `/api/bookings/my`, `/api/bookings/{id}/qr.png` | вошедший пользователь |
| DELETE | `/api/bookings/{id}` | владелец брони |

Пользователь определяется по заголовку `X-User-Id` (в Swagger) или по cookie `user_id` (в веб-интерфейсе).
Это учебное упрощение, вместо полноценной JWT-авторизации.
