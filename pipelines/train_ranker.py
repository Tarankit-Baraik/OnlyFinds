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
from onlyfinds.features.build import context
from onlyfinds.features.registry import GROUPS, NAMES
from onlyfinds.ranking.pipeline import featurize, keep_positive_groups
from onlyfinds.ranking.ranker import KINDS, Ranker, order_candidates
from onlyfinds.retrieval.semantic import load_or_embed
from onlyfinds.retrieval.sources import artifacts_dir, load_sources

VAL_QUERIES = 10_000  # W2 groups used for early stopping and ablations
EVAL_CHUNK = 5_000  # W2 queries featurized per pass (bounds memory on large categories)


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
    val_q = np.sort(np.random.default_rng(SEED).choice(len(q2.users), min(VAL_QUERIES, len(q2.users)), replace=False))
    qv = q2.take(val_q)
    xva, yva, rqva, riva, cva = featurize(qv, sources, cfg, ctx(q2.t_ms), m)
    xv, yv, rqv, _ = keep_positive_groups(xva, yva, rqva, riva)

    models = {k: Ranker.fit(k, x1, y1, rq1, xv, yv, rqv) for k in KINDS}
    parts = {"union_order": [], **{f"ranker_{k}": [] for k in KINDS}}
    for lo in range(0, len(q2.users), EVAL_CHUNK):  # one chunk of features in memory at a time
        x, _, rq, ri, c = featurize(q2.take(slice(lo, lo + EVAL_CHUNK)), sources, cfg, ctx(q2.t_ms), m)
        parts["union_order"].append(c[:, :kmax])
        for k, model in models.items():
            parts[f"ranker_{k}"].append(order_candidates(c, rq, ri, model.predict(x), kmax))
    recs = {name: np.vstack(p) for name, p in parts.items()}
    main = {name: evaluate(name, lambda q, k, r=r: r[:, :k], ds, 2, cfg, out_dir=out_dir)["metrics"]["ndcg@20"]
            for name, r in recs.items()}

    # Feature-group ablations (lambdarank without one group), scored on the validation queries.
    ablations = {"all": mean_ndcg20(recs["ranker_lambdarank"][val_q], qv, cfg)}
    for group, cols in GROUPS.items():
        keep = [j for j, n in enumerate(NAMES) if n not in cols]
        model = Ranker.fit("lambdarank", x1[:, keep], y1, rq1, xv[:, keep], yv, rqv)
        r = order_candidates(cva, rqva, riva, model.predict(xva[:, keep]), kmax)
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
