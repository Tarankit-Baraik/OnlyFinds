import numpy as np

from onlyfinds.ranking.ranker import order_candidates
from pipelines.train_ranker import run


def test_order_candidates_by_score_ties_keep_union_order():
    cand = np.array([[5, 6, 7], [8, 9, -1]])
    rq, ri = np.array([0, 0, 0, 1, 1]), np.array([5, 6, 7, 8, 9])
    out = order_candidates(cand, rq, ri, np.array([0.1, 0.9, 0.1, 0.0, 0.5]), 3)
    assert out.tolist() == [[6, 5, 7], [9, 8, -1]]


def test_ranker_pipeline_on_toy(trained, toy_cfg, tmp_path):
    ds, _, _, art = trained
    r = run(toy_cfg, ds, art, out_dir=tmp_path)
    assert set(r["ndcg@20"]) == {"union_order", "ranker_logistic", "ranker_lgbm_binary", "ranker_lambdarank"}
    assert {"all", "-U", "-I", "-UI_src", "-UI_sim", "-UI_match"} == set(r["ablations_ndcg@20_val"])
    assert (art.parent / "ranker" / "ranker.pkl").exists() and (tmp_path / "ranker_W2.json").exists()
    assert r["train"]["positive_rate"] > 0


def test_rerank_sweep_on_toy(trained, toy_cfg, tmp_path):
    from scripts.eval_rerank import run as rerank_run

    ds, _, _, art = trained
    if not (art.parent / "ranker" / "ranker.pkl").exists():
        run(toy_cfg, ds, art, out_dir=tmp_path)
    policy = tmp_path / "policy.yaml"
    r = rerank_run(toy_cfg, ds, art, out_dir=tmp_path, policy_path=policy)
    assert len(r["sweep"]) == 18 and "Toy" in policy.read_text()
    assert (tmp_path / "rerank_policy_W2.json").exists()


def test_ranked_candidates_same_for_any_chunk_size(trained, toy_cfg, tmp_path, monkeypatch):
    from onlyfinds.evaluation.protocol import build_queries
    from onlyfinds.ranking import pipeline

    ds, _, _, art = trained
    if not (art.parent / "ranker" / "ranker.pkl").exists():
        run(toy_cfg, ds, art, out_dir=tmp_path)
    q = build_queries(ds, 2)
    whole = pipeline.ranked_candidates(toy_cfg, ds, q, art)
    sizes, featurize = [], pipeline.featurize
    monkeypatch.setattr(pipeline, "CHUNK", 2)
    monkeypatch.setattr(pipeline, "featurize", lambda qc, *a: sizes.append(len(qc.users)) or featurize(qc, *a))
    chunked = pipeline.ranked_candidates(toy_cfg, ds, q, art)
    assert len(q.users) > 2 and max(sizes) <= 2  # never featurizes every query at once
    assert len(chunked) == len(whole) == len(q.users)
    for (items, scores), (items2, scores2) in zip(whole, chunked, strict=True):
        np.testing.assert_array_equal(items, items2)
        np.testing.assert_allclose(scores, scores2, rtol=1e-5)


def test_logistic_numpy_predict_matches_sklearn():
    from onlyfinds.ranking.ranker import Ranker

    rng = np.random.default_rng(0)
    x = rng.normal(size=(400, 6))
    x[rng.random(x.shape) < 0.2] = np.nan
    x[:, 5] = np.nan  # an all-missing column (kept as zeros by the imputer)
    y = (np.nan_to_num(x[:, 0]) + rng.normal(size=400) > 0).astype(float)
    rq = np.repeat(np.arange(40), 10)
    r = Ranker.fit("logistic", x, y, rq, x, y, rq)
    assert np.allclose(r.predict(x), r.model.predict_proba(x)[:, 1])
