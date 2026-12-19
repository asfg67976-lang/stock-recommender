from datetime import datetime
from typing import List

from pydantic import BaseModel


class TimeSeriesResponse(BaseModel):
    ticker: str
    time_frame: str
    timestamp: datetime
    value: float


class DashboardResponse(BaseModel):
    tickers: List[str]
    has_data: bool
    total_records: int
    points: List[TimeSeriesResponse]