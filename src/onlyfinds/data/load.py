"""Load processed splits into integer-indexed numpy arrays.

Catalog index: vocab items (W0, not cold) come first as [0, n_vocab), sorted by parent_asin; cold items follow.
Interactions are sorted by (user, ts) with CSR offsets per user, so a user's history before t is a prefix.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from onlyfinds.data.splits import connect


@dataclass(frozen=True)
class Dataset:
    item_ids: np.ndarray  # parent_asin per catalog index
    n_vocab: int
    item_cat: np.ndarray  # int code of cat_leaf per catalog index, -1 if unknown
    cat_names: list[str]
    user_ids: np.ndarray  # user_id per user code
    user_start: np.ndarray  # CSR offsets into inter_* arrays, len n_users + 1
    inter_item: np.ndarray  # int32 catalog index
    inter_ts: np.ndarray  # int64 Unix ms
    inter_win: np.ndarray  # int8 window 0..3
    cutoffs_ms: list[int]
    manifest_hash: str

    def window_start(self, window: int) -> int:
        return int(self.inter_ts.min()) if window == 0 else self.cutoffs_ms[window - 1]

    def w0_pop_share(self) -> np.ndarray:
        """Share of W0 interactions per vocab item."""
        counts = np.bincount(self.inter_item[self.inter_win == 0], minlength=len(self.item_ids))[: self.n_vocab]
        return counts / counts.sum()


def processed_dir(category: str) -> Path:
    return Path("data/processed") / category


def load(processed: str | Path) -> Dataset:
    processed = Path(processed)
    con = connect()
    con.execute("CREATE TABLE s AS SELECT * FROM read_parquet(?)", [str(processed / "splits.parquet")])
    con.execute("CREATE TABLE it AS SELECT * FROM read_parquet(?)", [str(processed / "items.parquet")])
    con.execute(
        """CREATE TABLE cat AS
        WITH c AS (SELECT parent_asin, bool_or(win = 0 AND NOT cold_item) AS vocab FROM s GROUP BY 1)
        SELECT (row_number() OVER (ORDER BY NOT vocab, parent_asin) - 1)::INTEGER AS idx, c.*, it.cat_leaf
        FROM c LEFT JOIN it USING (parent_asin)"""
    )
    items = con.execute("SELECT parent_asin, vocab, cat_leaf FROM cat ORDER BY idx").fetchnumpy()
    users = con.execute("SELECT DISTINCT user_id FROM s ORDER BY 1").fetchnumpy()["user_id"]
    inter = con.execute(
        """SELECT u.code, cat.idx, epoch_ms(s.ts) AS ts, s.win FROM s
        JOIN (SELECT user_id, (row_number() OVER (ORDER BY user_id) - 1)::INTEGER AS code
              FROM (SELECT DISTINCT user_id FROM s)) u USING (user_id)
        JOIN cat USING (parent_asin) ORDER BY u.code, ts, cat.idx"""
    ).fetchnumpy()
    manifest_path = processed / "manifest.json"
    cutoffs = json.loads(manifest_path.read_text())["splits"]["cutoffs_ms"]
    cat_leaf = items["cat_leaf"].tolist()  # masked NULLs become None
    cat_names = sorted({c for c in cat_leaf if c is not None})
    code = {c: i for i, c in enumerate(cat_names)}
    return Dataset(
        item_ids=np.asarray(items["parent_asin"], dtype=object),
        n_vocab=int(np.sum(items["vocab"])),
        item_cat=np.array([code.get(c, -1) for c in cat_leaf], dtype=np.int32),
        cat_names=cat_names,
        user_ids=np.asarray(users, dtype=object),
        user_start=np.concatenate([[0], np.cumsum(np.bincount(inter["code"], minlength=len(users)))]),
        inter_item=inter["idx"].astype(np.int32),
        inter_ts=inter["ts"].astype(np.int64),
        inter_win=inter["win"].astype(np.int8),
        cutoffs_ms=cutoffs,
        manifest_hash=hashlib.sha256(manifest_path.read_bytes()).hexdigest()[:16],
    )
