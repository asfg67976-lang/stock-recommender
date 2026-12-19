# Frontend

Фронтенд реализован на Swagger UI, который FastAPI отдаёт автоматически.

После запуска бэкенда открой:

- Swagger UI:       http://localhost:8000/docs
- ReDoc:            http://localhost:8000/redoc
- OpenAPI JSON:     http://localhost:8000/openapi.json

## Разделы API

### Market data (`/api/market`)
- `GET  /api/market/series`  — последние 100 точек временных рядов
- `POST /api/market/sync`    — запустить синхронизацию yfinance
- `POST /api/market/clear`   — очистить таблицы stocks + time_series

### Users (`/api/v1/users`)
- `POST   /api/v1/users/`          — создать пользователя
- `GET    /api/v1/users/`          — список пользователей
- `GET    /api/v1/users/{user_id}` — получить пользователя
- `PUT    /api/v1/users/{user_id}` — обновить
- `DELETE /api/v1/users/{user_id}` — удалить

### Recommendations (`/api/v1/recommendations`)
- `GET  /api/v1/recommendations/{user_id}/portfolios` — портфели пользователя
- `POST /api/v1/recommendations/actions`             — записать действие
- `POST /api/v1/recommendations/retrain`             — пересчитать эмбеддинги

## Быстрый старт через Swagger

1. `POST /api/market/sync` — загрузить исторические данные.
2. `POST /api/v1/users/` — создать пользователя (минимум $1,000 бюджет).
3. `POST /api/v1/recommendations/actions` — записать действия пользователя
   по тикерам (например, `{"user_id": 1, "ticker": "AAPL", "action_type": "buy", "weight": 1.0}`).
4. `POST /api/v1/recommendations/retrain` — обучить эмбеддинги.
5. `GET  /api/v1/recommendations/{user_id}/portfolios` — получить портфели.