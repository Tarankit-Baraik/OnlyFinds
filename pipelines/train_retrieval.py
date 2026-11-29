"""Train retrieval sources on W0 -> artifacts/{category}/retrieval/.

MF and two-tower epochs are picked by Recall@300 on a <= 20K-user W2 subsample.

Usage: python pipelines/train_retrieval.py [--config configs/default.yaml]
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import scipy.sparse as sp

from onlyfinds.config import Config, config_hash, load_config
from onlyfinds.data.load import Dataset, load, processed_dir
from onlyfinds.evaluation.protocol import build_queries, candidate_recall, subsample
from onlyfinds.retrieval.item_knn import ItemKNN
from onlyfinds.retrieval.mf import MF
from onlyfinds.retrieval.semantic import embed, load_or_embed
from onlyfinds.retrieval.sources import artifacts_dir
from onlyfinds.retrieval.two_tower import TwoTower

SELECT_N = 300
SELECT_USERS = 20_000  # epoch selection on a fixed W2 subsample keeps per-epoch eval cheap


def train_all(cfg: Config, ds: Dataset, out: Path, embed_fn=embed, mf_epochs: int = 20, tt_epochs: int = 10) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    q2 = subsample(build_queries(ds, 2), SELECT_USERS)

    def w2_recall(source) -> float:
        return float(candidate_recall(source.retrieve(q2, SELECT_N)[0], q2, [SELECT_N])[f"recall@{SELECT_N}"].mean())

    log, t0 = {"config_hash": config_hash(cfg), "data_manifest_hash": ds.manifest_hash}, time.time()
    sp.save_npz(out / "knn_sim.npz", ItemKNN.fit(ds, cfg.hist_len).sim)
    log["knn_s"] = round(time.time() - t0, 1)
    t0 = time.time()
    emb = load_or_embed(ds, out, embed_fn)
    log["embed_s"] = round(time.time() - t0, 1)
    t0 = time.time()
    mf, log["mf_epochs"] = MF.train(ds, epochs=mf_epochs, eval_fn=w2_recall)
    mf.save(out / "mf.npz")
    log["mf_s"] = round(time.time() - t0, 1)
    t0 = time.time()
    tt, log["tt_epochs"] = TwoTower.train(ds, emb, cfg.hist_len, epochs=tt_epochs, eval_fn=w2_recall)
    tt.save(out / "tt.pt")
    log["tt_s"] = round(time.time() - t0, 1)
    (out / "train_log.json").write_text(json.dumps(log, indent=2))
    return log


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    ds = load(processed_dir(cfg.category))
    print(f"{cfg.category}: {len(ds.item_ids)} items ({ds.n_vocab} vocab), {len(ds.user_ids)} users, "
          f"{np.sum(ds.inter_win == 0)} W0 rows")
    print(json.dumps(train_all(cfg, ds, artifacts_dir(cfg)), indent=2))
