"""Offline evaluation protocol: full ranking over vocab minus history, warm users, bootstrap CIs, segments.

A recommender is `recommend(q: Queries, k) -> int array [len(q.users), k]` of vocab indices, -1 padded.
Prediction time t of window Wk is its start; history = all of a user's interactions with ts < t.
Positives = the user's Wk items that are in vocab (cold items cannot be ranked); users need >= 1 positive.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from onlyfinds.config import SEED, Config, config_hash
from onlyfinds.data.load import Dataset
from onlyfinds.data.provenance import git_commit
from onlyfinds.evaluation.metrics import beyond_accuracy, ranking_metrics, topk

WARM_MIN_HIST = 3


def reports_dir(cfg: Config) -> Path:
    return Path("reports") / cfg.category


@dataclass(frozen=True)
class Queries:
    window: int
    t_ms: int
    users: np.ndarray  # user codes
    histories: list[np.ndarray]  # catalog indices, chronological
    hist_ts: list[np.ndarray]  # Unix ms, aligned with histories
    positives: list[np.ndarray]  # vocab indices

    def take(self, idx) -> "Queries":
        """Sub-batch by slice, boolean mask or index array (order kept)."""
        idx = np.arange(len(self.users))[idx]
        return Queries(self.window, self.t_ms, self.users[idx], [self.histories[i] for i in idx],
                       [self.hist_ts[i] for i in idx], [self.positives[i] for i in idx])


def build_queries(ds: Dataset, window: int, min_hist: int = WARM_MIN_HIST) -> Queries:
    n_users = len(ds.user_ids)
    row_user = ds.row_user()
    hist_len = np.bincount(row_user[ds.inter_win < window], minlength=n_users)
    pos_rows = (ds.inter_win == window) & (ds.inter_item < ds.n_vocab)
    users = np.flatnonzero((hist_len >= min_hist) & (np.bincount(row_user[pos_rows], minlength=n_users) > 0))
    hists, hts, pos = [], [], []
    for u in users:
        lo, hi, h = ds.user_start[u], ds.user_start[u + 1], hist_len[u]
        hists.append(ds.inter_item[lo : lo + h])  # rows sorted by ts, so history is a prefix
        hts.append(ds.inter_ts[lo : lo + h])
        pos.append(ds.inter_item[lo:hi][pos_rows[lo:hi]])
    return Queries(window, ds.window_start(window), users, hists, hts, pos)


def subsample(q: Queries, n: int) -> Queries:
    """At most n queries, chosen with the fixed seed (order preserved)."""
    if len(q.users) <= n:
        return q
    return q.take(np.sort(np.random.default_rng(SEED).choice(len(q.users), n, replace=False)))


def retrieve_dense(q: Queries, k: int, n_items: int, score_fn, batch: int = 512) -> tuple[np.ndarray, np.ndarray]:
    """Top-k of score_fn(query_indices) -> [b, n_items] per query, excluding history.

    Returns (idx [n, k] int, -1 padded; score [n, k] float, NaN where padded).
    """
    idx_out, score_out = [], []
    for lo in range(0, len(q.users), batch):
        rows = np.arange(lo, min(lo + batch, len(q.users)))
        scores = np.array(score_fn(rows), dtype=np.float32)  # float32 halves memory at full-catalog width
        for r, i in enumerate(rows):
            h = q.histories[i]
            scores[r, h[h < n_items]] = -np.inf
        top = topk(scores, k)
        idx_out.append(top)
        score_out.append(np.where(top >= 0, np.take_along_axis(scores, np.maximum(top, 0), 1), np.nan))
    if not idx_out:
        return np.empty((0, k), dtype=np.int64), np.empty((0, k))
    return np.vstack(idx_out), np.vstack(score_out)


def rank_dense(q: Queries, k: int, n_vocab: int, score_fn, batch: int = 512) -> np.ndarray:
    """Rank all vocab items by score_fn(query_indices) -> [b, n_vocab], excluding each user's history."""
    return retrieve_dense(q, k, n_vocab, score_fn, batch)[0]


def candidate_recall(idx: np.ndarray, q: Queries, ks: list[int]) -> dict[str, np.ndarray]:
    """Per-user recall@k of candidate lists idx [n, >=max(ks)] (-1 padded) against q.positives."""
    rel = np.array([np.isin(r, p) & (r >= 0) for r, p in zip(idx, q.positives, strict=True)])
    n_pos = np.array([len(p) for p in q.positives])
    return {f"recall@{k}": rel[:, :k].sum(1) / n_pos for k in ks}


def bootstrap_ci(per_user: dict[str, np.ndarray], n_boot: int) -> dict[str, dict]:
    n = len(next(iter(per_user.values())))
    rng = np.random.default_rng(SEED)
    means = {name: [] for name in per_user}
    for lo in range(0, n_boot, 50):  # chunks keep memory at 50 * n_users ints
        idx = rng.integers(0, n, size=(min(50, n_boot - lo), n))
        for name, v in per_user.items():
            means[name].append(v[idx].mean(1))
    return {
        name: {"mean": float(v.mean()),
               "ci95": [float(x) for x in np.percentile(np.concatenate(means[name]), [2.5, 97.5])]}
        for name, v in per_user.items()
    }


