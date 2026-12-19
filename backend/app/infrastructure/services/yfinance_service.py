from typing import List

import yfinance as yf
import pandas as pd

from app.domain.entities import FetchParams, TimeSeriesPoint
from app.domain.interfaces import IMarketService


class YFinanceService(IMarketService):
    def fetch(self, params: FetchParams) -> List[TimeSeriesPoint]:
        if not params.stocks:
            return []

        tickers_str = " ".join(stock.ticker for stock in params.stocks)
        stock_map = {stock.ticker: stock.id for stock in params.stocks}

        df = yf.download(
            tickers=tickers_str,
            start=params.start.strftime("%Y-%m-%d"),
            end=params.end.strftime("%Y-%m-%d"),
            progress=False,
            threads=True,
        )

        if df.empty:
            return []

        result = []

        # несколько тикеров
        if len(params.stocks) > 1 and isinstance(df.columns, pd.MultiIndex):
            close_df = df["Close"]
            for ticker, stock_id in stock_map.items():
                if ticker not in close_df.columns:
                    continue
                series = close_df[ticker].dropna()
                for dt, val in series.items():
                    result.append(
                        TimeSeriesPoint(
                            stock_id=stock_id,
                            ticker=ticker,
                            time_frame="1d",
                            timestamp=dt.to_pydatetime(),
                            value=float(val),
                        )
                    )
        # один тикер
        else:
            single_stock = params.stocks[0]
            if isinstance(df.columns, pd.MultiIndex):
                close_series = df["Close"][single_stock.ticker]
            else:
                close_series = df["Close"]

            for dt, val in close_series.dropna().items():
                result.append(
                    TimeSeriesPoint(
                        stock_id=single_stock.id,
                        ticker=single_stock.ticker,
                        time_frame="1d",
                        timestamp=dt.to_pydatetime(),
                        value=float(val),
                    )
                )

        return result