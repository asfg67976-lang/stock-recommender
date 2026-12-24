# Stock Forecast + Recommender

* `backend/` — FastAPI, SQLAlchemy, PostgreSQL + pgvector, Celery, yfinance
* `frontend/` — Swagger UI, который FastAPI отдаёт автоматически (взаимодействие через `http://localhost:8000/docs`)

## Стек

* FastAPI, Uvicorn, Pydantic
* PostgreSQL 16 + pgvector (`pgvector/pgvector:pg16`)
* SQLAlchemy 2.x (sync + async), asyncpg, psycopg2
* dependency-injector
* Celery + Celery Beat (SQLite-broker)
* yfinance, pandas, scipy, numpy
* Docker, docker compose

## Требования

* Python 3.11+ (проверено на 3.12)
* Docker Desktop для Windows
* Git

Если при установке Docker Desktop возникает ошибка про `Virtual Machine Platform`, выполните в PowerShell от имени администратора и перезагрузите ПК:

```powershell
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart
```

> **Важно про порт 5432:** Docker-контейнер Postgres проброшен на хост-порт `5433`, чтобы не конфликтовать с локальным PostgreSQL на порту `5432`. Все строки подключения в `.env` используют `5433`.

---

## Запуск с нуля

Все команды выполняются в PowerShell.

### 1. Клонировать репозиторий и перейти в `backend`

```powershell
git clone https://github.com
cd stock-recommender\backend
```

### 2. Создать и активировать `venv`

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Если PowerShell блокирует выполнение скриптов (подтвердите `Y`):

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### 3. Установить зависимости

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Проверка установки (должно вывести `OK`):

```powershell
python -c "import dependency_injector, celery, fastapi, sqlalchemy, asyncpg, pgvector, yfinance, scipy, numpy, greenlet; print('OK')"
```

### 4. Создать `.env`

```powershell
Copy-Item .env.example .env
Get-Content .env
```

Ожидаемое содержимое `.env`:

```env
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5433/stocks
DATABASE_URL_ASYNC=postgresql+asyncpg://postgres:postgres@localhost:5433/stocks
```

### 5. Поднять базу данных

Убедитесь, что Docker Desktop запущен, и поднимите контейнер:

```powershell
docker compose up -d db
docker compose ps
```

Дождитесь статуса `db ... Up (healthy)` (при первом запуске скачивание образа займёт 1–2 минуты).

### 6. Создать расширение `pgvector` и таблицы (один раз)

**Шаг 1 — активировать расширение `vector`:**

```powershell
docker compose exec db psql -U postgres -d stocks -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

Проверить список расширений (должна быть строка `vector`):

```powershell
docker compose exec db psql -U postgres -d stocks -c "\dx"
```

**Шаг 2 — создать таблицы:**

```powershell
python -c "import asyncio; from app.infrastructure.database import ensure_pgvector_extension; asyncio.run(ensure_pgvector_extension())"
python -c "from app.infrastructure.db.connection import init_db; init_db()"
```

Проверить список таблиц (ожидается 5 таблиц: `stocks`, `time_series`, `stock_forecasts`, `users1`, `user_actions`):

```powershell
docker compose exec db psql -U postgres -d stocks -c "\dt"
```

### 7. Запустить FastAPI

```powershell
python -m uvicorn app.main:app --reload
```

После появления строки `Uvicorn running on http://127.0.0.1:8000` откройте `http://localhost:8000/docs` (не закрывайте окно терминала, пока работаете с API).

### 8. (Опционально) Celery для расписания

Нужно только для автоматической синхронизации по расписанию (пн–пт 21:30 UTC). Для ручного запуска через Swagger не требуется.

В двух новых окнах PowerShell перейдите в проект и активируйте окружение:

```powershell
cd stock-recommender\backend
.\venv\Scripts\Activate.ps1
```

**Окно B — worker (на Windows обязателен `--pool=solo`):**

```powershell
python -m celery -A app.infrastructure.scheduler.celery_app worker -l info --pool=solo
```

**Окно C — beat:**

```powershell
python -m celery -A app.infrastructure.scheduler.celery_app beat -l info
```
---

## Первичная загрузка данных

Откройте `http://localhost:8000/docs` и выполните запросы по порядку:

### 1. `POST /api/market/sync` -> Execute

Загружает ~47 тикеров за 20 лет из `yfinance` (занимает 3–10 минут). Проверка количества записей (ожидается `47` и `~235 000`):

```powershell
docker compose exec db psql -U postgres -d stocks -c "SELECT count(*) FROM stocks;"
docker compose exec db psql -U postgres -d stocks -c "SELECT count(*) FROM time_series;"
```

### 2. `POST /api/v1/users/` -> Execute

Тело запроса (минимальный бюджет `$1,000`, запомните `id` из ответа):

```json
{
  "name": "Алексей",
  "age": 25,
  "gender": "М",
  "region": "Москва",
  "budget": 50000,
  "strategy": "Агрессивная"
}
```

### 3. `POST /api/v1/recommendations/actions` -> 3–5 раз

Отправьте несколько запросов с разными тикерами из `TRACKED_TICKERS` (тикер уже должен быть загружен в `stocks`):

```json
{"user_id": 1, "ticker": "AAPL", "action_type": "buy", "weight": 1.0}
```

