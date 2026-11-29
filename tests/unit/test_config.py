import pytest
import yaml
from pydantic import ValidationError

from onlyfinds.config import DEFAULT_PATH, load_config


def write(tmp_path, **overrides):
    raw = yaml.safe_load(DEFAULT_PATH.read_text(encoding="utf-8"))
    raw.update(overrides)
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def test_default_config_loads():
    cfg = load_config()
    assert cfg.category == "Video_Games"
    assert cfg.rerank.lambda_ == 0.7
    assert cfg.quotas.tt == 300 and cfg.quotas.knn == 0
    assert cfg.start_date.isoformat() == "2019-01-01"


def test_unknown_key_rejected(tmp_path):
    with pytest.raises(ValidationError, match="typo_key"):
        load_config(write(tmp_path, typo_key=1))


def test_nested_unknown_key_rejected(tmp_path):
    with pytest.raises(ValidationError, match=r"rerank\.extra"):
        load_config(write(tmp_path, rerank={"lambda": 0.7, "cat_cap": 3, "brand_cap": 2,
                                            "novelty_w": 0.05, "dup_cos": 0.95, "extra": 1}))


def test_unordered_quantiles_rejected(tmp_path):
    with pytest.raises(ValidationError, match="window_quantiles"):
        load_config(write(tmp_path, window_quantiles=[0.6, 0.5, 0.9]))


def test_bad_price_band_rejected(tmp_path):
    with pytest.raises(ValidationError, match=r"price_band\.low"):
        load_config(write(tmp_path, price_band={"low": [0.5, 0.2], "mid": [0.3, 0.7], "high": [0.6, 1.0]}))


def test_missing_key_rejected(tmp_path):
    raw = yaml.safe_load(DEFAULT_PATH.read_text(encoding="utf-8"))
    del raw["hist_len"]
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(ValidationError, match="hist_len"):
        load_config(path)


def test_non_mapping_rejected(tmp_path):
    path = tmp_path / "cfg.yaml"
    path.write_text("- a\n- b\n", encoding="utf-8")
    with pytest.raises(ValueError, match="mapping"):
        load_config(path)


def test_electronics_config_loads():
    cfg = load_config("configs/electronics.yaml")
    assert cfg.category == "Electronics" and cfg.user_sample_pct == 100


def test_load_env_file_sets_missing_vars_only(tmp_path, monkeypatch):
    from onlyfinds.config import load_env_file

    env = tmp_path / ".env"
    env.write_text("# comment\nOF_A=one\nOF_B=\"two\"\nOF_C=\n\nnot a pair\n", encoding="utf-8")
    monkeypatch.setenv("OF_A", "already")
    monkeypatch.delenv("OF_B", raising=False)
    monkeypatch.delenv("OF_C", raising=False)
    load_env_file(env)
    import os

    assert os.environ["OF_A"] == "already" and os.environ["OF_B"] == "two" and os.environ["OF_C"] == ""
    load_env_file(tmp_path / "missing.env")  # no file: no error
