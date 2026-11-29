"""Feed latency per stage -> reports/{category}/latency.json (in-process engine; excludes HTTP and any LLM call).

200 warm users (>= 3 interactions before the bundle snapshot), concurrency 1 and 8. Budget: feed p95 <= 150 ms.
Usage: python scripts/bench_latency.py [--config configs/default.yaml]
"""

import argparse
import json
import os
import platform
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from onlyfinds.api.app import bundle_path
from onlyfinds.api.engine import Engine
from onlyfinds.config import SEED, Config, config_hash, load_config
from onlyfinds.data.provenance import git_commit
from onlyfinds.evaluation.protocol import reports_dir

N_REQUESTS = 200
BUDGET_P95_MS = 150


def hardware() -> dict:
    import ctypes

    mem = None
    if platform.system() == "Windows":
        class MemStatus(ctypes.Structure):
            _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong)] + \
                       [(f"f{i}", ctypes.c_ulonglong) for i in range(6)]
        m = MemStatus()
        m.len = ctypes.sizeof(m)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        mem = round(m.total / 2**30, 1)
    elif hasattr(os, "sysconf"):
        mem = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    return {"cpu": platform.processor(), "logical_cpus": os.cpu_count(), "ram_gb": mem,
            "os": platform.platform(), "python": platform.python_version(),
            "threads": {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}


def bench(eng: Engine, cfg: Config, concurrency: int) -> dict:
    ds = eng.ds
    hist = np.bincount(ds.row_user()[ds.inter_ts < eng.t], minlength=len(ds.user_ids))
    users = np.random.default_rng(SEED).choice(np.flatnonzero(hist >= 3), N_REQUESTS, replace=False)

    def one(code):
        h, ts = eng.history(int(code))
        t0 = time.perf_counter()
        _, trace = eng.recommend(h, ts, set(), cfg.K_feed, int(code))
        return trace["stage_ms"] | {"total": (time.perf_counter() - t0) * 1000}

    one(users[0])  # warm-up (lazy caches)
    with ThreadPoolExecutor(concurrency) as pool:
        runs = list(pool.map(one, users))
    return {stage: {f"p{q}": round(float(np.percentile([r[stage] for r in runs], q)), 2) for q in (50, 95, 99)}
            for stage in runs[0]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    eng = Engine(bundle_path(cfg), cfg)
    result = {"requests": N_REQUESTS, "budget_feed_p95_ms": BUDGET_P95_MS, "scope": "in-process engine, no HTTP/LLM",
              "concurrency": {str(c): bench(eng, cfg, c) for c in (1, 8)}, "hardware": hardware(),
              "provenance": {"config_hash": config_hash(cfg), "bundle": eng.manifest["version"],
                             "git_commit": git_commit(), "seed": SEED}}
    result["within_budget"] = {c: r["total"]["p95"] <= BUDGET_P95_MS for c, r in result["concurrency"].items()}
    out = reports_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    (out / "latency.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({c: r["total"] for c, r in result["concurrency"].items()}), result["within_budget"])
