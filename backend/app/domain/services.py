from typing import List

from app.domain.entities import UserEntity, StockEntity
from app.domain.interfaces import (
    IUserRepository, IUserService, IStockRepository,
    IActionRepository, IEmbeddingTrainer, IRecommenderService,
    UserInputDTO, UserOutputDTO, RankedStockDTO,
    PortfolioPositionDTO, PortfolioDTO, UserRecommendationOutputDTO,
)


def _generate_cold_start_embedding(age: int, strategy: str) -> List[float]:
    """Формирует начальный 3D-вектор предпочтений по анкете (холодный старт)."""
    if strategy == "Консервативная":
        return [-0.60, 0.75, 0.30]
    elif strategy == "Сбалансированная":
        return [0.20, 0.60, 0.15]
    tech_bias = 0.85 if age < 30 else 0.65
    return [tech_bias, 0.40, -0.15]


class UserService(IUserService):
    def __init__(self, user_repo: IUserRepository):
        self.user_repo = user_repo

    def _to_output_dto(self, entity: UserEntity) -> UserOutputDTO:
        return UserOutputDTO(
            id=entity.id,
            name=entity.name,
            age=entity.age,
            gender=entity.gender,
            region=entity.region,
            budget=entity.budget,
            strategy=entity.strategy,
        )

    async def get_user(self, user_id: int) -> UserOutputDTO:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")
        return self._to_output_dto(user)

    async def get_all_users(self) -> List[UserOutputDTO]:
        users = await self.user_repo.get_all()
        return [self._to_output_dto(u) for u in users]

    async def register_user(self, user_data: UserInputDTO) -> UserOutputDTO:
        if not (user_data.budget >= 1000):
            raise ValueError("Минимальный бюджет для инвестирования — $1,000")

        initial_vec = _generate_cold_start_embedding(
            user_data.age, user_data.strategy
        )

        entity = UserEntity(
            id=None,
            name=user_data.name,
            age=user_data.age,
            gender=user_data.gender,
            region=user_data.region,
            budget=user_data.budget,
            strategy=user_data.strategy,
            embedding=initial_vec,
        )
        created_entity = await self.user_repo.create(entity)
        return self._to_output_dto(created_entity)

    async def update_user(
        self, user_id: int, updated_data: UserInputDTO
    ) -> UserOutputDTO:
        existing_user = await self.user_repo.get_by_id(user_id)
        if not existing_user:
            raise ValueError("Пользователь не найден")

        entity = UserEntity(
            id=existing_user.id,
            name=updated_data.name,
            age=updated_data.age,
            gender=updated_data.gender,
            region=updated_data.region,
            budget=updated_data.budget,
            strategy=updated_data.strategy,
            embedding=existing_user.embedding,
        )
        updated_entity = await self.user_repo.update(entity)
        return self._to_output_dto(updated_entity)

    async def delete_user(self, user_id: int) -> None:
        deleted = await self.user_repo.delete(user_id)
        if not deleted:
            raise ValueError("Не удалось удалить: пользователь не найден")


