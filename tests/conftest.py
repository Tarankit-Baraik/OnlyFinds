import pytest

from onlyfinds.config import load_config
from pipelines.build_dataset import run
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
