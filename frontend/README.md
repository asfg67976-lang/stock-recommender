# Stock Forecast + Recommender


- backend/ — FastAPI, SQLAlchemy, PostgreSQL + pgvector, Celery, yfinance
- frontend/ — Swagger UI, который FastAPI отдаёт автоматически
   всё взаимодействие через http://localhost:8000/docs)

## Стек

- FastAPI, Uvicorn, Pydantic
- PostgreSQL 16 + pgvector (Docker-образ pgvector/pgvector:pg16)
- SQLAlchemy 2.x (sync + async), asyncpg, psycopg2
- dependency-injector
- Celery + Celery Beat (SQLite-broker, для расписания)
- yfinance, pandas
- scipy, numpy (обучение эмбеддингов)
- Docker, docker compose

## Требования

- Python 3.11+ (проверено на 3.12)
- Docker Desktop для Windows
- Git

Docker Desktop требует функцию Windows "Virtual Machine Platform".
Если при установке Docker выдаст ошибку про Virtual Machine Platform —
выполни в PowerShell от имени администратора:

dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart

и перезагрузи компьютер.

ВАЖНО ПРО ПОРТ 5432. Docker-контейнер Postgres проброшен на хост-порт 5433,
а не 5432. Это сделано намеренно: если на машине уже стоит локальный
PostgreSQL (он занимает 5432), конфликта не будет. Все строки подключения
в .env используют 5433.

## Запуск с нуля

Все команды — в PowerShell.

### 1. Клонировать и перейти в backend

git clone https://github.com/asfg67976-lang/stock-recommender.git
cd stock-recommender\backend

### 2. Создать и активировать venv

python -m venv venv
.\venv\Scripts\Activate.ps1

Если PowerShell ругается на политику выполнения:

Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned

подтверди Y. В приглашении появится (venv).

### 3. Установить зависимости

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

Проверка:

python -c "import dependency_injector, celery, fastapi, sqlalchemy, asyncpg, pgvector, yfinance, scipy, numpy, greenlet; print('OK')"

Должно вывести OK.

### 4. Создать .env

Copy-Item .env.example .env
Get-Content .env

Внутри должно быть:

DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5433/stocks
DATABASE_URL_ASYNC=postgresql+asyncpg://postgres:postgres@localhost:5433/stocks

### 5. Поднять базу данных

Docker Desktop должен быть запущен (иконка кита в трее зелёная).

docker compose up -d db
docker compose ps

Дождись статуса "db ... Up (healthy)". Первый раз скачивается образ
pgvector/pgvector:pg16 — это 1–2 минуты.

### 6. Создать расширение pgvector и таблицы (один раз)

Порядок важен: сначала расширение, потом таблицы.

docker compose exec db psql -U postgres -d stocks -c "CREATE EXTENSION IF NOT EXISTS vector;"

Проверить:

docker compose exec db psql -U postgres -d stocks -c "\dx"

В списке должна быть строка vector.

Теперь таблицы:

python -c "import asyncio; from app.infrastructure.database import ensure_pgvector_extension; asyncio.run(ensure_pgvector_extension())"
python -c "from app.infrastructure.db.connection import init_db; init_db()"

Проверить:

docker compose exec db psql -U postgres -d stocks -c "\dt"

Ожидаешь 5 таблиц: stocks, time_series, stock_forecasts, users1, user_actions.

### 7. Запустить FastAPI

python -m uvicorn app.main:app --reload

В логах:

INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Application startup complete.

Открой http://localhost:8000/docs. Это окно не закрывай — API работает,
пока оно открыто.

### 8. (Опционально) Celery для расписания

Нужно только для автоматической синхронизации по расписанию (пн–пт 21:30 UTC).
Для ручного запуска через Swagger не требуется.

В двух новых окнах PowerShell:

cd C:\...\stock-recommender\backend
.\venv\Scripts\Activate.ps1

Окно B — worker (на Windows обязателен --pool=solo):

python -m celery -A app.infrastructure.scheduler.celery_app worker -l info --pool=solo

Окно C — beat:

python -m celery -A app.infrastructure.scheduler.celery_app beat -l info

## Первичная загрузка данных

Открой http://localhost:8000/docs и выполни по порядку.

### 1. POST /api/market/sync -> Execute

Загрузка ~47 тикеров x 20 лет из yfinance. Займёт 3–10 минут, иногда дольше
(yfinance может троттлить). В окне uvicorn пойдут логи
"успешно записано/обновлено записей: N".

Проверка:

docker compose exec db psql -U postgres -d stocks -c "SELECT count(*) FROM stocks;"
docker compose exec db psql -U postgres -d stocks -c "SELECT count(*) FROM time_series;"

Ожидаешь 47 и ~235 000 соответственно.

### 2. POST /api/v1/users/ -> Execute

Тело:

{
  "name": "Алексей",
  "age": 25,
  "gender": "М",
  "region": "Москва",
  "budget": 50000,
  "strategy": "Агрессивная"
}

Минимальный бюджет $1,000. Запомни id из ответа.

### 3. POST /api/v1/recommendations/actions -> 3–5 раз

С разными тикерами из TRACKED_TICKERS:

{"user_id": 1, "ticker": "AAPL", "action_type": "buy", "weight": 1.0}
{"user_id": 1, "ticker": "MSFT", "action_type": "buy", "weight": 0.8}
{"user_id": 1, "ticker": "NVDA", "action_type": "view", "weight": 0.5}

Тикер должен существовать в stocks (то есть sync уже прошёл).

