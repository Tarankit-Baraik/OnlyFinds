"""Load trained retrieval sources from artifacts/{category}/retrieval/ (written by pipelines/train_retrieval.py)."""

from pathlib import Path

import numpy as np
import scipy.sparse as sp

from onlyfinds.config import Config
from onlyfinds.data.load import Dataset
from onlyfinds.evaluation.baselines import PopSource
from onlyfinds.retrieval.item_knn import ItemKNN
from onlyfinds.retrieval.mf import MF
from onlyfinds.retrieval.semantic import Semantic, load_or_embed
from onlyfinds.retrieval.two_tower import TwoTower

ORDER = ["knn", "mf", "tt", "pop", "sem"]


def artifacts_dir(cfg: Config) -> Path:
    return Path("artifacts") / cfg.category / "retrieval"


def load_sources(cfg: Config, ds: Dataset, art: Path | None = None, emb: np.ndarray | None = None) -> dict:
    """All sources in ORDER, ranking vocab items only (the evaluation setting)."""
    art = art or artifacts_dir(cfg)
    emb = load_or_embed(ds, art) if emb is None else emb
    return {
        "knn": ItemKNN(sp.load_npz(art / "knn_sim.npz"), cfg.hist_len),
        "mf": MF.load(art / "mf.npz", ds),
        "tt": TwoTower.load(art / "tt.pt", ds, emb, cfg.hist_len),
        "pop": PopSource(ds),
        "sem": Semantic(emb, cfg.hist_len, ds.n_vocab),
    }
