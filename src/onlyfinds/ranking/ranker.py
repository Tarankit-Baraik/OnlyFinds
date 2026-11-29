"""Learned rankers over merged candidates: logistic regression, LightGBM binary, LightGBM lambdarank."""

import os
import pickle
from pathlib import Path

import lightgbm as lgb
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from onlyfinds.config import SEED

KINDS = ["logistic", "lgbm_binary", "lambdarank"]
MAX_TREES = 500
LGBM = {"num_leaves": 63, "learning_rate": 0.05, "min_data_in_leaf": 50, "feature_fraction": 0.8,
        "metric": "ndcg", "eval_at": [20], "seed": SEED, "deterministic": True, "verbosity": -1,
        "num_threads": max(1, (os.cpu_count() or 2) - 2), "force_col_wise": True}  # leave 2 cores for OS/API


def group_sizes(row_query: np.ndarray) -> np.ndarray:
    """Rows must be contiguous per query (build_matrix order)."""
    _, sizes = np.unique(row_query, return_counts=True)
    return sizes


class Ranker:
    def __init__(self, kind: str, model):
        self.kind, self.model = kind, model

    @classmethod
    def fit(cls, kind: str, x, y, rq, xv, yv, rqv) -> "Ranker":
        if kind == "logistic":  # imputer and scaler are fit on train rows only
            pipe = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(),
                                 LogisticRegression(max_iter=300))
            return cls(kind, pipe.fit(x, y))
        params = LGBM | {"objective": "lambdarank" if kind == "lambdarank" else "binary"}
        train = lgb.Dataset(x, y, group=group_sizes(rq))
        valid = lgb.Dataset(xv, yv, group=group_sizes(rqv), reference=train)
        booster = lgb.train(params, train, MAX_TREES, valid_sets=[valid],
                            callbacks=[lgb.early_stopping(30, verbose=False)])
        return cls(kind, booster)

    def predict(self, x: np.ndarray) -> np.ndarray:
        if self.kind == "logistic":
            # Same math as pipeline.predict_proba in numpy: sklearn's per-call validation retries failed optional
            # imports, which serialize concurrent requests on the import lock (p95 192 ms at 8 threads).
            imputer, scaler, lr = (step for _, step in self.model.steps)
            x = np.where(np.isnan(x), imputer.statistics_, x)
            z = ((x - scaler.mean_) / scaler.scale_) @ lr.coef_[0] + lr.intercept_[0]
            return 1 / (1 + np.exp(-z))
        return self.model.predict(x, num_iteration=self.model.best_iteration)

    def save(self, path: Path) -> None:
        path.write_bytes(pickle.dumps(self))

    @staticmethod
    def load(path: Path) -> "Ranker":
        return pickle.loads(path.read_bytes())  # trusted: written by our own pipeline


def order_candidates(cand_idx: np.ndarray, rq: np.ndarray, ri: np.ndarray, scores: np.ndarray, k: int) -> np.ndarray:
    """Top-k items per query by score (ties keep union order). Returns [n_queries, k], -1 padded."""
    out = np.full((len(cand_idx), k), -1, dtype=np.int64)
    pos = np.arange(len(rq)) - np.searchsorted(rq, rq)  # position within its query block = union order
    order = np.lexsort((pos, -scores, rq))
    rq_s, ri_s = rq[order], ri[order]
    first = np.searchsorted(rq_s, np.arange(len(cand_idx)))
    rank = np.arange(len(rq_s)) - first[rq_s]
    keep = rank < k
    out[rq_s[keep], rank[keep]] = ri_s[keep]
    return out
