"""Greedy MMR re-ranking with category/brand caps, bounded novelty boost and near-duplicate removal.

score_i = lam * (rel_norm_i + novelty_w * novelty_norm_i) - (1 - lam) * max_cos(i, selected)
Every adjustment (novelty boost, diversity penalty, drops, relaxed caps) lands in the per-item trace.
"""

from dataclasses import dataclass

import numpy as np

from onlyfinds.data.load import Dataset


@dataclass(frozen=True)
class Policy:
    lam: float
    cat_cap: int
    brand_cap: int
    novelty_w: float
    dup_cos: float


def novelty(ds: Dataset) -> np.ndarray:
    """-log2 W0 popularity share per catalog item (add-one smoothed so cold items stay finite)."""
    n = np.bincount(ds.inter_item[ds.inter_win == 0], minlength=len(ds.item_ids))
    return -np.log2((n + 1) / (n.sum() + len(n)))


def unit(x: np.ndarray) -> np.ndarray:
    span = x.max() - x.min() if len(x) else 0
    return (x - x.min()) / span if span > 0 else np.ones_like(x, dtype=float)


def rerank(items: np.ndarray, rel: np.ndarray, emb: np.ndarray, cat: np.ndarray, brand: np.ndarray,
           novelty: np.ndarray, k: int, p: Policy) -> tuple[np.ndarray, list[dict]]:
    """items, rel: candidates and ranker scores (any order). cat/brand/novelty/emb are per catalog index.

    Returns (selected items [<= k], trace for each selected item then each dropped item).
    """
    e = emb[items]
    sim = e @ e.T
    base = unit(rel.astype(float))
    boost = p.novelty_w * unit(novelty[items].astype(float))
    gain = base + boost
    c, b = cat[items], brand[items]
    _, c_code = np.unique(c, return_inverse=True)
    _, b_code = np.unique(b, return_inverse=True)
    cat_n, brand_n = np.zeros(c_code.max() + 1, int), np.zeros(b_code.max() + 1, int)
    chosen, trace, dropped = [], [], {}
    max_sim = np.full(len(items), -np.inf)
    alive = np.ones(len(items), bool)
    relaxed = False
    while len(chosen) < k and alive.any():
        penalty = np.where(np.isfinite(max_sim), max_sim, 0.0)
        mmr = p.lam * gain - (1 - p.lam) * penalty
        ok = alive
        if not relaxed:  # unknown category/brand (-1) is never capped
            ok = alive & ~((c >= 0) & (cat_n[c_code] >= p.cat_cap)) & ~((b >= 0) & (brand_n[b_code] >= p.brand_cap))
            if not ok.any():
                relaxed = True  # caps would starve the feed; fill remaining slots without them
                continue
        j = int(np.flatnonzero(ok)[np.argmax(mmr[ok])])
        chosen.append(j)
        alive[j] = False
        trace.append({"item": int(items[j]), "position": len(chosen) - 1, "ranker_score": float(rel[j]),
                      "rel_norm": float(base[j]), "novelty_boost": float(boost[j]),
                      "diversity_penalty": float((1 - p.lam) * penalty[j]), "mmr": float(mmr[j]),
                      "cap_relaxed": relaxed})
        cat_n[c_code[j]] += 1
        brand_n[b_code[j]] += 1
        max_sim = np.maximum(max_sim, sim[j])
        dup = alive & (sim[j] > p.dup_cos)
        for d in np.flatnonzero(dup):
            dropped[int(items[d])] = {"item": int(items[d]), "dropped": "near_duplicate", "of": int(items[j]),
                                      "cos": float(sim[j, d])}
        alive &= ~dup
    return items[chosen], trace + list(dropped.values())


def apply_policy(ranked, ds: Dataset, emb, nov, p: Policy, k: int, width: int) -> np.ndarray:
    """Re-rank each (items, scores) pair to k items; returns [n, width] -1 padded."""
    recs = np.full((len(ranked), width), -1, dtype=np.int64)
    for i, (items, sc) in enumerate(ranked):
        sel, _ = rerank(items, sc, emb, ds.item_cat, ds.item_store, nov, k, p)
        recs[i, : len(sel)] = sel
    return recs
