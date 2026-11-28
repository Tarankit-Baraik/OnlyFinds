"""Item-item kNN on W0: user-length-weighted cosine, top neighbours per item, recency-weighted user scores."""

import numpy as np
import scipy.sparse as sp

from onlyfinds.data.load import Dataset
from onlyfinds.evaluation.protocol import Queries, retrieve_dense

RECENCY_DECAY = 0.9  # weight of the j-th most recent history item is 0.9 ** j


def history_matrix(q: Queries, rows: np.ndarray, n_vocab: int, hist_len: int) -> sp.csr_matrix:
    """[len(rows), n_vocab] recency weights of each query's last hist_len vocab history items."""
    hs = [h[h < n_vocab][-hist_len:] for h in (q.histories[i] for i in rows)]
    indptr = np.concatenate([[0], np.cumsum([len(h) for h in hs])])
    ind = np.concatenate(hs) if hs else np.empty(0, dtype=np.int32)
    val = np.concatenate([RECENCY_DECAY ** np.arange(len(h))[::-1] for h in hs]) if hs else np.empty(0)
    return sp.csr_matrix((val, ind, indptr), shape=(len(rows), n_vocab))


def keep_top(s: sp.csr_matrix, k: int) -> sp.csr_matrix:
    """Keep the k largest entries of each row."""
    rows, cols, vals = [], [], []
    for r in range(s.shape[0]):
        lo, hi = s.indptr[r], s.indptr[r + 1]
        sel = lo + np.argpartition(-s.data[lo:hi], k)[:k] if hi - lo > k else np.arange(lo, hi)
        rows.append(np.full(len(sel), r))
        cols.append(s.indices[sel])
        vals.append(s.data[sel])
    return sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=s.shape)


class ItemKNN:
    name = "knn"

    def __init__(self, sim: sp.csr_matrix, hist_len: int):
        self.sim, self.hist_len = sim.tocsr(), hist_len

    @classmethod
    def fit(cls, ds: Dataset, hist_len: int, n_neighbors: int = 100) -> "ItemKNN":
        v = ds.n_vocab
        m = (ds.inter_win == 0) & (ds.inter_item < v)
        x = sp.csr_matrix((np.ones(m.sum()), (ds.row_user()[m], ds.inter_item[m])), shape=(len(ds.user_ids), v))
        length = np.asarray(x.sum(1)).ravel()
        w = np.divide(1.0, np.log1p(length), out=np.zeros(len(length)), where=length > 0)
        xw = sp.diags(w) @ x
        norm = np.sqrt(np.asarray(xw.multiply(xw).sum(0)).ravel())
        inv = sp.diags(np.divide(1.0, norm, out=np.zeros(v), where=norm > 0))
        s = (inv @ (xw.T @ xw) @ inv).tocsr()
        s.setdiag(0)
        s.eliminate_zeros()
        return cls(keep_top(s, n_neighbors), hist_len)

    def retrieve(self, q: Queries, n: int) -> tuple[np.ndarray, np.ndarray]:
        v = self.sim.shape[0]

        def scores(rows):
            a = (history_matrix(q, rows, v, self.hist_len) @ self.sim).toarray()
            a[a <= 0] = -np.inf  # unreachable items are not candidates
            return a
        return retrieve_dense(q, n, v, scores)
