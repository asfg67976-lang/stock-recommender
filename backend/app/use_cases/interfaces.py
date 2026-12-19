# Ре-экспорт для обратной совместимости 
from app.domain.interfaces import (  # noqa: F401
    IMarketService, ITimeSeriesRepository,
)

__all__ = ["IMarketService", "ITimeSeriesRepository"]