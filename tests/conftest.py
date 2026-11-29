import numpy as np
import pytest

from onlyfinds.config import load_config
from onlyfinds.data.load import load
from onlyfinds.retrieval.sources import load_sources
from pipelines.build_dataset import run
from pipelines.train_retrieval import train_all
from tests.fixtures.make_toy import CATEGORY, make_toy


@pytest.fixture(scope="session")
def toy_cfg():
    return load_config().model_copy(update={"category": CATEGORY})


@pytest.fixture(scope="session")
def toy(tmp_path_factory, toy_cfg):
    """Toy raw data built through the real pipeline: (raw_dir, processed_dir, build_stats, splits_summary)."""
    root = tmp_path_factory.mktemp("toy")
    raw, out = root / "raw", root / "processed"
    make_toy(raw)
    manifest = run(toy_cfg, raw, out)
    return raw, out, manifest["build"], manifest["splits"]


def fake_embed(texts):
    rng = np.random.default_rng(0)
    e = rng.normal(size=(len(texts), 384)).astype(np.float32)
    return e / np.linalg.norm(e, axis=1, keepdims=True)


@pytest.fixture(scope="session")
def trained(toy, toy_cfg, tmp_path_factory):
    """Toy retrieval artifacts: (dataset, sources, train log, artifacts dir)."""
    ds = load(toy[1])
    art = tmp_path_factory.mktemp("art") / "retrieval"
    log = train_all(toy_cfg, ds, art, embed_fn=fake_embed, mf_epochs=2, tt_epochs=1)
    return ds, load_sources(toy_cfg, ds, art), log, art


@pytest.fixture(scope="session")
def toy_bundle(trained, toy_cfg, tmp_path_factory):
    """Exported toy artifact bundle (ranker trained on toy, policy = config defaults)."""
    import yaml

    from pipelines.export_artifacts import export
    from pipelines.train_ranker import run as train_ranker

    ds, _, _, art = trained
    root = tmp_path_factory.mktemp("bundle")
    if not (art.parent / "ranker" / "ranker.pkl").exists():
        train_ranker(toy_cfg, ds, art, out_dir=root / "reports")
    r = toy_cfg.rerank
    policy = root / "policy.yaml"
    policy.write_text(yaml.safe_dump({toy_cfg.category: {"lambda": r.lambda_, "cat_cap": r.cat_cap,
                                                         "brand_cap": r.brand_cap, "novelty_w": r.novelty_w,
                                                         "dup_cos": r.dup_cos}}))
    return export(toy_cfg, ds.processed, art, policy, root / "bundles")