```json
{"user_id": 1, "ticker": "MSFT", "action_type": "buy", "weight": 0.8}
```

```json
{"user_id": 1, "ticker": "NVDA", "action_type": "view", "weight": 0.5}
```

### 4. `POST /api/v1/recommendations/retrain` -> Execute

Обучает 3-мерные эмбеддинги (SLSQP) для пользователей и акций (до этого шага рекомендатор возвращает только `CASH`-портфель).

### 5. `GET /api/v1/recommendations/1/portfolios` -> Execute

Возвращает 2 портфеля: **«Векторный Топ-Выбор»** и **«Межсекторальный Геометрический»** (или **«Векторный Консервативный»** для стратегии «Консервативная»).

---

## Эндпоинты

**Market data (`/api/market`):**

* `GET /api/market/series` — последние 100 точек временных рядов
* `POST /api/market/sync` — синхронизация `yfinance`
* `POST /api/market/clear` — очистить `stocks` и `time_series`

**Users (`/api/v1/users`):**

* `POST /api/v1/users/`
* `GET /api/v1/users/`
* `GET /api/v1/users/{user_id}`
* `PUT /api/v1/users/{user_id}`
* `DELETE /api/v1/users/{user_id}`

**Recommendations (`/api/v1/recommendations`):**

* `GET /api/v1/recommendations/{user_id}/portfolios`
* `POST /api/v1/recommendations/actions`
* `POST /api/v1/recommendations/retrain`

**Health:**

* `GET /health`

---

## Полезные команды

Список всех таблиц:

```powershell
docker compose exec db psql -U postgres -d stocks -c "\dt"
```

Структура таблицы `stocks`:

```powershell
docker compose exec db psql -U postgres -d stocks -c "\d stocks"
```

Последние 20 точек по `AAPL`:

```powershell
docker compose exec db psql -U postgres -d stocks -c "SELECT t.timestamp, t.value FROM time_series t JOIN stocks s ON t.stock_id=s.id WHERE s.ticker='AAPL' ORDER BY t.timestamp DESC LIMIT 20;"
```

Проверка работы `pgvector`:

```powershell
docker compose exec db psql -U postgres -d stocks -c "SELECT '[1,2,3]'::vector <=> '[3,2,1]'::vector;"
```

Остановить контейнеры (данные сохраняются):

```powershell
docker compose down
```

Полный сброс (удаляет данные и volume):

```powershell
docker compose down -v
```

---

## Типичные проблемы

### `docker` не распознаётся в PowerShell

Добавьте путь к Docker Desktop в `PATH` на постоянной основе и перезапустите терминал:

```powershell
$dockerPath = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin"
$currentPath = [Environment]::GetEnvironmentVariable('PATH', 'User')
if ($currentPath -notlike "*$dockerPath*") {
    [Environment]::SetEnvironmentVariable('PATH', "$currentPath;$dockerPath", 'User')
}
```

Или временно для текущей сессии PowerShell:

```powershell
$env:Path = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:Path"
```

### `ModuleNotFoundError: dependency_injector`

Зависимости не установлены в активную `venv`. Проверьте путь к интерпретатору (должен содержать `backend\venv`):

```powershell
python -c "import sys; print(sys.executable)"
```

### `ImportError: requires the Python 'greenlet' library`

Установите `greenlet` или `sqlalchemy[asyncio]`:

```powershell
python -m pip install greenlet
```

### `unknown type: public.vector` / `type "vector" does not exist`

Расширение ещё не создано (выполняйте строго по порядку):

```powershell
docker compose exec db psql -U postgres -d stocks -c "CREATE EXTENSION IF NOT EXISTS vector;"
python -c "import asyncio; from app.infrastructure.database import ensure_pgvector_extension; asyncio.run(ensure_pgvector_extension())"
python -c "from app.infrastructure.db.connection import init_db; init_db()"
```

### `ConnectionResetError` / `connection was closed` / `UnicodeDecodeError`

Подключение ушло на локальный PostgreSQL (порт `5432`) вместо Docker-базы. Проверьте, что в `.env` указан порт `5433`. Если порт верный, добавьте кодировку в `app/infrastructure/db/connection.py`:

```python
engine = create_engine(DATABASE_URL, connect_args={"client_encoding": "utf8"})
```

### `celery` не распознаётся или падает на Windows

Запускайте через `python -m` и обязательно с флагом `--pool=solo`:

```powershell
python -m celery -A app.infrastructure.scheduler.celery_app worker -l info --pool=solo
python -m celery -A app.infrastructure.scheduler.celery_app beat -l info
```

### `GET /recommendations/{id}/portfolios` возвращает только `CASH`-портфель

У акций нет эмбеддингов. Пройдите шаги 2–5 из раздела «Первичная загрузка данных».

### `git commit` просит `email` и `name`

```powershell
git config --global user.name "Твоё Имя"
git config --global user.email "твой-email@example.com"
git commit -m "Initial commit"
git push -u origin main
```

---

## Структура репозитория

```text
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
```

В Git не попадают: `venv/`, `.env`, `__pycache__/`, `celery_*.sqlite` и данные БД (хранятся в Docker volume `backend_pgdata` вне папки проекта).
