import dataclasses

import numpy as np
import pytest

from onlyfinds.evaluation.protocol import Queries, build_queries
from onlyfinds.features.asof import check_past, item_stats, snapshot, user_stats
from onlyfinds.features.build import build_matrix, context
from onlyfinds.features.registry import NAMES
from onlyfinds.retrieval.merge import merge
from onlyfinds.retrieval.sources import ORDER


def test_future_rows_never_change_item_stats(trained):
    ds = trained[0]
    t = ds.window_start(1)
    before = item_stats(snapshot(ds, t), ds)
    # Inject a burst of future interactions (ts >= t) for item 0 with extreme ratings.
    ds2 = dataclasses.replace(
        ds, inter_item=np.concatenate([ds.inter_item, np.zeros(50, np.int32)]),
        inter_ts=np.concatenate([ds.inter_ts, np.full(50, t)]),
        inter_rating=np.concatenate([ds.inter_rating, np.ones(50, np.float32)]),
        inter_win=np.concatenate([ds.inter_win, np.full(50, 1, np.int8)]))
    after = item_stats(snapshot(ds2, t), ds2)
    for k in before:
        assert np.allclose(before[k], after[k], equal_nan=True), k


def test_features_raise_on_future_data(trained):
    ds = trained[0]
    t = ds.window_start(1)
    with pytest.raises(ValueError, match="ts >= t"):
        check_past(np.array([t - 1, t]), t)
    with pytest.raises(ValueError, match="ts >= t"):
        user_stats(np.array([0, 1]), np.array([t - 5, t]), t, ds)


def test_build_matrix_shape_and_train_serve_parity(trained, toy_cfg):
    ds, sources, _, art = trained
    q = build_queries(ds, 2)
    cand = merge({s: sources[s].retrieve(q, 50) for s in ORDER}, {"tt": 30, "pop": 20, "knn": 10}, 60)
    ctx = context(ds, sources["sem"].emb, sources["knn"].sim, toy_cfg.hist_len, q.t_ms)
    x, rq, ri = build_matrix(q, cand, ctx)
    assert x.shape == ((cand.idx >= 0).sum(), len(NAMES)) and x.dtype == np.float32
    assert not np.isnan(x[:, NAMES.index("U_n_all")]).any()
    # Serving path: one user at a time must give the same rows as the batch.
    i = 3
    one = Queries(2, q.t_ms, q.users[i:i + 1], q.histories[i:i + 1], q.hist_ts[i:i + 1], q.positives[i:i + 1])
    cand1 = dataclasses.replace(cand, idx=cand.idx[i:i + 1], rank=cand.rank[i:i + 1], score=cand.score[i:i + 1])
    x1, _, ri1 = build_matrix(one, cand1, ctx)
    assert np.allclose(x1, x[rq == i], equal_nan=True) and (ri1 == ri[rq == i]).all()


def test_context_time_mismatch_raises(trained, toy_cfg):
    ds, sources, _, _ = trained
    q = build_queries(ds, 2)
    cand = merge({s: sources[s].retrieve(q, 20) for s in ORDER}, {"tt": 20}, 20)
    ctx = context(ds, sources["sem"].emb, sources["knn"].sim, toy_cfg.hist_len, ds.window_start(1))
    with pytest.raises(ValueError, match="context"):
        build_matrix(q, cand, ctx)
