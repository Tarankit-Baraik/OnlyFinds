"""Replay simulation (labelled "simulated"): users step through their real W3 interactions with session updates.

At each step the engine serves a feed from the history so far; a hit means the user's next real W3 item is in
the feed; that item is then revealed as a click. Replay only credits historically observed interactions.
Usage: python -m onlyfinds.evaluation.simulator [--config configs/default.yaml]
"""

import argparse
import json
from pathlib import Path

import numpy as np

from onlyfinds.api.engine import Engine
from onlyfinds.config import SEED, Config, config_hash, load_config
from onlyfinds.data.provenance import git_commit
from onlyfinds.evaluation.metrics import ild
from onlyfinds.evaluation.protocol import reports_dir

N_USERS, MAX_STEPS = 500, 5


def simulate(eng: Engine, cfg: Config, n_users: int = N_USERS, max_steps: int = MAX_STEPS) -> dict:
    ds = eng.ds
    row_user = ds.row_user()
    hist_n = np.bincount(row_user[ds.inter_ts < eng.t], minlength=len(ds.user_ids))
    w3 = (ds.inter_win == 3) & (ds.inter_item < ds.n_vocab)
    pool = np.flatnonzero((hist_n >= 3) & (np.bincount(row_user[w3], minlength=len(ds.user_ids)) > 0))
    users = np.sort(np.random.default_rng(SEED).choice(pool, min(n_users, len(pool)), replace=False))
    pop = ds.w0_pop_share()
    order = np.argsort(-pop, kind="stable")
    tail = np.zeros(ds.n_vocab, bool)
    tail[order[(np.cumsum(pop[order]) - pop[order]) >= 2 / 3]] = True
    hits = [[] for _ in range(max_steps)]
    discovery, tail_hits, repetition, diversity, shown = [], [], [], [], set()
    for u in users:
        hist, hts = eng.history(int(u))
        lo, hi = ds.user_start[u], ds.user_start[u + 1]
        future = ds.inter_item[lo:hi][w3[lo:hi]][:max_steps]
        prev = None
        for s, target in enumerate(future):
            feed, _ = eng.recommend(hist, hts, set(), cfg.K_feed, int(u))
            hit = int(target) in feed
            hits[s].append(hit)
            if hit:
                discovery.append(ds.item_cat[target] >= 0 and ds.item_cat[target] not in set(ds.item_cat[hist]))
                tail_hits.append(bool(tail[target]))
            if prev is not None and feed:
                repetition.append(len(set(feed) & prev) / len(feed))
            diversity.append(ild(np.array([feed]), eng.emb) if len(feed) > 1 else np.nan)
            shown.update(feed)
            prev = set(feed)
            hist = np.append(hist, target)
            hts = np.append(hts, eng.t - 1)  # revealed click joins the session just before t
    per_step = [float(np.mean(h)) if h else None for h in hits]
    return {
        "label": "simulated (replay of logged W3 interactions)",
        "users": len(users),
        "K": cfg.K_feed,
        "hit_rate_per_step": per_step,
        "hit_rate_overall": float(np.mean([x for h in hits for x in h])),
        "users_per_step": [len(h) for h in hits],
        "discovery_rate_of_hits": float(np.mean(discovery)) if discovery else None,
        "tail_share_of_hits": float(np.mean(tail_hits)) if tail_hits else None,
        "catalog_coverage": len(shown) / ds.n_vocab,
        "mean_ild": float(np.nanmean(diversity)),
        "repetition_between_steps": float(np.mean(repetition)) if repetition else None,
    }


if __name__ == "__main__":
    from onlyfinds.api.app import bundle_path

    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    eng = Engine(bundle_path(cfg), cfg)
    report = simulate(eng, cfg) | {"provenance": {"config_hash": config_hash(cfg), "bundle": eng.manifest["version"],
                                                   "git_commit": git_commit(), "seed": SEED}}
    out = reports_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    (out / "simulation.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ("users", "hit_rate_per_step", "catalog_coverage", "mean_ild")}))
