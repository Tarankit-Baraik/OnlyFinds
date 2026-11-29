"""Vectorized per-user ranking metrics (binary relevance) and beyond-accuracy metrics.

rel: bool [n_users, K] where rel[u, j] = rec j of user u is a positive. Padding (-1 recs) is never relevant.
n_pos: int [n_users]. Users with n_pos == 0 get NaN for recall/ndcg/map.
"""

import numpy as np


def topk(scores: np.ndarray, k: int) -> np.ndarray:
    """Top-k indices per row by score desc; ties go to the lower index. -inf entries become -1 padding."""
    if k < scores.shape[1]:
        # partition finds each row's k-th largest score; only items at or above it get the exact (score, index) sort
        thr = -np.partition(-scores, k - 1, axis=1)[:, k - 1]
        order = np.empty((len(scores), k), dtype=np.int64)
        for r, row in enumerate(scores):
            cand = np.flatnonzero(row >= thr[r])
            order[r] = cand[np.lexsort((cand, -row[cand]))][:k]
    else:
        order = np.argsort(-scores, axis=1, kind="stable")
    order = np.where(np.isneginf(np.take_along_axis(scores, order, 1)), -1, order)
    return np.pad(order, ((0, 0), (0, k - order.shape[1])), constant_values=-1)  # fewer items than k


def ranking_metrics(rel: np.ndarray, n_pos: np.ndarray, ks: list[int]) -> dict[str, np.ndarray]:
    n_pos = np.asarray(n_pos)
    has_pos = n_pos > 0
    safe_pos = np.where(has_pos, n_pos, 1)
    disc = 1 / np.log2(np.arange(2, rel.shape[1] + 2))
    out = {}
    for k in ks:
        r = rel[:, :k]
        hits = r.sum(1)
        ideal = np.minimum(n_pos, k)
        idcg = np.concatenate([[np.nan], np.cumsum(disc[:k])])[ideal]
        prec_at = np.cumsum(r, 1) / np.arange(1, r.shape[1] + 1)
        out[f"recall@{k}"] = np.where(has_pos, hits / safe_pos, np.nan)
        out[f"precision@{k}"] = hits / k
        out[f"ndcg@{k}"] = np.where(has_pos, (r * disc[:k]).sum(1) / np.where(has_pos, idcg, 1), np.nan)
        out[f"map@{k}"] = np.where(has_pos, (prec_at * r).sum(1) / np.maximum(ideal, 1), np.nan)
        out[f"hitrate@{k}"] = (hits > 0).astype(float)
    out["mrr"] = np.where(rel.any(1), 1 / (rel.argmax(1) + 1), 0.0)
    return out


def gini(counts: np.ndarray) -> float:
    x = np.sort(np.asarray(counts, dtype=float))
    n, total = len(x), x.sum()
    if total == 0:
        return 0.0
    return float(2 * np.sum(np.arange(1, n + 1) * x) / (n * total) - (n + 1) / n)


def entropy_bits(codes: np.ndarray) -> float:
    """Shannon entropy (bits) of non-negative integer codes; negative codes (unknown) ignored."""
    codes = codes[codes >= 0]
    if len(codes) == 0:
        return 0.0
    p = np.bincount(codes) / len(codes)
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


def ild(recs: np.ndarray, emb: np.ndarray) -> float:
    """Mean over users of mean pairwise (1 - cosine) among valid recs; emb rows are L2-normalized."""
    vals = []
    for row in recs:
        e = emb[row[row >= 0]]
        k = len(e)
        if k > 1:
            vals.append((k * (k - 1) - ((e @ e.T).sum() - np.trace(e @ e.T))) / (k * (k - 1)))
    return float(np.mean(vals)) if vals else float("nan")


def beyond_accuracy(recs: np.ndarray, ks: list[int], n_vocab: int, pop_share: np.ndarray, item_cat: np.ndarray,
                    emb: np.ndarray | None = None) -> dict[str, float]:
    """Coverage, exposure Gini, novelty, category entropy (and ILD when embeddings given) at each K."""
    out = {}
    for k in ks:
        r = recs[:, :k]
        valid = r[r >= 0]
        out[f"coverage@{k}"] = len(np.unique(valid)) / n_vocab
        out[f"gini@{k}"] = gini(np.bincount(valid, minlength=n_vocab))
        out[f"novelty@{k}"] = float(np.mean(-np.log2(pop_share[valid]))) if len(valid) else float("nan")
        out[f"cat_entropy@{k}"] = float(np.mean([entropy_bits(item_cat[row[row >= 0]]) for row in r]))
        if emb is not None:
            out[f"ild@{k}"] = ild(r, emb)
    return out
