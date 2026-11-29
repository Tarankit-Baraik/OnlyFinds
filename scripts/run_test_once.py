"""Evaluate the frozen ladder on the W3 test window, once per config hash (guarded; --force reruns and is logged).

Ladder: random -> pop -> pop_cat -> knn -> mf -> tt -> sem -> union -> +ranker -> +rerank.
Writes reports/{category}/{name}_W3.json and appends reports/{category}/test_runs.json.
Usage: python scripts/run_test_once.py [--force] [--config configs/default.yaml]
"""

import argparse
from pathlib import Path

import numpy as np
import yaml

from onlyfinds.config import load_config
from onlyfinds.data.load import load, processed_dir
from onlyfinds.evaluation.baselines import baselines
from onlyfinds.evaluation.protocol import build_queries, claim_test_run, evaluate
from onlyfinds.features.build import context
from onlyfinds.ranking.pipeline import TOP, featurize, top_by_score
from onlyfinds.ranking.ranker import Ranker, order_candidates
from onlyfinds.reranking.mmr import Policy, apply_policy, novelty
from onlyfinds.retrieval.semantic import load_or_embed
from onlyfinds.retrieval.sources import ORDER, artifacts_dir, load_sources

CHUNK = 5_000
LADDER = ["random", "pop", "pop_cat", *ORDER[:3], "sem", "union", "ranker", "rerank"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    a = ap.parse_args()
    cfg = load_config(a.config)
    ds, art = load(processed_dir(cfg.category)), artifacts_dir(cfg)
    p = yaml.safe_load(Path("configs/policy.yaml").read_text())[cfg.category]  # frozen on W2 by eval_rerank
    emb, sources = load_or_embed(ds, art), load_sources(cfg, ds, art)
    kmax = max(cfg.K_eval)
    q3 = build_queries(ds, 3)
    recs = {name: rec(q3, kmax) for name, rec in baselines(ds).items()}
    recs |= {s: sources[s].retrieve(q3, kmax)[0] for s in ("knn", "mf", "tt", "sem")}
    ranker, nov = Ranker.load(art.parent / "ranker" / "ranker.pkl"), novelty(ds)
    policy = Policy(p["lambda"], p["cat_cap"], p["brand_cap"], p["novelty_w"], p["dup_cos"])
    ctx = context(ds, emb, sources["knn"].sim, cfg.hist_len, q3.t_ms)
    parts = {"union": [], "ranker": [], "rerank": []}
    for lo in range(0, len(q3.users), CHUNK):  # one chunk of features in memory at a time
        qc = q3.take(slice(lo, lo + CHUNK))
        x, _, rq, ri, cand = featurize(qc, sources, cfg, ctx, len(ds.item_ids) + 1)
        scores = ranker.predict(x)
        parts["union"].append(cand[:, :kmax])
        parts["ranker"].append(order_candidates(cand, rq, ri, scores, kmax))
        parts["rerank"].append(apply_policy(top_by_score(rq, ri, scores, len(qc.users), TOP), ds, emb, nov, policy,
                                            cfg.K_feed, kmax))
    recs |= {name: np.vstack(v) for name, v in parts.items()}
    claim_test_run(cfg, LADDER, a.force)  # only now: a crash while building lists must not burn the run
    for name in LADDER:
        r = evaluate(name, lambda q, k, rec=recs[name]: rec[:, :k], ds, 3, cfg, emb=emb, allow_test=True)
        print(name, {m: round(r["metrics"][m]["mean"], 5) for m in ("recall@20", "ndcg@20")})
