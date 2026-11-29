"""Train rankers on W1 labels over W0-retrieved candidates; select on W2; evaluate end to end on W2.

Writes reports/{category}/{union_order,ranker_*}_W2.json (P2 harness), reports/{category}/ranker_W2.json
(models, feature-group ablations, gain importance) and artifacts/{category}/ranker/{train.parquet,ranker.pkl}.
Usage: python pipelines/train_ranker.py [--config configs/default.yaml]
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from onlyfinds.config import SEED, Config, config_hash, load_config
from onlyfinds.data.load import Dataset, load, processed_dir
from onlyfinds.data.provenance import git_commit
from onlyfinds.evaluation.metrics import ranking_metrics
from onlyfinds.evaluation.protocol import Queries, bootstrap_ci, build_queries, evaluate, reports_dir, subsample
from onlyfinds.features.build import build_matrix, context
from onlyfinds.features.registry import GROUPS, NAMES
from onlyfinds.ranking.ranker import KINDS, Ranker, order_candidates
from onlyfinds.retrieval.merge import merge
from onlyfinds.retrieval.semantic import load_or_embed
from onlyfinds.retrieval.sources import ORDER, artifacts_dir, load_sources

VAL_QUERIES = 10_000  # W2 groups used for early stopping and ablations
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


def mean_ndcg20(recs: np.ndarray, q: Queries, cfg: Config) -> dict:
    rel = np.array([np.isin(r, p) & (r >= 0) for r, p in zip(recs, q.positives, strict=True)])
    per = ranking_metrics(rel, np.array([len(p) for p in q.positives]), [20])
    return bootstrap_ci({"ndcg@20": per["ndcg@20"]}, cfg.bootstrap)["ndcg@20"]


def run(cfg: Config, ds: Dataset, art: Path, out_dir: Path | None = None) -> dict:
    out_dir = out_dir or reports_dir(cfg)
    sources = load_sources(cfg, ds, art)
    emb, knn = load_or_embed(ds, art), sources["knn"].sim
    m, kmax = len(ds.item_ids) + 1, max(cfg.K_eval)
    ctx_for = {}

    def ctx(t):
        if t not in ctx_for:
            ctx_for[t] = context(ds, emb, knn, cfg.hist_len, t)
        return ctx_for[t]

    q1 = subsample(build_queries(ds, 1), cfg.ranker_max_queries)
    x1, y1, rq1, ri1, _ = featurize(q1, sources, cfg, ctx(q1.t_ms), m)
    x1, y1, rq1, ri1 = keep_positive_groups(x1, y1, rq1, ri1)
    rank_dir = art.parent / "ranker"
    rank_dir.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table({**{n: x1[:, j] for j, n in enumerate(NAMES)}, "query": rq1, "item": ri1, "label": y1}),
                   rank_dir / "train.parquet")

    q2 = build_queries(ds, 2)
    x2, y2, rq2, ri2, c2 = featurize(q2, sources, cfg, ctx(q2.t_ms), m)
    val_q = np.sort(np.random.default_rng(SEED).choice(len(q2.users), min(VAL_QUERIES, len(q2.users)), replace=False))
    in_val = np.isin(rq2, val_q)
    xv, yv, rqv, _ = keep_positive_groups(x2[in_val], y2[in_val], rq2[in_val], ri2[in_val])

    models = {k: Ranker.fit(k, x1, y1, rq1, xv, yv, rqv) for k in KINDS}
    recs = {"union_order": c2[:, :kmax]}
    for k, model in models.items():
        recs[f"ranker_{k}"] = order_candidates(c2, rq2, ri2, model.predict(x2), kmax)
    main = {name: evaluate(name, lambda q, k, r=r: r[:, :k], ds, 2, cfg, out_dir=out_dir)["metrics"]["ndcg@20"]
            for name, r in recs.items()}

    # Feature-group ablations (lambdarank without one group), scored on the validation queries.
    qv = Queries(2, q2.t_ms, q2.users[val_q], [q2.histories[i] for i in val_q], [q2.hist_ts[i] for i in val_q],
                 [q2.positives[i] for i in val_q])
    vmask = np.isin(rq2, val_q)
    remap = np.searchsorted(val_q, rq2[vmask])
    ablations = {"all": mean_ndcg20(recs["ranker_lambdarank"][val_q], qv, cfg)}
    for group, cols in GROUPS.items():
        keep = [j for j, n in enumerate(NAMES) if n not in cols]
        model = Ranker.fit("lambdarank", x1[:, keep], y1, rq1, xv[:, keep], yv, rqv)
        r = order_candidates(c2[val_q], remap, ri2[vmask], model.predict(x2[vmask][:, keep]), kmax)
        ablations[f"-{group}"] = mean_ndcg20(r, qv, cfg)

    best = max(KINDS, key=lambda k: main[f"ranker_{k}"]["mean"])
    models[best].save(rank_dir / "ranker.pkl")
    gain = models["lambdarank"].model.feature_importance("gain")
    report = {
        "window": "W2",
        "train": {"queries": int(len(np.unique(rq1))), "rows": int(len(y1)), "positive_rate": float(y1.mean())},
        "ndcg@20": main,
        "best": best,
        "gate_lambdarank_ge_union": main["ranker_lambdarank"]["mean"] >= main["union_order"]["mean"],
        "best_iteration": {k: int(models[k].model.best_iteration) for k in KINDS if k != "logistic"},
        "ablations_ndcg@20_val": ablations,
        "gain_importance": dict(sorted(zip(NAMES, map(float, gain), strict=True), key=lambda kv: -kv[1])),
        "provenance": {"config_hash": config_hash(cfg), "data_manifest_hash": ds.manifest_hash,
                       "git_commit": git_commit(), "seed": SEED, "val_queries": len(val_q)},
    }
    (out_dir / "ranker_W2.json").write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    r = run(cfg, load(processed_dir(cfg.category)), artifacts_dir(cfg))
    print(json.dumps({k: r[k] for k in ("train", "ndcg@20", "best", "gate_lambdarank_ge_union", "best_iteration")},
                     indent=1))
    print("ablations", {k: round(v["mean"], 4) for k, v in r["ablations_ndcg@20_val"].items()})
    print("top gain", list(r["gain_importance"])[:8])
