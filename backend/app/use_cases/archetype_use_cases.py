import random
from typing import List

from app.domain.entities import UserEntity, TickerMetrics
from app.domain.interfaces import (
    IAnalyticsRepository,
    IUserRepository,
    IActionRepository,
)
from app.domain.services import _generate_cold_start_embedding

STRATEGIES = ["Консервативная", "Сбалансированная", "Агрессивная"]

AGE_RANGES = {
    "Консервативная": (45, 70),
    "Сбалансированная": (30, 55),
    "Агрессивная": (20, 40),
}
BUDGET_RANGES = {
    "Консервативная": (50000, 300000),
    "Сбалансированная": (30000, 150000),
    "Агрессивная": (5000, 80000),
}
REGIONS = ["Москва", "Санкт-Петербург", "Минск", "Казань"]
GENDERS = ["М", "Ж"]


class GenerateArchetypesUseCase:
    def __init__(
        self,
        analytics_repo: IAnalyticsRepository,
        user_repo: IUserRepository,
        action_repo: IActionRepository,
    ):
        self.analytics_repo = analytics_repo
        self.user_repo = user_repo
        self.action_repo = action_repo

    async def execute(
        self, n_per_archetype: int = 3, n_actions: int = 4
    ) -> dict:
        metrics = await self.analytics_repo.get_ticker_metrics()
        if not metrics:
            raise ValueError(
                "Нет данных в time_series — сначала POST /api/market/sync"
            )

        by_ticker = {m.ticker: m for m in metrics}
        created_ids: List[int] = []

        for strategy in STRATEGIES:
            pool = self._classify_pool(metrics, strategy)
            for success in (True, False):
                tickers = self._pick(
                    pool, by_ticker, success, k=n_actions + 2
                )
                for i in range(n_per_archetype):
                    if not tickers:
                        break
                    start = i % len(tickers)
                    selected = (
                        tickers[start:] + tickers[:start]
                    )[:n_actions]
                    user = await self._create_user(strategy, success, selected)
                    created_ids.append(user.id)

        return {
            "created": len(created_ids),
            "user_ids": created_ids,
            "message": "Next: POST /api/v1/recommendations/retrain",
        }

    def _classify_pool(
        self, metrics: List[TickerMetrics], strategy: str
    ) -> List[str]:
        by_vol = sorted(metrics, key=lambda m: m.ann_vol)
        n = len(by_vol)
        third = n // 3
        if strategy == "Консервативная":
            return [m.ticker for m in by_vol[:third]]
        elif strategy == "Сбалансированная":
            return [m.ticker for m in by_vol[third:2 * third]]
        return [m.ticker for m in by_vol[2 * third:]]

    def _pick(
        self,
        pool: List[str],
        by_ticker: dict,
        success: bool,
        k: int,
    ) -> List[str]:
        if success:
            ranked = sorted(
                pool, key=lambda t: by_ticker[t].sharpe, reverse=True
            )
        else:
            ranked = sorted(
                pool, key=lambda t: by_ticker[t].sharpe
            )
        return ranked[:k]

    async def _create_user(
        self, strategy: str, success: bool, tickers: List[str]
    ) -> UserEntity:
        age = random.randint(*AGE_RANGES[strategy])
        budget = float(random.randint(*BUDGET_RANGES[strategy]))
        label = "Успешный" if success else "Неуспешный"

        entity = UserEntity(
            id=None,
            name=f"[ARCH] {label} {strategy[:7].lower()}",
            age=age,
            gender=random.choice(GENDERS),
            region=random.choice(REGIONS),
            budget=budget,
            strategy=strategy,
            embedding=_generate_cold_start_embedding(age, strategy),
        )
        created = await self.user_repo.create(entity)

        for i, ticker in enumerate(tickers):
            if success:
                weight = round(1.0 - i * 0.1, 2)
                action_type = "buy"
            else:
                weight = round(-0.5 - i * 0.1, 2)
                action_type = "sell_loss"
            await self.action_repo.upsert_action(
                created.id, ticker, action_type, weight
            )
        return created