def segments(q: Queries, ds: Dataset, rel: np.ndarray, recs: np.ndarray, per_user: dict, ks: list[int]) -> dict:
    hist_len = np.array([len(h) for h in q.histories])
    t1, t2 = np.quantile(hist_len, [1 / 3, 2 / 3])
    act = np.where(hist_len <= t1, 0, np.where(hist_len <= t2, 1, 2))
    user_act = {
        name: {"n": int((act == s).sum()), "max_hist": int(hist_len[act == s].max()),
               **{m: float(v[act == s].mean()) for m, v in per_user.items()}}
        for s, name in enumerate(["low", "mid", "high"]) if (act == s).any()
    }
    # Item popularity thirds by W0 interaction mass: head holds the first third of all W0 interactions.
    pop = ds.w0_pop_share()
    order = np.argsort(-pop, kind="stable")
    before = np.cumsum(pop[order]) - pop[order]
    item_seg = np.empty(ds.n_vocab, dtype=np.int8)
    item_seg[order] = (before >= 1 / 3).astype(np.int8) + (before >= 2 / 3)
    rec_seg = item_seg[np.maximum(recs, 0)]
    item_pop = {}
    for s, name in enumerate(["head", "torso", "tail"]):
        n_pos = np.array([(item_seg[p] == s).sum() for p in q.positives])
        has = n_pos > 0
        item_pop[name] = {"n_users": int(has.sum()), "n_items": int((item_seg == s).sum())}
        for k in ks:
            hits = (rel[:, :k] & (rec_seg[:, :k] == s)).sum(1)
            item_pop[name][f"recall@{k}"] = float((hits[has] / n_pos[has]).mean()) if has.any() else None
            item_pop[name][f"rec_share@{k}"] = float((rec_seg[:, :k][recs[:, :k] >= 0] == s).mean())
    return {"user_activity": user_act, "item_popularity": item_pop}


def evaluate(name: str, recommend, ds: Dataset, window: int, cfg: Config, emb: np.ndarray | None = None,
             allow_test: bool = False, out_dir: Path | None = None) -> dict:
    """Evaluate recommend on window; write {out_dir}/{name}_W{window}.json and return the report."""
    if window == 3 and not allow_test:
        raise PermissionError("W3 is the test window; evaluate it only via scripts/run_test_once.py")
    q = build_queries(ds, window)
    if len(q.users) == 0:
        raise ValueError(f"no warm users with vocab positives in W{window}")
    ks, kmax = cfg.K_eval, max(cfg.K_eval)
    recs = np.asarray(recommend(q, kmax))
    if recs.shape != (len(q.users), kmax) or not np.issubdtype(recs.dtype, np.integer):
        raise ValueError(f"{name}: expected int recs of shape {(len(q.users), kmax)}, got {recs.dtype} {recs.shape}")
    if recs.min() < -1 or recs.max() >= ds.n_vocab:
        raise ValueError(f"{name}: rec indices must be vocab indices in [0, {ds.n_vocab}) or -1")
    leaks = sum(bool(np.isin(r[r >= 0], h).any()) for r, h in zip(recs, q.histories, strict=True))
    if leaks:
        raise ValueError(f"{name}: {leaks} users were recommended items from their history")
    rel = np.array([np.isin(r, p) & (r >= 0) for r, p in zip(recs, q.positives, strict=True)])
    per_user = ranking_metrics(rel, np.array([len(p) for p in q.positives]), ks)
    report = {
        "name": name,
        "window": f"W{window}",
        "n_users": len(q.users),
        "n_vocab": ds.n_vocab,
        "Ks": ks,
        "metrics": bootstrap_ci(per_user, cfg.bootstrap),
        "beyond_accuracy": beyond_accuracy(recs, ks, ds.n_vocab, ds.w0_pop_share(), ds.item_cat, emb),
        "segments": segments(q, ds, rel, recs, per_user, ks),
        "provenance": {"config_hash": config_hash(cfg), "data_manifest_hash": ds.manifest_hash,
                       "git_commit": git_commit(), "seed": SEED, "bootstrap": cfg.bootstrap},
    }
    out_dir = out_dir or reports_dir(cfg)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{name}_W{window}.json").write_text(json.dumps(report, indent=2))
    return report


def claim_test_run(cfg: Config, names: list[str], force: bool, log: Path | None = None) -> None:
    """Record a W3 run; refuse a second run for the same config hash unless force."""
    log = log or reports_dir(cfg) / "test_runs.json"
    runs = json.loads(log.read_text()) if log.exists() else []
    h = config_hash(cfg)
    prior = [r for r in runs if r["config_hash"] == h]
    if prior and not force:
        raise PermissionError(f"W3 already evaluated for config {h} at {prior[-1]['utc']}; use --force to rerun")
    runs.append({"config_hash": h, "git_commit": git_commit(), "utc": datetime.now(UTC).isoformat(),
                 "names": names, "forced": bool(prior)})
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(runs, indent=2))
