"""As-of statistics at prediction time t, computed only from interactions with ts < t.

Item popularity counts are rank-percentiles within the snapshot (drift-stable across windows). Missing = NaN.
"""

from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata

from onlyfinds.data.load import Dataset

DAY_MS = 86_400_000


@dataclass(frozen=True)
class Snapshot:
    """Interactions strictly before t."""

    t: int
    item: np.ndarray
    ts: np.ndarray
    rating: np.ndarray


def check_past(ts: np.ndarray, t: int) -> None:
    if len(ts) and int(ts.max()) >= t:
        raise ValueError(f"as-of features at t={t} were given rows with ts >= t (max ts {int(ts.max())})")


def snapshot(ds: Dataset, t: int) -> Snapshot:
    m = ds.inter_ts < t
    return Snapshot(t, ds.inter_item[m], ds.inter_ts[m], ds.inter_rating[m])


def rank_pct(x: np.ndarray) -> np.ndarray:
    return (rankdata(x) - 1) / max(len(x) - 1, 1)


def item_stats(snap: Snapshot, ds: Dataset) -> dict[str, np.ndarray]:
    """Per catalog item: I_* features as of snap.t."""
    check_past(snap.ts, snap.t)
    n = len(ds.item_ids)
    age = (snap.t - snap.ts) / DAY_MS
    count = {d: np.bincount(snap.item[age <= d] if d else snap.item, minlength=n) for d in (30, 90, 0)}
    rsum = np.bincount(snap.item, weights=snap.rating, minlength=n)
    first = np.full(n, np.inf)
    np.minimum.at(first, snap.item, snap.ts.astype(float))
    return {
        "I_pop30_pct": rank_pct(count[30]),
        "I_pop90_pct": rank_pct(count[90]),
        "I_pop_all_pct": rank_pct(count[0]),
        "I_avg_rating": np.where(count[0] > 0, rsum / np.maximum(count[0], 1), np.nan),
        "I_price_pct": ds.item_price_pct,
        "I_age_days": np.where(np.isfinite(first), (snap.t - first) / DAY_MS, np.nan),
    }


def user_stats(hist: np.ndarray, hist_ts: np.ndarray, t: int, ds: Dataset) -> dict[str, float]:
    """U_* features of one user from their history (all ts < t)."""
    check_past(hist_ts, t)
    age = (t - hist_ts) / DAY_MS
    cats = ds.item_cat[hist]
    cats = cats[cats >= 0]
    p = np.bincount(cats) / len(cats) if len(cats) else np.array([])
    p = p[p > 0]
    prices = ds.item_price[hist]
    return {
        "U_n_30": float((age <= 30).sum()),
        "U_n_90": float((age <= 90).sum()),
        "U_n_all": float(len(hist)),
        "U_cat_entropy": float(-(p * np.log2(p)).sum()) if len(p) else np.nan,
        "U_avg_price": float(np.nanmean(prices)) if np.isfinite(prices).any() else np.nan,
        "U_days_since_last": float(age.min()) if len(age) else np.nan,
    }
