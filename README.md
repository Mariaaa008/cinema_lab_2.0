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
### Запуск одной командой

```bash
docker compose run --rm tests

### Запуск без Docker

В виртуальном окружении с установленными `requirements.txt`:

```bash
python -m pytest
python -m pytest --cov=src --cov-report=term-missing
```


