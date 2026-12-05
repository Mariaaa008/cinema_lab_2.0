# Cinema Booking System

Система бронирования билетов в кинотеатр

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


## Тесты

Тесты лежат в `tests/` и запускаются через **pytest**. PostgreSQL для них не нужен:
- сервисы тестируются на InMemory-репозиториях (fake-репозитории);
- SQLAlchemy-репозитории тестируются на SQLite в памяти (`tests/database.py`, `StaticPool`);
- API тестируется через `TestClient` с `app.dependency_overrides`;
- внешние зависимости (время, SMTP, библиотека qrcode) подменяются через `monkeypatch` и `unittest.mock`.

### Запуск одной командой

```bash
docker compose run --rm tests
```

Команда запускает **все** тесты и сразу показывает покрытие кода. База данных и сайт для этого не нужны.
Пересобирать образ не нужно: папка проекта подключается в контейнер, поэтому тестируется текущий код.
`--build` (`docker compose run --rm --build tests`) нужен, только если менялся `requirements.txt`.

Проверка стиля:

```bash
docker compose run --rm tests ruff format --check src tests
docker compose run --rm tests ruff check src tests
```

### Запуск без Docker

В виртуальном окружении с установленными `requirements.txt`:

```bash
python -m pytest
python -m pytest --cov=src --cov-report=term-missing
```

### Что проверяет каждый файл

| Файл | Что проверяет |
| :--- | :--- |
| `conftest.py` | общие фикстуры: fake-репозитории, `SpyUnitOfWork`, «замороженное» время, SQLite-сессия, тестовые данные |
| `database.py` | создание тестовой БД SQLite в памяти |
| `test_auth_service.py` | регистрация, вход, создание админа |
| `test_catalog_service.py` | фильмы и залы, снятие с проката |
| `test_schedule_service.py` | сеансы: карта мест, граничные размеры зала, сеанс в прошлом, удаление |
| `test_booking_service.py` | покупка и отмена билетов, граничные места, пустой выбор, откат транзакции, QR-код |
| `test_notification.py` | Strategy (выбор канала) и Observer (уведомления), SMTP подменён |
| `test_dtos.py` | граничные значения валидации Pydantic-DTO |
| `test_unit_of_work.py` | commit/rollback Unit of Work, Abstract Factory |
| `test_repositories.py` | SQLAlchemy-репозитории и Unit of Work на SQLite в памяти |
| `test_api.py` | HTTP API через `TestClient` с `dependency_overrides` |
