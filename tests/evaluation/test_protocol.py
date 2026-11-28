import json

import numpy as np
import pytest

from onlyfinds.data.load import load
from onlyfinds.evaluation.baselines import baselines
from onlyfinds.evaluation.protocol import build_queries, claim_test_run, evaluate


@pytest.fixture(scope="module")
def ds(toy):
    return load(toy[1])


def test_catalog_vocab_first(ds, toy):
    assert ds.n_vocab == toy[3]["vocab_items"]
    assert list(ds.item_ids[: ds.n_vocab]) == sorted(ds.item_ids[: ds.n_vocab])


def test_queries_history_before_t_and_positives_in_window(ds):
    q = build_queries(ds, 2)
    assert len(q.users) > 0
    for h, ts, p in zip(q.histories, q.hist_ts, q.positives, strict=True):
        assert len(h) >= 3 and (ts < q.t_ms).all()
        assert len(p) > 0 and (p < ds.n_vocab).all() and not np.isin(p, h).any()


def test_baselines_report_and_sanity(ds, toy_cfg, tmp_path):
    reports = {n: evaluate(n, rec, ds, 2, toy_cfg, out_dir=tmp_path) for n, rec in baselines(ds).items()}
    saved = json.loads((tmp_path / "pop_W2.json").read_text())
    assert saved["provenance"]["config_hash"] and saved["window"] == "W2"
    assert set(saved["segments"]) == {"user_activity", "item_popularity"}
    rec = {n: r["metrics"]["recall@20"]["mean"] for n, r in reports.items()}
    assert rec["pop"] > rec["random"]
    q = build_queries(ds, 2)
    avail = np.array([ds.n_vocab - len(np.unique(h[h < ds.n_vocab])) for h in q.histories])
    for k in toy_cfg.K_eval:  # random recall@K expectation is min(K, avail) / avail, about K / |vocab|
        lo, hi = reports["random"]["metrics"][f"recall@{k}"]["ci95"]
        assert lo <= np.mean(np.minimum(k, avail) / avail) <= hi


def test_history_leak_rejected(ds, toy_cfg, tmp_path):
    def leaky(q, k):
        return np.array([np.resize(h[h < ds.n_vocab][:1], k) for h in q.histories])
    with pytest.raises(ValueError, match="history"):
        evaluate("leaky", leaky, ds, 2, toy_cfg, out_dir=tmp_path)


def test_w3_requires_guard(ds, toy_cfg, tmp_path):
    with pytest.raises(PermissionError):
        evaluate("pop", baselines(ds)["pop"], ds, 3, toy_cfg, out_dir=tmp_path)


def test_test_run_guard(toy_cfg, tmp_path):
    log = tmp_path / "test_runs.json"
    claim_test_run(toy_cfg, ["pop"], force=False, log=log)
    with pytest.raises(PermissionError, match="already evaluated"):
        claim_test_run(toy_cfg, ["pop"], force=False, log=log)
    claim_test_run(toy_cfg, ["pop"], force=True, log=log)
    assert [r["forced"] for r in json.loads(log.read_text())] == [False, True]
