"""Retrieval evaluation on W2 -> reports/{category}/retrieval_W2.json.

Recall@{100,300,500} per source and for the merged union (bootstrap CIs), leave-one-source-out union recall,
pairwise top-100 overlap, Recall@300 by user-activity tercile and item-popularity third.
Usage: python scripts/eval_retrieval.py [--config configs/default.yaml]
"""

import argparse
import json
from pathlib import Path

import numpy as np

from onlyfinds.config import SEED, Config, config_hash, load_config
from onlyfinds.data.load import Dataset, load, processed_dir
from onlyfinds.data.provenance import git_commit
from onlyfinds.evaluation.protocol import bootstrap_ci, build_queries, candidate_recall, reports_dir, segments
from onlyfinds.retrieval.merge import merge
from onlyfinds.retrieval.sources import load_sources

NS = [100, 300, 500]


def evaluate_retrieval(cfg: Config, ds: Dataset, sources: dict, out_dir: Path | None = None) -> dict:
    q = build_queries(ds, 2)
    results = {name: s.retrieve(q, max(NS)) for name, s in sources.items()}
    quotas = cfg.quotas.model_dump()

    def union(names):
        idx = merge({s: results[s] for s in names}, quotas, cfg.N_candidates).idx
        return np.pad(idx, ((0, 0), (0, max(0, max(NS) - idx.shape[1]))), constant_values=-1)

    active = [s for s in results if quotas.get(s, 0) > 0]
    lists = {**{s: r[0] for s, r in results.items()}, "union": union(active)}
    per_source, by_bucket = {}, {}
    for name, idx in lists.items():
        per_user = candidate_recall(idx, q, NS)
        per_source[name] = bootstrap_ci(per_user, cfg.bootstrap)
        rel = np.array([np.isin(r, p) & (r >= 0) for r, p in zip(idx, q.positives, strict=True)])
        by_bucket[name] = segments(q, ds, rel, idx, {"recall@300": per_user["recall@300"]}, [300])
    loo = {s: float(candidate_recall(union([a for a in active if a != s]), q, [500])["recall@500"].mean())
           for s in active} if len(active) > 1 else {}  # one active source: nothing to leave out
    top = {s: r[0][:, :100] for s, r in results.items()}
    names = list(top)
    overlap = {f"{a}|{b}": float(np.mean([len(np.intersect1d(x[x >= 0], y[y >= 0])) / 100
                                          for x, y in zip(top[a], top[b], strict=True)]))
               for i, a in enumerate(names) for b in names[i + 1:]}
    pop300 = per_source["pop"]["recall@300"]["mean"]
    best_single = max(per_source[s]["recall@500"]["mean"] for s in results)
    report = {
        "window": "W2",
        "n_users": len(q.users),
        "n_vocab": ds.n_vocab,
        "quotas": quotas,
        "N_candidates": cfg.N_candidates,
        "recall": per_source,
        "leave_one_out_union_recall@500": loo,
        "overlap@100": overlap,
        "buckets": by_bucket,
        "gate": {
            "beats_pop_recall@300": {s: per_source[s]["recall@300"]["mean"] > pop300 for s in results if s != "pop"},
            "union_recall@500": per_source["union"]["recall@500"]["mean"],
            "best_single_recall@500": best_single,
            "union_ge_best_single": per_source["union"]["recall@500"]["mean"] >= best_single,
        },
        "provenance": {"config_hash": config_hash(cfg), "data_manifest_hash": ds.manifest_hash,
                       "git_commit": git_commit(), "seed": SEED, "bootstrap": cfg.bootstrap},
    }
    out_dir = out_dir or reports_dir(cfg)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "retrieval_W2.json").write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    ds = load(processed_dir(cfg.category))
    r = evaluate_retrieval(cfg, ds, load_sources(cfg, ds))
    print("users", r["n_users"], {s: {k: round(v["mean"], 4) for k, v in m.items()} for s, m in r["recall"].items()})
    print("leave-one-out", {s: round(v, 4) for s, v in r["leave_one_out_union_recall@500"].items()})
    print("gate", r["gate"])
