from typing import List, Optional, Tuple

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import UserEntity, StockEntity
from app.domain.interfaces import (
    IUserRepository, IStockRepository, IActionRepository,
)
from app.infrastructure.db.models import (
    UserModel, StockModel, StockForecastModel, UserActionModel,
)


def _vec_to_str(vec: List[float]) -> str:
    return "[" + ",".join(str(float(x)) for x in vec) + "]"


def _parse_vector(val) -> Optional[List[float]]:
    if val is None:
        return None
    if hasattr(val, "to_list"):
        return [float(x) for x in val.to_list()]
    if isinstance(val, str):
        return [float(x) for x in val.strip("[]").split(",") if x.strip()]
    return [float(x) for x in val]


class PostgresUserRepository(IUserRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    def _to_entity(self, model: UserModel) -> UserEntity:
        return UserEntity(
            id=model.id,
            name=model.name,
            age=model.age,
            gender=model.gender,
            region=model.region,
            budget=float(model.budget),
            strategy=model.strategy,
            embedding=_parse_vector(model.embedding),
        )

    async def get_by_id(self, user_id: int) -> Optional[UserEntity]:
        result = await self.session.execute(
            select(UserModel).where(UserModel.id == user_id)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_all(self) -> List[UserEntity]:
        result = await self.session.execute(select(UserModel))
        return [self._to_entity(m) for m in result.scalars().all()]

    async def create(self, user: UserEntity) -> UserEntity:
        emb_str = (
            _vec_to_str(user.embedding) if user.embedding is not None else None
        )
        sql = text(
            """
            INSERT INTO users1 (name, age, gender, region, budget, strategy, embedding)
            VALUES (:name, :age, :gender, :region, :budget, :strategy, CAST(:emb AS vector))
            RETURNING user_id, name, age, gender, region, budget, strategy, embedding
            """
        )
        result = await self.session.execute(
            sql,
            {
                "name": user.name,
                "age": user.age,
                "gender": user.gender,
                "region": user.region,
                "budget": user.budget,
                "strategy": user.strategy,
                "emb": emb_str,
            },
        )
        await self.session.commit()
        row = result.mappings().one()
        return UserEntity(
            id=row["user_id"],
            name=row["name"],
            age=row["age"],
            gender=row["gender"],
            region=row["region"],
            budget=float(row["budget"]),
            strategy=row["strategy"],
            embedding=_parse_vector(row["embedding"]),
        )

    async def update(self, user: UserEntity) -> Optional[UserEntity]:
        emb_str = (
            _vec_to_str(user.embedding) if user.embedding is not None else None
        )
        sql = text(
            """
            UPDATE users1
            SET name = :name, age = :age, gender = :gender, region = :region,
                budget = :budget, strategy = :strategy,
                embedding = CAST(:emb AS vector)
            WHERE user_id = :uid
            RETURNING user_id, name, age, gender, region, budget, strategy, embedding
            """
        )
        result = await self.session.execute(
            sql,
            {
                "uid": user.id,
                "name": user.name,
                "age": user.age,
                "gender": user.gender,
                "region": user.region,
                "budget": user.budget,
                "strategy": user.strategy,
                "emb": emb_str,
            },
        )
        await self.session.commit()
        row = result.mappings().one_or_none()
        if not row:
            return None
        return UserEntity(
            id=row["user_id"],
            name=row["name"],
            age=row["age"],
            gender=row["gender"],
            region=row["region"],
            budget=float(row["budget"]),
            strategy=row["strategy"],
            embedding=_parse_vector(row["embedding"]),
        )

    async def delete(self, user_id: int) -> bool:
        result = await self.session.execute(
            select(UserModel).where(UserModel.id == user_id)
        )
        model = result.scalar_one_or_none()
        if not model:
            return False
        await self.session.delete(model)
        await self.session.commit()
        return True

    async def update_embedding(
        self, user_id: int, embedding: List[float]
    ) -> None:
        stmt = text(
            "UPDATE users1 SET embedding = CAST(:vec AS vector) "
            "WHERE user_id = :uid"
        )
        await self.session.execute(
            stmt, {"vec": _vec_to_str(embedding), "uid": user_id}
        )
        await self.session.commit()


class PgVectorStockRepository(IStockRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all_stocks(self) -> List[StockEntity]:
        result = await self.session.execute(select(StockModel))
        stocks = []
        for s in result.scalars().all():
            stocks.append(
                StockEntity(
                    ticker=s.ticker,
                    sector=s.sector,
                    risk_level=s.risk_level,
                    current_price=float(s.current_price),
                    embedding=(
                        [float(x) for x in s.embedding]
                        if s.embedding is not None else None
                    ),
                )
            )
        return stocks

    async def get_tradable_candidates_by_vector(
        self, user_embedding: List[float], limit: int = 20
    ) -> List[StockEntity]:
        sql = text(
            """
            SELECT
                s.ticker,
                s.sector,
                s.risk_level,
                s.current_price,
                s.embedding,
                f.expected_return,
                f.forecast_confidence,
                f.downside_risk,
                f.is_tradable,
                1.0 - (s.embedding <=> CAST(:u_vec AS vector)) AS cosine_sim
            FROM stocks s
            LEFT JOIN stock_forecasts f ON s.ticker = f.ticker
            WHERE s.embedding IS NOT NULL
              AND (f.is_tradable = TRUE OR f.is_tradable IS NULL)
            ORDER BY cosine_sim DESC
            LIMIT :lim
            """
        )
        result = await self.session.execute(
            sql, {"u_vec": _vec_to_str(user_embedding), "lim": limit}
        )
        entities: List[StockEntity] = []
        for row in result.mappings().all():
            entities.append(
                StockEntity(
                    ticker=row["ticker"],
                    sector=row["sector"],
                    risk_level=row["risk_level"],
                    current_price=float(row["current_price"]),
                    embedding=_parse_vector(row["embedding"]),
                    expected_return=(
                        float(row["expected_return"])
                        if row["expected_return"] is not None else 0.0
                    ),
                    forecast_confidence=(
                        float(row["forecast_confidence"])
                        if row["forecast_confidence"] is not None else 0.5
                    ),
                    downside_risk=(
                        float(row["downside_risk"])
                        if row["downside_risk"] is not None else 0.0
                    ),
                    is_tradable=(
                        row["is_tradable"]
                        if row["is_tradable"] is not None else True
                    ),
                    cosine_similarity=(
                        float(row["cosine_sim"])
                        if row["cosine_sim"] is not None else 0.0
                    ),
                )
            )
        return entities

    async def update_embedding(
        self, ticker: str, embedding: List[float]
    ) -> None:
        stmt = text(
            "UPDATE stocks SET embedding = CAST(:vec AS vector) "
            "WHERE ticker = :t"
        )
        await self.session.execute(
            stmt, {"vec": _vec_to_str(embedding), "t": ticker}
        )
        await self.session.commit()


class PostgresActionRepository(IActionRepository):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert_action(
        self, user_id: int, ticker: str, action_type: str, weight: float
    ) -> None:
        stmt = (
            pg_insert(UserActionModel)
            .values(
                user_id=user_id,
                ticker=ticker,
                action_type=action_type,
                weight=weight,
            )
            .on_conflict_do_update(
                constraint="uq_user_ticker_action",
                set_={"action_type": action_type, "weight": weight},
            )
        )
        await self.session.execute(stmt)
        await self.session.commit()

    async def get_all_actions(self) -> List[Tuple[int, str, float]]:
        result = await self.session.execute(
            select(
                UserActionModel.user_id,
                UserActionModel.ticker,
                UserActionModel.weight,
            )
        )
        return [
            (row.user_id, row.ticker, row.weight) for row in result.all()
        ]