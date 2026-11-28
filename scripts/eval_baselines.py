"""Evaluate baselines on W2 -> reports/{random,pop,pop_cat}_W2.json.

Usage: python scripts/eval_baselines.py [--processed data/processed]
"""

import argparse
from pathlib import Path

from onlyfinds.config import load_config
from onlyfinds.data.load import load
from onlyfinds.evaluation.baselines import baselines
from onlyfinds.evaluation.protocol import evaluate

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--processed", type=Path, default=Path("data/processed"))
    cfg, ds = load_config(), load(ap.parse_args().processed)
    for name, rec in baselines(ds).items():
        r = evaluate(name, rec, ds, 2, cfg)
        print(name, r["n_users"], {m: round(r["metrics"][m]["mean"], 5) for m in ("recall@10", "recall@50", "ndcg@20")})
    print("random sanity: expected recall@K ~ K/|vocab| =", {k: round(k / ds.n_vocab, 5) for k in cfg.K_eval})
