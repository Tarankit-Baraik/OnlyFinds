"""Evaluate baselines on W2 -> reports/{category}/{random,pop,pop_cat}_W2.json.

Usage: python scripts/eval_baselines.py [--config configs/default.yaml]
"""

import argparse
from pathlib import Path

from onlyfinds.config import load_config
from onlyfinds.data.load import load, processed_dir
from onlyfinds.evaluation.baselines import baselines
from onlyfinds.evaluation.protocol import evaluate

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    ds = load(processed_dir(cfg.category))
    for name, rec in baselines(ds).items():
        r = evaluate(name, rec, ds, 2, cfg)
        print(name, r["n_users"], {m: round(r["metrics"][m]["mean"], 5) for m in ("recall@10", "recall@50", "ndcg@20")})
    print("random sanity: expected recall@K ~ K/|vocab| =", {k: round(k / ds.n_vocab, 5) for k in cfg.K_eval})
