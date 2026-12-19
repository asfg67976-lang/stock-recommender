from typing import List, Tuple

import numpy as np
from scipy.optimize import minimize

from app.domain.interfaces import IEmbeddingTrainer


class ScipyEmbeddingTrainer(IEmbeddingTrainer):
    def train(
        self,
        user_ids: List[int],
        tickers: List[str],
        actions: List[Tuple[int, str, float]],
        k: int = 3,
    ) -> Tuple[dict[int, List[float]], dict[str, List[float]]]:
        num_users = len(user_ids)
        num_items = len(tickers)

        u_to_idx = {u_id: idx for idx, u_id in enumerate(user_ids)}
        t_to_idx = {ticker: idx for idx, ticker in enumerate(tickers)}

        R = np.zeros((num_users, num_items))
        for u_id, ticker, weight in actions:
            if u_id in u_to_idx and ticker in t_to_idx:
                R[u_to_idx[u_id], t_to_idx[ticker]] = weight

        mask = (R != 0).astype(int)

        np.random.seed(42)
        init_U = np.random.randn(num_users, k) * 0.1
        init_V = np.random.randn(num_items, k) * 0.1
        initial_params = np.concatenate([init_U.ravel(), init_V.ravel()])

        def objective(params):
            U = params[: num_users * k].reshape(num_users, k)
            V = params[num_users * k :].reshape(num_items, k)
            R_pred = np.dot(U, V.T)
            error = np.sum(mask * (R - R_pred) ** 2)
            reg = 0.1 * (np.sum(U ** 2) + np.sum(V ** 2))
            return error + reg

        res = minimize(objective, initial_params, method="SLSQP")
        U_emb = res.x[: num_users * k].reshape(num_users, k)
        V_emb = res.x[num_users * k :].reshape(num_items, k)

        user_vectors = {
            u_id: U_emb[idx].tolist() for u_id, idx in u_to_idx.items()
        }
        item_vectors = {
            ticker: V_emb[idx].tolist() for ticker, idx in t_to_idx.items()
        }
        return user_vectors, item_vectors