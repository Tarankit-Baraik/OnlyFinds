"""Artifact bundle contract shared by export (pipelines/export_artifacts.py) and serving: layout + verification."""

import hashlib
import json
from pathlib import Path

from onlyfinds.config import Config, config_hash
from onlyfinds.data.provenance import sha256_file
from onlyfinds.features.registry import NAMES

SCHEMA_VERSION = "1"
FEATURE_VERSION = hashlib.sha256(json.dumps(NAMES).encode()).hexdigest()[:12]
PROCESSED = ["splits.parquet", "items.parquet", "manifest.json"]
RETRIEVAL = ["knn_sim.npz", "mf.npz", "tt.pt", "emb.npy", "emb_meta.json"]


def verify(bundle: Path, cfg: Config) -> dict:
    """Abort (raise) unless every bundled file matches the manifest and the bundle fits this code and config."""
    manifest = json.loads((bundle / "manifest.json").read_text())
    problems = [f"{f}: sha256 mismatch" for f, h in manifest["files"].items()
                if not (bundle / f).exists() or sha256_file(bundle / f) != h]
    for key, want in [("schema_version", SCHEMA_VERSION), ("feature_version", FEATURE_VERSION),
                      ("config_hash", config_hash(cfg)), ("category", cfg.category)]:
        if manifest.get(key) != want:
            problems.append(f"{key}: bundle has {manifest.get(key)!r}, runtime expects {want!r}")
    if problems:
        raise RuntimeError(f"artifact bundle {bundle} rejected: " + "; ".join(problems))
    return manifest
