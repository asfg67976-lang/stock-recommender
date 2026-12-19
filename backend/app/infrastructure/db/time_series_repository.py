from typing import List

from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from app.domain.entities import TimeSeriesPoint
from app.domain.interfaces import ITimeSeriesRepository
from app.infrastructure.db.models import StockORM, TimeSeriesORM


class PostgresTimeSeriesRepository(ITimeSeriesRepository):
    def __init__(self, session: Session):
        self.session = session

    def exists(self) -> bool:
        return self.session.query(TimeSeriesORM.id).first() is not None

    def save(self, points: List[TimeSeriesPoint]) -> None:
        if not points:
            print("новых данных для сохранения нет")
            return

        unique_stocks = {p.ticker: p.stock_id for p in points}
        ticker_to_db_id = {}

        for ticker in unique_stocks:
            stock_obj = (
                self.session.query(StockORM)
                .filter_by(ticker=ticker)
                .first()
            )
            if not stock_obj:
                stock_obj = StockORM(ticker=ticker, service_id="yfinance")
                self.session.add(stock_obj)
                self.session.flush()
            ticker_to_db_id[ticker] = stock_obj.id

        records = [
            {
                "stock_id": ticker_to_db_id[p.ticker],
                "time_frame": p.time_frame,
                "timestamp": p.timestamp,
                "value": p.value,
            }
            for p in points
        ]

        batch_size = 5000
        for i in range(0, len(records), batch_size):
            batch = records[i:i + batch_size]
            stmt = insert(TimeSeriesORM).values(batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=["stock_id", "time_frame", "timestamp"],
                set_={"value": stmt.excluded.value},
            )
            self.session.execute(stmt)

        self.session.commit()
        print(f"успешно записано/обновлено записей: {len(records)}")

    def get_all(self) -> List[TimeSeriesPoint]:
        rows = (
            self.session.query(TimeSeriesORM, StockORM.ticker)
            .join(StockORM, TimeSeriesORM.stock_id == StockORM.id)
            .order_by(
                TimeSeriesORM.timestamp.desc(), StockORM.ticker.asc()
            )
            .all()
        )

        return [
            TimeSeriesPoint(
                stock_id=ts.stock_id,
                ticker=ticker_name,
                time_frame=ts.time_frame,
                timestamp=ts.timestamp,
                value=ts.value,
            )
            for ts, ticker_name in rows
        ]

    def clear(self) -> None:
        self.session.query(TimeSeriesORM).delete()
        self.session.query(StockORM).delete()
        self.session.commit()