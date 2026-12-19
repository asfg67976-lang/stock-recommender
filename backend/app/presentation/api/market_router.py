from fastapi import APIRouter, Depends
from dependency_injector.wiring import inject, Provide

from app.container import Container
from app.domain.constants import TRACKED_TICKERS
from app.use_cases.sync_use_cases import (
    SyncPipelineUseCase, GetAllSeriesUseCase, ClearDatabaseUseCase,
)
from app.presentation.api.market_schemas import (
    DashboardResponse, TimeSeriesResponse,
)

router = APIRouter(prefix="/api/market", tags=["Market data"])


@router.get("/series", response_model=DashboardResponse)
@inject
def get_series(
    series_use_case: GetAllSeriesUseCase = Depends(
        Provide[Container.get_all_series_use_case]
    ),
):
    points = series_use_case.execute()
    has_data = series_use_case.has_data()

    return DashboardResponse(
        tickers=TRACKED_TICKERS,
        has_data=has_data,
        total_records=len(points),
        points=[
            TimeSeriesResponse(
                ticker=p.ticker,
                time_frame=p.time_frame,
                timestamp=p.timestamp,
                value=p.value,
            )
            for p in points[:100]
        ],
    )


@router.post("/sync")
@inject
def sync_data(
    pipeline: SyncPipelineUseCase = Depends(
        Provide[Container.sync_pipeline_use_case]
    ),
):
    pipeline.run(tickers=TRACKED_TICKERS)
    return {"status": "ok", "message": "Синхронизация завершена"}


@router.post("/clear")
@inject
def clear_data(
    clear_use_case: ClearDatabaseUseCase = Depends(
        Provide[Container.clear_db_use_case]
    ),
):
    clear_use_case.execute()
    return {"status": "ok", "message": "База данных очищена"}