### 4. POST /api/v1/recommendations/retrain -> Execute

Обучает 3-мерные эмбеддинги (SLSQP) для всех пользователей и акций.
Этот шаг обязателен: до него stocks.embedding IS NULL, и рекомендатор
возвращает только CASH-портфель.

### 5. GET /api/v1/recommendations/1/portfolios -> Execute

Вернёт 2 портфеля: "Векторный Топ-Выбор" и "Межсекторальный Геометрический"
(или "Векторный Консервативный" для стратегии "Консервативная").

## Эндпоинты

Market data (/api/market):
- GET  /api/market/series — последние 100 точек временных рядов
- POST /api/market/sync — синхронизация yfinance
- POST /api/market/clear — очистить stocks + time_series

Users (/api/v1/users):
- POST   /api/v1/users/
- GET    /api/v1/users/
- GET    /api/v1/users/{user_id}
- PUT    /api/v1/users/{user_id}
- DELETE /api/v1/users/{user_id}

Recommendations (/api/v1/recommendations):
- GET  /api/v1/recommendations/{user_id}/portfolios
- POST /api/v1/recommendations/actions
- POST /api/v1/recommendations/retrain

Health:
- GET /health

## Полезные команды

# Все таблицы
docker compose exec db psql -U postgres -d stocks -c "\dt"

# Структура таблицы
docker compose exec db psql -U postgres -d stocks -c "\d stocks"

# Последние 20 точек по AAPL
docker compose exec db psql -U postgres -d stocks -c "SELECT t.timestamp, t.value FROM time_series t JOIN stocks s ON t.stock_id=s.id WHERE s.ticker='AAPL' ORDER BY t.timestamp DESC LIMIT 20;"

# Проверить pgvector
docker compose exec db psql -U postgres -d stocks -c "SELECT '[1,2,3]'::vector <=> '[3,2,1]'::vector;"

# Остановить контейнеры (данные сохраняются)
docker compose down

# Полный сброс (удаляет данные)
docker compose down -v

## Типичные проблемы

docker не распознаётся в PowerShell. Docker Desktop установлен, но его папка
не в PATH. Если Docker Desktop запущен — добавь PATH один раз:

$dockerPath = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin"
$currentPath = [Environment]::GetEnvironmentVariable('PATH', 'User')
if ($currentPath -notlike "*$dockerPath*") {
    [Environment]::SetEnvironmentVariable('PATH', "$currentPath;$dockerPath", 'User')
}

Закрой все окна PowerShell и открой новое. Обход на одну сессию:

$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"

ModuleNotFoundError: dependency_injector. Зависимости не установились
в активную venv. Проверь:

python -c "import sys; print(sys.executable)"

Путь должен содержать backend\venv. Если нет — активируй venv и повтори
pip install -r requirements.txt.

ImportError: requires the Python 'greenlet' library. Установи:

python -m pip install greenlet

или:

python -m pip install "sqlalchemy[asyncio]"

unknown type: public.vector / type "vector" does not exist. Расширение
ещё не создано. Порядок:

docker compose exec db psql -U postgres -d stocks -c "CREATE EXTENSION IF NOT EXISTS vector;"
python -c "import asyncio; from app.infrastructure.database import ensure_pgvector_extension; asyncio.run(ensure_pgvector_extension())"
python -c "from app.infrastructure.db.connection import init_db; init_db()"

На будущее: после docker compose down -v сначала создай расширение через
psql, потом запускай Python-скрипты.

ConnectionResetError / connection was closed. Обычно значит, что подключение
ушло на локальный PostgreSQL (порт 5432) вместо Docker-базы. Проверь .env —
там должен быть 5433.

UnicodeDecodeError: 'utf-8' codec can't decode byte 0xc2. То же самое:
подключение не к Docker-базе. Проверь порт в .env. Если порт верный, добавь
в app/infrastructure/db/connection.py:

engine = create_engine(DATABASE_URL, connect_args={"client_encoding": "utf8"})

celery не распознаётся / worker падает на Windows. Запускай через python -m
и обязательно с --pool=solo:

python -m celery -A app.infrastructure.scheduler.celery_app worker -l info --pool=solo
python -m celery -A app.infrastructure.scheduler.celery_app beat -l info

Для ручной синхронизации через Swagger Celery не нужен — POST /api/market/sync
выполняется синхронно в рамках HTTP-запроса.

GET /recommendations/{id}/portfolios возвращает только CASH-портфель.
У акций нет эмбеддингов. Пройди шаги 2 -> 3 -> 4 -> 5 из раздела
"Первичная загрузка данных".

git commit просит email/name. Первый коммит не создаётся, пока Git не знает
автора:

git config --global user.name "Твоё Имя"
git config --global user.email "твой-email@example.com"
git commit -m "Initial commit"
git push -u origin main



## Структура репозитория

stock-recommender/
├── README.md
├── backend/
│   ├── app/
│   │   ├── domain/          # сущности, интерфейсы, доменные сервисы
│   │   ├── infrastructure/  # БД, yfinance, Celery, ML-тренер
│   │   ├── use_cases/       # сценарии синхронизации
│   │   ├── presentation/    # FastAPI роутеры и схемы
│   │   ├── container.py     # DI-контейнер
│   │   └── main.py          # FastAPI app
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── .env.example
│   ├── .gitignore
│   └── .dockerignore
└── frontend/
    └── README.md

В git не попадают: venv/, .env, __pycache__/, celery_*.sqlite,
данные БД (они в Docker volume backend_pgdata вне папки проекта).
