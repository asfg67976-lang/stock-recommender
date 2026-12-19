from sqlalchemy import (
    Boolean, Column, Computed, DateTime, Float, ForeignKey,
    Integer, String, UniqueConstraint,
)
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

from app.infrastructure.database import Base


# Единая таблица stocks 
# Объединяет поля  (id, ticker, service_id) и  (sector, risk_level, current_price, embedding).

class StockModel(Base):
    __tablename__ = "stocks"

    id = Column(Integer, primary_key=True, index=True)
    ticker = Column(String(20), unique=True, nullable=False, index=True)
    service_id = Column(String(50), nullable=False, default="yfinance")
    sector = Column(String(50), nullable=False, default="Unknown")
    risk_level = Column(String(20), nullable=False, default="Средний")
    current_price = Column(Float, nullable=False, default=0.0)
    embedding = Column(Vector(3), nullable=True)

    series = relationship(
        "TimeSeriesModel", back_populates="stock",
        cascade="all, delete-orphan",
    )
    forecast = relationship(
        "StockForecastModel", back_populates="stock",
        uselist=False, cascade="all, delete-orphan",
    )
    actions = relationship(
        "UserActionModel", back_populates="stock",
        cascade="all, delete-orphan",
    )


# Алиасы для обратной совместимости 
StockORM = StockModel


class TimeSeriesModel(Base):
    __tablename__ = "time_series"

    id = Column(Integer, primary_key=True, index=True)
    stock_id = Column(Integer, ForeignKey("stocks.id"), nullable=False)
    time_frame = Column(String(10), nullable=False, default="1d")
    timestamp = Column(DateTime, nullable=False)
    value = Column(Float, nullable=False)

    stock = relationship("StockModel", back_populates="series")

    __table_args__ = (
        UniqueConstraint(
            "stock_id", "time_frame", "timestamp", name="uix_stock_tf_ts"
        ),
    )


TimeSeriesORM = TimeSeriesModel


class StockForecastModel(Base):
    __tablename__ = "stock_forecasts"

    ticker = Column(
        String(20),
        ForeignKey("stocks.ticker", ondelete="CASCADE"),
        primary_key=True,
    )
    expected_return = Column(Float, nullable=False, default=0.0)
    forecast_confidence = Column(Float, nullable=False, default=0.5)
    downside_risk = Column(Float, nullable=False, default=0.0)
    volatility_forecast = Column(Float, nullable=False, default=0.0)
    is_tradable = Column(
        Boolean, Computed("downside_risk < 0.6"), nullable=False
    )

    stock = relationship("StockModel", back_populates="forecast")


class UserModel(Base):
    __tablename__ = "users1"

    id = Column("user_id", Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    age = Column(Integer, nullable=False)
    gender = Column(String(20), nullable=False, default="Не указан")
    region = Column(String(100), nullable=False, default="Не указан")
    budget = Column(Float, nullable=False)
    strategy = Column(String(50), nullable=False)
    embedding = Column(Vector(3), nullable=True)


class UserActionModel(Base):
    __tablename__ = "user_actions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users1.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    ticker = Column(
        String(20),
        ForeignKey("stocks.ticker", ondelete="CASCADE"),
        nullable=False,
    )
    action_type = Column(String(50), nullable=True)
    weight = Column(Float, nullable=False)

    stock = relationship("StockModel", back_populates="actions")

    __table_args__ = (
        UniqueConstraint(
            "user_id", "ticker", name="uq_user_ticker_action"
        ),
    )