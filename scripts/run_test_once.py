"""Evaluate the model ladder on the W3 test window, once per config hash (guarded; --force to rerun).

Usage: python scripts/run_test_once.py [--force] [--processed data/processed]
"""

import argparse
from pathlib import Path

from onlyfinds.config import load_config
from onlyfinds.data.load import load
from onlyfinds.evaluation.baselines import baselines
from onlyfinds.evaluation.protocol import claim_test_run, evaluate

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--processed", type=Path, default=Path("data/processed"))
    a = ap.parse_args()
    cfg, ds = load_config(), load(a.processed)
    ladder = baselines(ds)
    claim_test_run(cfg, list(ladder), a.force)
    for name, rec in ladder.items():
        r = evaluate(name, rec, ds, 3, cfg, allow_test=True)
        print(name, {m: round(r["metrics"][m]["mean"], 5) for m in ("recall@20", "ndcg@20")})
