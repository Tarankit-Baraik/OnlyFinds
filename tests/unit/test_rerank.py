import numpy as np

from onlyfinds.reranking.mmr import Policy, rerank

EMB = np.eye(6)
EMB[1] = EMB[0]  # item 1 duplicates item 0
CAT = np.array([0, 0, 0, 1, 1, 2])
BRAND = np.array([0, 1, 2, 3, 4, 5])
NOV = np.zeros(6)
REL = np.array([6.0, 5.0, 4.0, 3.0, 2.0, 1.0])
ITEMS = np.arange(6)


def test_pure_relevance_order_without_constraints():
    p = Policy(lam=1.0, cat_cap=10, brand_cap=10, novelty_w=0.0, dup_cos=1.01)
    sel, _ = rerank(ITEMS, REL, EMB, CAT, BRAND, NOV, 6, p)
    assert sel.tolist() == [0, 1, 2, 3, 4, 5]


def test_near_duplicate_dropped_and_traced():
    p = Policy(lam=1.0, cat_cap=10, brand_cap=10, novelty_w=0.0, dup_cos=0.95)
    sel, trace = rerank(ITEMS, REL, EMB, CAT, BRAND, NOV, 6, p)
    assert 1 not in sel.tolist()
    assert {"item": 1, "dropped": "near_duplicate", "of": 0, "cos": 1.0} in trace


def test_category_cap_and_relaxation():
    p = Policy(lam=1.0, cat_cap=1, brand_cap=10, novelty_w=0.0, dup_cos=1.01)
    sel, trace = rerank(ITEMS, REL, EMB, CAT, BRAND, NOV, 3, p)
    assert sel.tolist() == [0, 3, 5]  # one per category
    sel, trace = rerank(ITEMS, REL, EMB, CAT, BRAND, NOV, 5, p)
    assert sel.tolist()[:3] == [0, 3, 5] and all(t["cap_relaxed"] for t in trace[3:5])


def test_mmr_penalizes_similarity_and_novelty_boost_is_bounded():
    emb = np.array([[1.0, 0.0], [0.9, np.sqrt(1 - 0.81)], [0.0, 1.0]])
    p = Policy(lam=0.5, cat_cap=10, brand_cap=10, novelty_w=0.05, dup_cos=1.01)
    rel, nov = np.array([3.0, 2.9, 2.0]), np.array([0.0, 0.0, 9.0])
    sel, trace = rerank(np.arange(3), rel, emb, np.zeros(3, int), np.arange(3), nov, 3, p)
    assert sel.tolist()[:2] == [0, 2]  # dissimilar item jumps ahead of the near-copy
    assert max(t["novelty_boost"] for t in trace if "novelty_boost" in t) <= 0.05
