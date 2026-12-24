"""Candidate generation + features + labels for ranker training, evaluation and re-rank sweeps (chunked)."""

from pathlib import Path

import numpy as np

from onlyfinds.config import Config
from onlyfinds.data.load import Dataset
from onlyfinds.evaluation.protocol import Queries
from onlyfinds.features.build import build_matrix, context
from onlyfinds.ranking.ranker import Ranker
from onlyfinds.retrieval.merge import merge
from onlyfinds.retrieval.semantic import load_or_embed
from onlyfinds.retrieval.sources import ORDER, load_sources

CHUNK = 2_000
TOP = 100  # ranked candidates kept per query for re-ranking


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
        qc = q.take(sel)
        c = candidates(sources, qc, cfg)
        x, rq, ri = build_matrix(qc, c, ctx)
        xs.append(x), ys.append(labels(qc, rq, ri, m)), rqs.append(rq + lo), ris.append(ri), cands.append(c.idx)
    return np.vstack(xs), np.concatenate(ys), np.concatenate(rqs), np.concatenate(ris), np.vstack(cands)


def keep_positive_groups(x, y, rq, ri):
    has = np.bincount(rq, weights=y)[rq] > 0
    return x[has], y[has], rq[has], ri[has]


def ranked_candidates(cfg: Config, ds: Dataset, q: Queries, art: Path) -> list[tuple[np.ndarray, np.ndarray]]:
    """Per query: (top-TOP items, ranker scores) from the trained ranker."""
    sources, ranker = load_sources(cfg, ds, art), Ranker.load(art.parent / "ranker" / "ranker.pkl")
    ctx = context(ds, load_or_embed(ds, art), sources["knn"].sim, cfg.hist_len, q.t_ms)
    out = []
    for lo in range(0, len(q.users), CHUNK):  # one chunk of features in memory at a time
        qc = q.take(slice(lo, lo + CHUNK))
        x, _, rq, ri, _ = featurize(qc, sources, cfg, ctx, len(ds.item_ids) + 1)
        out += top_by_score(rq, ri, ranker.predict(x), len(qc.users), TOP)
    return out


def top_by_score(rq, ri, scores, n_queries: int, top: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """Per query: its top candidates by score (stable) with their scores. Rows are contiguous per query."""
    bounds = np.searchsorted(rq, np.arange(n_queries + 1))
    out = []
    for i in range(n_queries):
        items, sc = ri[bounds[i]:bounds[i + 1]], scores[bounds[i]:bounds[i + 1]]
        o = np.argsort(-sc, kind="stable")[:top]
        out.append((items[o], sc[o]))
    return out
