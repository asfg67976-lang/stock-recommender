from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional




@dataclass
class Stock:
    id: int
    ticker: str         
    service_id: str


@dataclass
class TimeSeriesPoint:
    stock_id: int
    ticker: str
    time_frame: str
    timestamp: datetime
    value: float


@dataclass
class FetchParams:
    stocks: List[Stock]
    start: datetime
    end: datetime


#  Сущности рекомендательной системы 

@dataclass
class UserEntity:
    id: Optional[int]
    name: str
    age: int
    gender: str
    region: str
    budget: float
    strategy: str
    embedding: Optional[List[float]] = None


@dataclass
class StockEntity:
    ticker: str
    sector: str
    risk_level: str
    current_price: float
    embedding: Optional[List[float]] = None
    expected_return: float = 0.0
    forecast_confidence: float = 0.5
    downside_risk: float = 0.0
    is_tradable: bool = True
    cosine_similarity: float = 0.0


@dataclass
class TickerMetrics:
    ticker: str
    cagr: float
    ann_vol: float
    max_dd: float
    sharpe: float
    n_days: int