class RecommenderService(IRecommenderService):
    def __init__(
        self,
        user_repo: IUserRepository,
        stock_repo: IStockRepository,
        action_repo: IActionRepository,
        trainer: IEmbeddingTrainer,
    ):
        self.user_repo = user_repo
        self.stock_repo = stock_repo
        self.action_repo = action_repo
        self.trainer = trainer

    def _calculate_business_score(
        self, user: UserEntity, stock: StockEntity
    ) -> float:
        score = stock.cosine_similarity
        score += (stock.expected_return * stock.forecast_confidence) * 1.5
        score -= stock.downside_risk * 1.0

        if user.strategy == "Консервативная" and stock.risk_level == "Высокий":
            score -= 1.5
        elif user.strategy == "Агрессивная" and stock.risk_level == "Высокий":
            score += 0.2

        if user.age < 30 and stock.sector == "Tech":
            score += 0.15

        return round(score, 4)

    def _allocate_portfolio(
        self, title: str, budget: float, selected: List[RankedStockDTO]
    ) -> PortfolioDTO:
        if len(selected) < 2:
            return PortfolioDTO(
                title="Защитный портфель (Кэш)",
                positions=[
                    PortfolioPositionDTO(
                        ticker="CASH", sector="Money Market",
                        risk_level="Низкий", share_pct=100.0,
                        allocated_money=budget, price_per_share=1.0,
                        shares_to_buy=0,
                    )
                ],
                remaining_cash=budget,
            )

        min_score = min(item.final_vector_score for item in selected)
        shift = abs(min_score) + 0.1 if min_score <= 0 else 0.0
        shifted_scores = [item.final_vector_score + shift for item in selected]
        total_score = sum(shifted_scores)

        positions = []
        total_spent = 0.0

        for item, s_score in zip(selected, shifted_scores):
            weight = (
                (s_score / total_score) if total_score > 0
                else (1.0 / len(selected))
            )
            allocated_money = budget * weight
            shares_count = int(allocated_money // item.current_price)
            actual_spent = round(shares_count * item.current_price, 2)
            total_spent += actual_spent

            positions.append(
                PortfolioPositionDTO(
                    ticker=item.ticker, sector=item.sector,
                    risk_level=item.risk_level,
                    share_pct=round(weight * 100, 1),
                    allocated_money=actual_spent,
                    price_per_share=item.current_price,
                    shares_to_buy=shares_count,
                )
            )

        return PortfolioDTO(
            title=title,
            positions=positions,
            remaining_cash=round(budget - total_spent, 2),
        )

    async def get_user_recommendations(
        self, user_id: int
    ) -> UserRecommendationOutputDTO:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")

        user_vec = user.embedding or _generate_cold_start_embedding(
            user.age, user.strategy
        )

        candidates = await self.stock_repo.get_tradable_candidates_by_vector(
            user_vec, limit=20
        )

        ranked: List[RankedStockDTO] = []
        for stock in candidates:
            final_score = self._calculate_business_score(user, stock)
            ranked.append(
                RankedStockDTO(
                    ticker=stock.ticker, sector=stock.sector,
                    risk_level=stock.risk_level,
                    current_price=stock.current_price,
                    cosine_similarity=round(stock.cosine_similarity, 4),
                    final_vector_score=final_score,
                )
            )

        ranked.sort(key=lambda x: x.final_vector_score, reverse=True)
        valid_stocks = [s for s in ranked if s.final_vector_score > -0.5]

        portfolios: List[PortfolioDTO] = []
        p1 = self._allocate_portfolio(
            title="Портфель №1: Векторный Топ-Выбор",
            budget=user.budget, selected=valid_stocks[:3],
        )
        portfolios.append(p1)

        if len(valid_stocks) >= 2:
            if user.strategy == "Консервативная":
                div_candidates = [
                    s for s in valid_stocks if s.risk_level == "Низкий"
                ][:3]
                p2_title = "Портфель №2: Векторный Консервативный"
            else:
                seen_sectors = set()
                div_candidates = []
                for s in valid_stocks:
                    if s.sector not in seen_sectors:
                        seen_sectors.add(s.sector)
                        div_candidates.append(s)
                    if len(div_candidates) == 3:
                        break
                p2_title = "Портфель №2: Межсекторальный Геометрический"

            if len(div_candidates) >= 2:
                portfolios.append(
                    self._allocate_portfolio(p2_title, user.budget, div_candidates)
                )

        return UserRecommendationOutputDTO(
            user_id=user.id,
            user_name=user.name,
            strategy=user.strategy,
            budget=user.budget,
            ranked_stocks=ranked,
            portfolios=portfolios,
        )

    async def record_user_action(
        self, user_id: int, ticker: str, action_type: str, weight: float
    ) -> None:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")
        await self.action_repo.upsert_action(
            user_id, ticker.upper(), action_type, weight
        )

    async def retrain_vectors(self) -> str:
        users = await self.user_repo.get_all()
        stocks = await self.stock_repo.get_all_stocks()
        actions = await self.action_repo.get_all_actions()

        if not users or not stocks or not actions:
            raise ValueError("Недостаточно данных в БД для переобучения эмбеддингов")

        user_ids = [u.id for u in users if u.id is not None]
        tickers = [s.ticker for s in stocks]

        u_vecs, i_vecs = self.trainer.train(user_ids, tickers, actions, k=3)

        for u_id, vec in u_vecs.items():
            await self.user_repo.update_embedding(u_id, vec)

        for ticker, vec in i_vecs.items():
            await self.stock_repo.update_embedding(ticker, vec)

        return (
            f"Векторы успешно пересчитаны и обновлены в PostgreSQL "
            f"(пользователей: {len(u_vecs)}, акций: {len(i_vecs)})"
        )