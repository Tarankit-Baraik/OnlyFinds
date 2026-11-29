"""Non-personalized and lightly personalized baselines, all ranking the full vocab minus history."""

import numpy as np

from onlyfinds.config import SEED
from onlyfinds.data.load import Dataset
from onlyfinds.evaluation.protocol import Queries, rank_dense, retrieve_dense

DAY_MS = 86_400_000


def random_rec(ds: Dataset, seed: int = SEED):
    def recommend(q: Queries, k: int) -> np.ndarray:
        rng = np.random.default_rng(seed)
        return rank_dense(q, k, ds.n_vocab, lambda idx: rng.random((len(idx), ds.n_vocab)))
    return recommend


def popularity(ds: Dataset):
    """Global popularity: W0 interaction counts."""
    pop = np.bincount(ds.inter_item[ds.inter_win == 0], minlength=len(ds.item_ids))[: ds.n_vocab].astype(float)

    def recommend(q: Queries, k: int) -> np.ndarray:
        return rank_dense(q, k, ds.n_vocab, lambda idx: np.broadcast_to(pop, (len(idx), ds.n_vocab)))
    return recommend


def decayed_popularity(ds: Dataset, t_ms: int, half_life_days: float = 90) -> np.ndarray:
    """Per vocab item: sum of 0.5 ** (age_days / half_life) over interactions with ts < t."""
    m = (ds.inter_ts < t_ms) & (ds.inter_item < ds.n_vocab)
    w = 0.5 ** ((t_ms - ds.inter_ts[m]) / DAY_MS / half_life_days)
    return np.bincount(ds.inter_item[m], weights=w, minlength=ds.n_vocab)


def category_popularity(ds: Dataset, half_life_days: float = 90):
    """Time-decayed popularity weighted by the user's history share of the item's category."""
    source = PopSource(ds, half_life_days)
    return lambda q, k: source.retrieve(q, k)[0]


class PopSource:
    """Retrieval source 'pop': category-conditioned, time-decayed popularity as of the query time."""

    name = "pop"

    def __init__(self, ds: Dataset, half_life_days: float = 90):
        self.ds, self.half_life, self._pop = ds, half_life_days, {}

    def retrieve(self, q: Queries, n: int) -> tuple[np.ndarray, np.ndarray]:
        ds = self.ds
        if q.t_ms not in self._pop:  # serving reuses one t; recomputing per request costs a full pass
            self._pop[q.t_ms] = decayed_popularity(ds, q.t_ms, self.half_life)
        pop = self._pop[q.t_ms]
        cat = ds.item_cat[: ds.n_vocab]
        n_cat = max(len(ds.cat_names), 1)

        def scores(rows):
            out = np.empty((len(rows), ds.n_vocab))
            for r, i in enumerate(rows):
                hc = ds.item_cat[q.histories[i]]
                hc = hc[hc >= 0]
                share = np.bincount(hc, minlength=n_cat) / max(len(hc), 1)
                out[r] = (np.where(cat >= 0, share[cat], 0.0) + 1e-3) * pop  # 1e-3: out-of-history cats rank last
            return out
        return retrieve_dense(q, n, ds.n_vocab, scores)


def baselines(ds: Dataset) -> dict:
    return {"random": random_rec(ds), "pop": popularity(ds), "pop_cat": category_popularity(ds)}
