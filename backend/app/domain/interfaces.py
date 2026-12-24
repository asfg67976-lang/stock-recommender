from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Tuple
from app.domain.entities import TickerMetrics

from app.domain.entities import (
    FetchParams, TimeSeriesPoint,
    UserEntity, StockEntity,
)


#  интерфейсы синхронизации 

class IMarketService(ABC):
    @abstractmethod
    def fetch(self, params: FetchParams) -> List[TimeSeriesPoint]:
        pass


class ITimeSeriesRepository(ABC):
    @abstractmethod
    def exists(self) -> bool:
        pass

    @abstractmethod
    def save(self, points: List[TimeSeriesPoint]) -> None:
        pass

    @abstractmethod
    def get_all(self) -> List[TimeSeriesPoint]:
        pass

    @abstractmethod
    def clear(self) -> None:
        pass


#  DTO пользователей и рекомендаций 

@dataclass
class UserInputDTO:
    name: str
    age: int
    gender: str
    region: str
    budget: float
    strategy: str


@dataclass
class UserOutputDTO:
    id: int
    name: str
    age: int
    gender: str
    region: str
    budget: float
    strategy: str


@dataclass
class RankedStockDTO:
    ticker: str
    sector: str
    risk_level: str
    current_price: float
    cosine_similarity: float
    final_vector_score: float


@dataclass
class PortfolioPositionDTO:
    ticker: str
    sector: str
    risk_level: str
    share_pct: float
    allocated_money: float
    price_per_share: float
    shares_to_buy: int


@dataclass
class PortfolioDTO:
    title: str
    positions: List[PortfolioPositionDTO]
    remaining_cash: float


@dataclass
class UserRecommendationOutputDTO:
    user_id: int
    user_name: str
    strategy: str
    budget: float
    ranked_stocks: List[RankedStockDTO]
    portfolios: List[PortfolioDTO]


#  интерфейсы репозиториев 

class IUserRepository(ABC):
    @abstractmethod
    async def get_by_id(self, user_id: int) -> Optional[UserEntity]:
        pass

    @abstractmethod
    async def get_all(self) -> List[UserEntity]:
        pass

    @abstractmethod
    async def create(self, user: UserEntity) -> UserEntity:
        pass

    @abstractmethod
    async def update(self, user: UserEntity) -> Optional[UserEntity]:
        pass

    @abstractmethod
    async def delete(self, user_id: int) -> bool:
        pass

    @abstractmethod
    async def update_embedding(
        self, user_id: int, embedding: List[float]
    ) -> None:
        pass


class IStockRepository(ABC):
    @abstractmethod
    async def get_all_stocks(self) -> List[StockEntity]:
        pass

    @abstractmethod
    async def get_tradable_candidates_by_vector(
        self, user_embedding: List[float], limit: int = 20
    ) -> List[StockEntity]:
        pass

    @abstractmethod
    async def update_embedding(self, ticker: str, embedding: List[float]) -> None:
        pass


class IActionRepository(ABC):
    @abstractmethod
    async def upsert_action(
        self, user_id: int, ticker: str, action_type: str, weight: float
    ) -> None:
        pass

    @abstractmethod
    async def get_all_actions(self) -> List[Tuple[int, str, float]]:
        pass


class IEmbeddingTrainer(ABC):
    @abstractmethod
    def train(
        self,
        user_ids: List[int],
        tickers: List[str],
        actions: List[Tuple[int, str, float]],
        k: int = 3,
    ) -> Tuple[dict[int, List[float]], dict[str, List[float]]]:
        pass


#  интерфейсы сервисов 

class IUserService(ABC):
    @abstractmethod
    async def get_user(self, user_id: int) -> UserOutputDTO:
        pass

    @abstractmethod
    async def get_all_users(self) -> List[UserOutputDTO]:
        pass

    @abstractmethod
    async def register_user(self, user_data: UserInputDTO) -> UserOutputDTO:
        pass

    @abstractmethod
    async def update_user(
        self, user_id: int, updated_data: UserInputDTO
    ) -> UserOutputDTO:
        pass

    @abstractmethod
    async def delete_user(self, user_id: int) -> None:
        pass


class IRecommenderService(ABC):
    @abstractmethod
    async def get_user_recommendations(
        self, user_id: int
    ) -> UserRecommendationOutputDTO:
        pass

    @abstractmethod
    async def record_user_action(
        self, user_id: int, ticker: str, action_type: str, weight: float
    ) -> None:
        pass

    @abstractmethod
    async def retrain_vectors(self) -> str:
        pass

class IAnalyticsRepository(ABC):
    @abstractmethod
    async def get_ticker_metrics(self) -> List[TickerMetrics]:
        pass