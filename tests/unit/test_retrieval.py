import numpy as np
import pytest

from onlyfinds.data.load import load
from onlyfinds.evaluation.protocol import build_queries
from onlyfinds.retrieval.merge import merge
from onlyfinds.retrieval.sources import load_sources
from pipelines.train_retrieval import train_all
from scripts.eval_retrieval import evaluate_retrieval


def fake_embed(texts):
    rng = np.random.default_rng(0)
    e = rng.normal(size=(len(texts), 384)).astype(np.float32)
    return e / np.linalg.norm(e, axis=1, keepdims=True)


@pytest.fixture(scope="module")
def trained(toy, toy_cfg, tmp_path_factory):
    ds = load(toy[1])
    art = tmp_path_factory.mktemp("art")
    log = train_all(toy_cfg, ds, art, embed_fn=fake_embed, mf_epochs=2, tt_epochs=1)
    return ds, load_sources(toy_cfg, ds, art), log, art


def test_all_sources_return_valid_lists(trained):
    ds, sources, log, _ = trained
    q = build_queries(ds, 2)
    assert [e["epoch"] for e in log["mf_epochs"]] == [1, 2] and [e["epoch"] for e in log["tt_epochs"]] == [1]
    for name, s in sources.items():
        idx, score = s.retrieve(q, 50)
        assert idx.shape == (len(q.users), 50), name
        assert idx.max() < ds.n_vocab and idx.min() >= -1, name
        assert np.isnan(score[idx < 0]).all() and not np.isnan(score[idx >= 0]).any(), name
        for r, h in zip(idx, q.histories, strict=True):
            assert not np.isin(r[r >= 0], h).any(), name


def test_knn_finds_planted_partner(trained):
    ds, sources, _, _ = trained
    q = build_queries(ds, 2)
    idx, _ = sources["knn"].retrieve(q, 10)
    pos = {a: i for i, a in enumerate(ds.item_ids)}
    partner = np.array([pos.get(f"B0TOY{int(a[5:]) ^ 1:05d}", -1) for a in ds.item_ids])  # toy pairs (i, i ^ 1)
    hits = []
    for r, h in zip(idx, q.histories, strict=True):
        hv = h[h < ds.n_vocab]
        if len(hv) and 0 <= partner[hv[-1]] < ds.n_vocab and partner[hv[-1]] not in h:
            hits.append(partner[hv[-1]] in r)
    assert len(hits) > 10 and np.mean(hits) > 0.5


def test_merge_round_robin_dedupe_and_ranks():
    a = (np.array([[1, 2, 3]]), np.array([[0.9, 0.8, 0.7]]))
    b = (np.array([[2, 4, -1]]), np.array([[5.0, 4.0, np.nan]]))
    c = merge({"a": a, "b": b}, {"a": 2, "b": 2}, n_cand=5)
    assert c.idx.tolist() == [[1, 2, 4, -1, -1]]
    assert np.allclose(np.nan_to_num(c.rank[0, :3], nan=-1), [[0, -1], [1, 0], [-1, 1]])
    assert np.allclose(np.nan_to_num(c.score[0, :3], nan=-1), [[0.9, -1], [0.8, 5.0], [-1, 4.0]])
    assert np.isnan(c.rank[0, 3:]).all()


def test_merge_cap_and_quota_check():
    a = (np.arange(10)[None, :], np.zeros((1, 10)))
    assert merge({"a": a}, {"a": 8}, n_cand=5).idx.tolist() == [[0, 1, 2, 3, 4]]
    with pytest.raises(ValueError, match="quota"):
        merge({"a": a}, {"a": 20}, n_cand=5)


def test_retrieval_report(trained, toy_cfg, tmp_path):
    ds, sources, _, _ = trained
    r = evaluate_retrieval(toy_cfg, ds, sources, out_dir=tmp_path)
    assert (tmp_path / "retrieval_W2.json").exists()
    assert set(r["recall"]) == {"knn", "mf", "tt", "pop", "sem", "union"}
    assert set(r["leave_one_out_union_recall@500"]) == {k for k, v in toy_cfg.quotas.model_dump().items() if v}
