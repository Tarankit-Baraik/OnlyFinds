"""build_matrix: the single feature path for ranker training and serving."""

from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp

from onlyfinds.data.load import Dataset
from onlyfinds.evaluation.protocol import Queries
from onlyfinds.features.asof import item_stats, snapshot, user_stats
from onlyfinds.features.registry import NAMES
from onlyfinds.retrieval.merge import Candidates
from onlyfinds.retrieval.sources import ORDER


@dataclass(frozen=True)
class Context:
    """Everything build_matrix needs at prediction time t."""

    ds: Dataset
    emb: np.ndarray  # L2-normalized item text embeddings
    knn_sim: sp.csr_matrix  # W0 item-item similarity over vocab
    hist_len: int
    t: int
    items: dict[str, np.ndarray]  # item_stats at t


def context(ds: Dataset, emb: np.ndarray, knn_sim: sp.csr_matrix, hist_len: int, t: int) -> Context:
    return Context(ds, emb, knn_sim, hist_len, t, item_stats(snapshot(ds, t), ds))


def build_matrix(q: Queries, cand: Candidates, ctx: Context) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Features for every valid candidate. Returns (X [rows, len(NAMES)] float32, row_query, row_item)."""
    if q.t_ms != ctx.t:
        raise ValueError(f"queries at t={q.t_ms} but feature context at t={ctx.t}")
    if cand.sources != ORDER:
        raise ValueError(f"candidate sources {cand.sources} != registry order {ORDER}")
    ds, blocks, rq, ri = ctx.ds, [], [], []
    for i in range(len(q.users)):
        valid = cand.idx[i] >= 0
        c = cand.idx[i][valid]
        h, hts = q.histories[i], q.hist_ts[i]
        u = user_stats(h, hts, q.t_ms, ds)
        f = {k: np.full(len(c), v, dtype=np.float32) for k, v in u.items()}
        f |= {k: v[c] for k, v in ctx.items.items()}
        rank, score = cand.rank[i][valid], cand.score[i][valid]
        f["UI_n_sources"] = (~np.isnan(rank)).sum(1)
        for s, name in enumerate(ORDER):
            f[f"UI_{name}_rank"], f[f"UI_{name}_score"] = rank[:, s], score[:, s]
        e = ctx.emb[c]
        recent = ctx.emb[h[-ctx.hist_len:]]
        mean = recent.mean(0) if len(h) else np.zeros(e.shape[1], dtype=e.dtype)
        f["UI_cos_hist"] = e @ (mean / max(np.linalg.norm(mean), 1e-12))
        f["UI_maxsim_last3"] = (e @ ctx.emb[h[-3:]].T).max(1) if len(h) else np.full(len(c), np.nan)
        hv = h[h < ds.n_vocab]
        f["UI_cooc_last"] = ctx.knn_sim[hv[-1], c].toarray().ravel() if len(hv) else np.full(len(c), np.nan)
        hc, hs = ds.item_cat[h], ds.item_store[h]
        cc, cs = ds.item_cat[c], ds.item_store[c]
        f["UI_cat_match"] = np.where(cc >= 0, (hc[None, :] == cc[:, None]).mean(1), np.nan)
        f["UI_brand_match"] = np.where(cs >= 0, (hs[None, :] == cs[:, None]).mean(1), np.nan)
        f["UI_price_ratio"] = ds.item_price[c] / u["U_avg_price"]
        blocks.append(np.column_stack([f[n] for n in NAMES]).astype(np.float32))
        rq.append(np.full(len(c), i))
        ri.append(c)
    if not blocks:
        return np.empty((0, len(NAMES)), np.float32), np.empty(0, int), np.empty(0, int)
    return np.vstack(blocks), np.concatenate(rq), np.concatenate(ri)
