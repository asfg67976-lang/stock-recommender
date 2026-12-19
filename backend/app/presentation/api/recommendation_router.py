from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.interfaces import IRecommenderService
from app.domain.services import RecommenderService
from app.infrastructure.database import get_db_session
from app.infrastructure.db.async_repositories import (
    PostgresUserRepository, PgVectorStockRepository,
    PostgresActionRepository,
)
from app.infrastructure.ml.trainer import ScipyEmbeddingTrainer
from app.presentation.api.recommendation_schemas import (
    ActionCreateSchema, UserRecommendationResponseSchema,
)

rec_router = APIRouter(
    prefix="/api/v1/recommendations",
    tags=["Recommendations"],
)


def get_recommender_service(
    session: AsyncSession = Depends(get_db_session),
) -> IRecommenderService:
    return RecommenderService(
        user_repo=PostgresUserRepository(session),
        stock_repo=PgVectorStockRepository(session),
        action_repo=PostgresActionRepository(session),
        trainer=ScipyEmbeddingTrainer(),
    )


@rec_router.get(
    "/{user_id}/portfolios",
    response_model=UserRecommendationResponseSchema,
)
async def get_user_portfolios(
    user_id: int,
    service: IRecommenderService = Depends(get_recommender_service),
):
    try:
        return await service.get_user_recommendations(user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@rec_router.post("/actions", status_code=status.HTTP_201_CREATED)
async def add_user_action(
    data: ActionCreateSchema,
    service: IRecommenderService = Depends(get_recommender_service),
):
    try:
        await service.record_user_action(
            data.user_id, data.ticker, data.action_type, data.weight
        )
        return {
            "status": "ok",
            "message": f"Действие по {data.ticker} сохранено",
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@rec_router.post("/retrain")
async def retrain_vectors(
    service: IRecommenderService = Depends(get_recommender_service),
):
    try:
        msg = await service.retrain_vectors()
        return {"status": "ok", "detail": msg}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))