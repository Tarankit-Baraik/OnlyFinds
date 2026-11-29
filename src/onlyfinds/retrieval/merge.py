"""Merge per-source retrieval lists: quotas, round-robin union, dedupe, cap; keep per-source rank and score."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Candidates:
    idx: np.ndarray  # [n, N] item indices in round-robin union order, -1 padded
    rank: np.ndarray  # [n, N, S] 0-based rank in each source's list, NaN if absent
    score: np.ndarray  # [n, N, S] source score, NaN if absent
    sources: list[str]


def merge(results: dict[str, tuple[np.ndarray, np.ndarray]], quotas: dict[str, int], n_cand: int) -> Candidates:
    """results: source -> (idx [n, k_s], score [n, k_s]); each source contributes its top quotas[s] items."""
    names = [s for s in results if quotas.get(s, 0) > 0]
    if not names:
        raise ValueError(f"no source in {list(results)} has a positive quota in {quotas}")
    n = len(next(iter(results.values()))[0])
    for s in names:
        if results[s][0].shape[1] < quotas[s]:
            raise ValueError(f"source {s} returned {results[s][0].shape[1]} < quota {quotas[s]} items")
    order = [(s, r) for r in range(max(quotas[s] for s in names)) for s in names if r < quotas[s]]
    stacked = np.stack([results[s][0][:, r] for s, r in order], axis=1)
    idx = np.full((n, n_cand), -1, dtype=np.int64)
    for i, row in enumerate(stacked):
        row = row[row >= 0]
        _, first = np.unique(row, return_index=True)
        keep = row[np.sort(first)][:n_cand]
        idx[i, : len(keep)] = keep

    m = int(max(idx.max(), max(r[0].max() for r in results.values()))) + 1
    cand_keys = (np.arange(n)[:, None] * m + idx).ravel()
    rank = np.full((n, n_cand, len(results)), np.nan, dtype=np.float32)
    score = np.full((n, n_cand, len(results)), np.nan, dtype=np.float32)
    for si, (s_idx, s_score) in enumerate(results.values()):
        valid = s_idx.ravel() >= 0
        if not valid.any():
            continue
        keys = (np.arange(n)[:, None] * m + s_idx).ravel()[valid]
        o = np.argsort(keys)
        keys, ranks, vals = keys[o], np.tile(np.arange(s_idx.shape[1]), n)[valid][o], s_score.ravel()[valid][o]
        pos = np.minimum(np.searchsorted(keys, cand_keys), len(keys) - 1)
        hit = (keys[pos] == cand_keys) & (idx.ravel() >= 0)
        rank[..., si] = np.where(hit, ranks[pos], np.nan).reshape(n, n_cand)
        score[..., si] = np.where(hit, vals[pos], np.nan).reshape(n, n_cand)
    return Candidates(idx, rank, score, list(results))
