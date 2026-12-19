from typing import List

from pydantic import BaseModel


class ActionCreateSchema(BaseModel):
    user_id: int
    ticker: str
    action_type: str
    weight: float


class RankedStockSchema(BaseModel):
    ticker: str
    sector: str
    risk_level: str
    current_price: float
    cosine_similarity: float
    final_vector_score: float


class PortfolioPositionSchema(BaseModel):
    ticker: str
    sector: str
    risk_level: str
    share_pct: float
    allocated_money: float
    price_per_share: float
    shares_to_buy: int


class PortfolioSchema(BaseModel):
    title: str
    positions: List[PortfolioPositionSchema]
    remaining_cash: float


class UserRecommendationResponseSchema(BaseModel):
    user_id: int
    user_name: str
    strategy: str
    budget: float
    ranked_stocks: List[RankedStockSchema]
    portfolios: List[PortfolioSchema]