from dependency_injector import containers, providers

from app.infrastructure.db.connection import SessionLocal
from app.infrastructure.db.time_series_repository import (
    PostgresTimeSeriesRepository,
)
from app.infrastructure.services.yfinance_service import YFinanceService
from app.use_cases.sync_use_cases import (
    SyncPipelineUseCase, GetAllSeriesUseCase, ClearDatabaseUseCase,
)


class Container(containers.DeclarativeContainer):
    db_session = providers.Factory(SessionLocal)

    time_series_repository = providers.Factory(
        PostgresTimeSeriesRepository,
        session=db_session,
    )

    market_service = providers.Factory(YFinanceService)

    sync_pipeline_use_case = providers.Factory(
        SyncPipelineUseCase,
        service=market_service,
        repository=time_series_repository,
    )

    get_all_series_use_case = providers.Factory(
        GetAllSeriesUseCase,
        repository=time_series_repository,
    )

    clear_db_use_case = providers.Factory(
        ClearDatabaseUseCase,
        repository=time_series_repository,
    )