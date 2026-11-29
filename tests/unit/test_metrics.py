import numpy as np
import pytest

from onlyfinds.evaluation.metrics import beyond_accuracy, entropy_bits, gini, ild, ranking_metrics, topk


def m(rel, n_pos, k):
    return {name: v[0] for name, v in ranking_metrics(np.array([rel], bool), np.array([n_pos]), [k]).items()}


def test_hand_computed_case_a():
    r = m([1, 0, 1, 0], 3, 4)
    assert r["recall@4"] == pytest.approx(2 / 3)
    assert r["precision@4"] == pytest.approx(0.5)
    assert r["ndcg@4"] == pytest.approx(1.5 / (1 + 1 / np.log2(3) + 0.5))
    assert r["map@4"] == pytest.approx((1 + 2 / 3) / 3)
    assert r["hitrate@4"] == 1 and r["mrr"] == 1


def test_hand_computed_case_b():
    r = m([0, 0, 1], 1, 3)
    assert r["recall@3"] == 1 and r["precision@3"] == pytest.approx(1 / 3)
    assert r["ndcg@3"] == pytest.approx(0.5)
    assert r["map@3"] == pytest.approx(1 / 3)
    assert r["mrr"] == pytest.approx(1 / 3)


def test_ideal_dcg_capped_at_k():
    r = m([1, 1], 5, 2)  # more positives than K: perfect list scores 1
    assert r["ndcg@2"] == pytest.approx(1) and r["map@2"] == pytest.approx(1) and r["recall@2"] == pytest.approx(0.4)


def test_empty_positives_nan():
    r = m([0, 0], 0, 2)
    assert np.isnan(r["recall@2"]) and np.isnan(r["ndcg@2"]) and np.isnan(r["map@2"])
    assert r["hitrate@2"] == 0 and r["mrr"] == 0


def test_k_larger_than_rec_list():
    scores = np.array([[-np.inf, 3.0, -np.inf]])
    recs = topk(scores, 3)
    assert recs.tolist() == [[1, -1, -1]]
    r = m([True, False, False], 1, 3)
    assert r["precision@3"] == pytest.approx(1 / 3) and r["recall@3"] == 1


def test_topk_ties_go_to_lower_index():
    assert topk(np.array([[1.0, 2.0, 2.0, 0.0]]), 4).tolist() == [[1, 2, 0, 3]]
    assert topk(np.array([[1.0, 2.0]]), 4).tolist() == [[1, 0, -1, -1]]


def test_gini_entropy_ild():
    assert gini(np.array([5, 5, 5, 5])) == pytest.approx(0)
    assert gini(np.array([0, 0, 0, 8])) == pytest.approx(3 / 4)
    assert entropy_bits(np.array([0, 1, 0, 1, -1])) == pytest.approx(1)
    emb = np.eye(3)
    assert ild(np.array([[0, 1, 2]]), emb) == pytest.approx(1)
    assert ild(np.array([[0, 0, -1]]), emb) == pytest.approx(0)


def test_beyond_accuracy():
    recs = np.array([[0, 1], [0, -1]])
    out = beyond_accuracy(recs, [2], n_vocab=4, pop_share=np.array([0.5, 0.25, 0.125, 0.125]),
                          item_cat=np.array([0, 1, 0, 0]))
    assert out["coverage@2"] == 0.5
    assert out["novelty@2"] == pytest.approx((1 + 2 + 1) / 3)
    assert out["cat_entropy@2"] == pytest.approx(0.5)


def test_topk_partition_path_matches_full_sort():
    rng = np.random.default_rng(1)
    scores = rng.integers(0, 5, size=(20, 300)).astype(np.float32)  # heavy ties
    scores[:, ::7] = -np.inf
    full = np.argsort(-scores, axis=1, kind="stable")[:, :10]
    assert (topk(scores, 10) == np.where(np.isneginf(np.take_along_axis(scores, full, 1)), -1, full)).all()
