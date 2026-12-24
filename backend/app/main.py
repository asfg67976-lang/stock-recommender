from contextlib import asynccontextmanager

from fastapi import FastAPI
from app.presentation.api.market_router import router as market_router
from app.presentation.api.user_router import router as user_router
from app.presentation.api.recommendation_router import rec_router
from app.presentation.api.archetype_router import router as archetype_router
from app.container import Container
from app.infrastructure.database import ensure_pgvector_extension
from app.infrastructure.db.connection import init_db
from app.presentation.api.market_router import router as market_router
from app.presentation.api.user_router import router as user_router
from app.presentation.api.recommendation_router import (
    rec_router,
)

container = Container()
container.wire(
    modules=[
        "app.presentation.api.market_router",
        "app.infrastructure.scheduler.celery_app",
    ]
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_pgvector_extension()
    init_db()
    yield


app = FastAPI(
    title="Stock Forecast + Recommender",
    description="Синхронизация котировок (yfinance) + рекомендательная система (pgvector)",
    version="1.0.0",
    lifespan=lifespan,
)

# Market data 
app.include_router(market_router)
# Users CRUD 
app.include_router(user_router)
# Recommendations 
app.include_router(rec_router)
app.include_router(archetype_router)


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}