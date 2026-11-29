"""Candidate generation + features + labels for ranker training, evaluation and re-rank sweeps (chunked)."""

import numpy as np

from onlyfinds.config import Config
from onlyfinds.evaluation.protocol import Queries
from onlyfinds.features.build import build_matrix
from onlyfinds.retrieval.merge import merge
from onlyfinds.retrieval.sources import ORDER

CHUNK = 2_000


def candidates(sources: dict, q: Queries, cfg: Config):
    results = {s: sources[s].retrieve(q, cfg.N_candidates) for s in ORDER}
    return merge(results, cfg.quotas.model_dump(), cfg.N_candidates)


def labels(q: Queries, rq: np.ndarray, ri: np.ndarray, m: int) -> np.ndarray:
    pos = np.concatenate([np.full(len(p), i) * m + p for i, p in enumerate(q.positives)])
    return np.isin(rq * m + ri, pos).astype(np.float32)


def featurize(q: Queries, sources: dict, cfg: Config, ctx, m: int):
    """Chunked retrieve -> merge -> build_matrix -> labels. Returns (X, y, row_query, row_item, cand_idx)."""
    xs, ys, rqs, ris, cands = [], [], [], [], []
    for lo in range(0, len(q.users), CHUNK):
        sel = slice(lo, lo + CHUNK)
        qc = Queries(q.window, q.t_ms, q.users[sel], q.histories[sel], q.hist_ts[sel], q.positives[sel])
        c = candidates(sources, qc, cfg)
        x, rq, ri = build_matrix(qc, c, ctx)
        xs.append(x), ys.append(labels(qc, rq, ri, m)), rqs.append(rq + lo), ris.append(ri), cands.append(c.idx)
    return np.vstack(xs), np.concatenate(ys), np.concatenate(rqs), np.concatenate(ris), np.vstack(cands)


def keep_positive_groups(x, y, rq, ri):
    has = np.bincount(rq, weights=y)[rq] > 0
    return x[has], y[has], rq[has], ri[has]
