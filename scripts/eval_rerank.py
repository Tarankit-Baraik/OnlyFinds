"""Re-rank sweep on W2 -> reports/{category}/rerank_W2.json and configs/policy.yaml[{category}].

Sweep lambda x cat_cap on <= 10K W2 queries over the trained ranker's top-100. Pre-set rule: pick the most
diverse policy (ILD@20) whose relative NDCG@20 loss vs no re-ranking is <= 5%. The chosen policy is then
evaluated on all W2 queries via the P2 harness (rerank_W2 metrics in reports/{category}/rerank_policy_W2.json).
Usage: python scripts/eval_rerank.py [--config configs/default.yaml]
"""

import argparse
import json
from pathlib import Path

import numpy as np
import yaml

from onlyfinds.config import SEED, Config, config_hash, load_config
from onlyfinds.data.load import Dataset, load, processed_dir
from onlyfinds.data.provenance import git_commit
from onlyfinds.evaluation.metrics import ild, ranking_metrics
from onlyfinds.evaluation.protocol import Queries, build_queries, evaluate, reports_dir, subsample
from onlyfinds.features.build import context
from onlyfinds.ranking.ranker import Ranker
from onlyfinds.reranking.mmr import Policy, rerank
from onlyfinds.retrieval.semantic import load_or_embed
from onlyfinds.retrieval.sources import artifacts_dir, load_sources
from pipelines.train_ranker import featurize

LAMBDAS = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5]
CAT_CAPS = [2, 3, 5]
TOP = 100
SWEEP_QUERIES = 10_000
MAX_LOSS = 0.05
POLICY_PATH = Path("configs/policy.yaml")


def novelty(ds: Dataset) -> np.ndarray:
    """-log2 W0 popularity share per catalog item (add-one smoothed so cold items stay finite)."""
    n = np.bincount(ds.inter_item[ds.inter_win == 0], minlength=len(ds.item_ids))
    return -np.log2((n + 1) / (n.sum() + len(n)))


def ranked_candidates(cfg: Config, ds: Dataset, q: Queries, art: Path) -> list[tuple[np.ndarray, np.ndarray]]:
    """Per query: (top-TOP items, ranker scores) from the trained ranker."""
    sources, ranker = load_sources(cfg, ds, art), Ranker.load(art.parent / "ranker" / "ranker.pkl")
    ctx = context(ds, load_or_embed(ds, art), sources["knn"].sim, cfg.hist_len, q.t_ms)
    x, _, rq, ri, _ = featurize(q, sources, cfg, ctx, len(ds.item_ids) + 1)
    s = ranker.predict(x)
    bounds = np.searchsorted(rq, np.arange(len(q.users) + 1))
    out = []
    for i in range(len(q.users)):
        items, sc = ri[bounds[i]:bounds[i + 1]], s[bounds[i]:bounds[i + 1]]
        top = np.argsort(-sc, kind="stable")[:TOP]
        out.append((items[top], sc[top]))
    return out


def apply(ranked, ds: Dataset, emb, nov, p: Policy, k: int, width: int) -> np.ndarray:
    recs = np.full((len(ranked), width), -1, dtype=np.int64)
    for i, (items, sc) in enumerate(ranked):
        sel, _ = rerank(items, sc, emb, ds.item_cat, ds.item_store, nov, k, p)
        recs[i, : len(sel)] = sel
    return recs


def summarize(recs: np.ndarray, q: Queries, emb, ds: Dataset) -> dict:
    rel = np.array([np.isin(r, pos) & (r >= 0) for r, pos in zip(recs, q.positives, strict=True)])
    nd = ranking_metrics(rel, np.array([len(pos) for pos in q.positives]), [20])["ndcg@20"].mean()
    cats = [len(np.unique(ds.item_cat[r[r >= 0]])) for r in recs[:, :20]]
    return {"ndcg@20": float(nd), "ild@20": ild(recs[:, :20], emb), "distinct_cats@20": float(np.mean(cats)),
            "coverage@20": len(np.unique(recs[:, :20][recs[:, :20] >= 0])) / ds.n_vocab}


def run(cfg: Config, ds: Dataset, art: Path, out_dir: Path | None = None, policy_path: Path = POLICY_PATH) -> dict:
    out_dir = out_dir or reports_dir(cfg)
    emb, nov, r = load_or_embed(ds, art), novelty(ds), cfg.rerank
    q2 = build_queries(ds, 2)
    ranked = ranked_candidates(cfg, ds, q2, art)
    sweep_idx = np.isin(q2.users, subsample(q2, SWEEP_QUERIES).users)
    qs = Queries(2, q2.t_ms, q2.users[sweep_idx], [h for h, m in zip(q2.histories, sweep_idx, strict=True) if m],
                 [t for t, m in zip(q2.hist_ts, sweep_idx, strict=True) if m],
                 [p for p, m in zip(q2.positives, sweep_idx, strict=True) if m])
    ranked_s = [rc for rc, m in zip(ranked, sweep_idx, strict=True) if m]
    no_rerank = Policy(1.0, 10**9, 10**9, 0.0, 1.01)
    base = summarize(apply(ranked_s, ds, emb, nov, no_rerank, cfg.K_feed, cfg.K_feed), qs, emb, ds)
    rows = []
    for lam in LAMBDAS:
        for cap in CAT_CAPS:
            p = Policy(lam, cap, r.brand_cap, r.novelty_w, r.dup_cos)
            m = summarize(apply(ranked_s, ds, emb, nov, p, cfg.K_feed, cfg.K_feed), qs, emb, ds)
            m |= {"lambda": lam, "cat_cap": cap, "ndcg_loss": 1 - m["ndcg@20"] / max(base["ndcg@20"], 1e-12)}
            rows.append(m)
    ok = [m for m in rows if m["ndcg_loss"] <= MAX_LOSS]
    chosen = max(ok, key=lambda m: m["ild@20"]) if ok else None
    policy = Policy(chosen["lambda"], chosen["cat_cap"], r.brand_cap, r.novelty_w, r.dup_cos) if chosen else no_rerank
    full = apply(ranked, ds, emb, nov, policy, cfg.K_feed, max(cfg.K_eval))
    evaluate("rerank_policy", lambda q, k: full[:, :k], ds, 2, cfg, emb=emb, out_dir=out_dir)
    ranked_only = apply(ranked, ds, emb, nov, no_rerank, cfg.K_feed, max(cfg.K_eval))
    evaluate("rerank_none", lambda q, k: ranked_only[:, :k], ds, 2, cfg, emb=emb, out_dir=out_dir)
    report = {"window": "W2", "sweep_queries": len(qs.users), "rule": f"max ild@20 s.t. ndcg@20 loss <= {MAX_LOSS}",
              "no_rerank": base, "sweep": rows, "chosen": chosen,
              "provenance": {"config_hash": config_hash(cfg), "data_manifest_hash": ds.manifest_hash,
                             "git_commit": git_commit(), "seed": SEED}}
    (out_dir / "rerank_W2.json").write_text(json.dumps(report, indent=2))
    policies = yaml.safe_load(policy_path.read_text()) if policy_path.exists() else {}
    policies[cfg.category] = {"lambda": policy.lam, "cat_cap": policy.cat_cap, "brand_cap": policy.brand_cap,
                              "novelty_w": policy.novelty_w, "dup_cos": policy.dup_cos, "source": "rerank_W2.json"}
    policy_path.write_text(yaml.safe_dump(policies, sort_keys=True))
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    rep = run(cfg, load(processed_dir(cfg.category)), artifacts_dir(cfg))
    print("no rerank", rep["no_rerank"])
    print("chosen", rep["chosen"])
