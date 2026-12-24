from typing import List

import numpy as np
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import TickerMetrics
from app.domain.interfaces import IAnalyticsRepository


class PostgresAnalyticsRepository(IAnalyticsRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_ticker_metrics(self) -> List[TickerMetrics]:
        rows = (await self.session.execute(text("""
            SELECT s.ticker, t.value
            FROM time_series t
            JOIN stocks s ON s.id = t.stock_id
            WHERE t.time_frame = '1d'
            ORDER BY s.ticker, t.timestamp
        """))).all()

        by_ticker: dict[str, list[float]] = {}
        for ticker, val in rows:
            by_ticker.setdefault(ticker, []).append(float(val))

        result: List[TickerMetrics] = []
        for ticker, series in by_ticker.items():
            if len(series) < 252:
                continue
            arr = np.array(series)
            returns = np.diff(arr) / arr[:-1]
            years = len(arr) / 252.0
            cagr = (arr[-1] / arr[0]) ** (1 / years) - 1 if years > 0 else 0.0
            ann_vol = float(np.std(returns) * np.sqrt(252))
            cummax = np.maximum.accumulate(arr)
            max_dd = float(np.min((arr - cummax) / cummax))
            sharpe = (cagr / ann_vol) if ann_vol > 1e-9 else 0.0

            result.append(TickerMetrics(
                ticker=ticker,
                cagr=float(cagr),
                ann_vol=ann_vol,
                max_dd=max_dd,
                sharpe=float(sharpe),
                n_days=len(arr),
            ))
        return result