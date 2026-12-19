from datetime import datetime, timedelta
from typing import List

from app.domain.entities import Stock, FetchParams, TimeSeriesPoint
from app.domain.interfaces import IMarketService, ITimeSeriesRepository


class InitialFullLoadUseCase:
    def __init__(self, service: IMarketService, repository: ITimeSeriesRepository):
        self.service = service
        self.repository = repository

    def execute(self, stocks: List[Stock]) -> None:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365 * 20)
        params = FetchParams(stocks=stocks, start=start_date, end=end_date)
        points = self.service.fetch(params)
        self.repository.save(points)


class WeeklyUpdateUseCase:
    def __init__(self, service: IMarketService, repository: ITimeSeriesRepository):
        self.service = service
        self.repository = repository

    def execute(self, stocks: List[Stock]) -> None:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)
        params = FetchParams(stocks=stocks, start=start_date, end=end_date)
        points = self.service.fetch(params)
        self.repository.save(points)


class SyncPipelineUseCase:
    def __init__(self, service: IMarketService, repository: ITimeSeriesRepository):
        self.repository = repository
        self.initial_load = InitialFullLoadUseCase(service, repository)
        self.weekly_update = WeeklyUpdateUseCase(service, repository)

    def run(self, tickers: List[str]) -> None:
        stocks = [
            Stock(id=idx + 1, ticker=ticker, service_id="default")
            for idx, ticker in enumerate(tickers)
        ]
        if not self.repository.exists():
            self.initial_load.execute(stocks)
        else:
            self.weekly_update.execute(stocks)


class GetAllSeriesUseCase:
    def __init__(self, repository: ITimeSeriesRepository):
        self.repository = repository

    def execute(self) -> List[TimeSeriesPoint]:
        return self.repository.get_all()

    def has_data(self) -> bool:
        return self.repository.exists()


class ClearDatabaseUseCase:
    def __init__(self, repository: ITimeSeriesRepository):
        self.repository = repository

    def execute(self) -> None:
        self.repository.clear()