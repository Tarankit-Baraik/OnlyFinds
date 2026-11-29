"""Bundle everything serving needs into artifacts/{category}/{version}/ with a hash manifest.

Contents: processed/ (splits, items, data manifest), retrieval/ (knn, mf, tt, emb), ranker.pkl, policy.yaml,
encoder/ (MiniLM, for preference text).
Serving reads only this bundle (no dataset servers, no training dirs). LATEST names the newest version.
Usage: python pipelines/export_artifacts.py [--config configs/default.yaml]
"""

import argparse
import json
import shutil
from pathlib import Path

import yaml

from onlyfinds.bundle import FEATURE_VERSION, PROCESSED, RETRIEVAL, SCHEMA_VERSION, verify
from onlyfinds.config import Config, config_hash, load_config
from onlyfinds.data.load import processed_dir
from onlyfinds.data.provenance import git_commit, sha256_file
from onlyfinds.retrieval.semantic import MODEL
from onlyfinds.retrieval.sources import artifacts_dir


def export(cfg: Config, processed: Path, art: Path, policy_path: Path, out_root: Path, encoder: bool = False) -> Path:
    policy = (yaml.safe_load(policy_path.read_text()) or {}).get(cfg.category) if policy_path.exists() else None
    if policy is None:
        raise ValueError(f"no re-rank policy for {cfg.category} in {policy_path}; run scripts/eval_rerank.py first")
    data_hash = sha256_file(processed / "manifest.json")[:12]
    version = f"{config_hash(cfg)[:8]}-{data_hash[:8]}"
    out = out_root / version
    if out.exists():
        shutil.rmtree(out)
    (out / "processed").mkdir(parents=True)
    (out / "retrieval").mkdir()
    for f in PROCESSED:
        shutil.copy2(processed / f, out / "processed" / f)
    for f in RETRIEVAL:
        shutil.copy2(art / f, out / "retrieval" / f)
    shutil.copy2(art.parent / "ranker" / "ranker.pkl", out / "ranker.pkl")
    (out / "policy.yaml").write_text(yaml.safe_dump(policy, sort_keys=True))
    if encoder:  # preference text is encoded at serving time; bundle the model so runtime stays offline
        from sentence_transformers import SentenceTransformer

        SentenceTransformer(MODEL, device="cpu").save(str(out / "encoder"))
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    manifest = {
        "version": version,
        "category": cfg.category,
        "config_hash": config_hash(cfg),
        "schema_version": SCHEMA_VERSION,
        "feature_version": FEATURE_VERSION,
        "git_commit": git_commit(),
        "files": {f: sha256_file(out / f) for f in files},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (out_root / "LATEST").write_text(version)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    art = artifacts_dir(cfg)
    path = export(cfg, processed_dir(cfg.category), art, Path("configs/policy.yaml"), art.parent / "bundles",
                  encoder=True)
    print(path, verify(path, cfg)["version"])
