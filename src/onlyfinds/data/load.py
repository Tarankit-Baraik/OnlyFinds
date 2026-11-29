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
    item_store: np.ndarray  # int code of store (brand proxy), -1 if unknown
    item_price: np.ndarray  # float USD, NaN if unknown
    item_price_pct: np.ndarray  # price percentile within cat_leaf in [0, 1], NaN if unknown
    user_ids: np.ndarray  # user_id per user code
    user_start: np.ndarray  # CSR offsets into inter_* arrays, len n_users + 1
    inter_item: np.ndarray  # int32 catalog index
    inter_ts: np.ndarray  # int64 Unix ms
    inter_win: np.ndarray  # int8 window 0..3
    inter_rating: np.ndarray  # float32 1..5
    cutoffs_ms: list[int]
    manifest_hash: str
    processed: Path

    def row_user(self) -> np.ndarray:
        """User code of each interaction row."""
        return np.repeat(np.arange(len(self.user_ids)), np.diff(self.user_start))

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
        SELECT (row_number() OVER (ORDER BY NOT vocab, parent_asin) - 1)::INTEGER AS idx, c.*, it.cat_leaf, it.store,
               it.price, CASE WHEN it.price IS NOT NULL THEN percent_rank() OVER (
                   PARTITION BY it.cat_leaf, it.price IS NULL ORDER BY it.price) END AS price_pct
        FROM c LEFT JOIN it USING (parent_asin)"""
    )
    items = con.execute(
        "SELECT parent_asin, vocab, cat_leaf, store, price, price_pct FROM cat ORDER BY idx").fetchnumpy()
    users = con.execute("SELECT DISTINCT user_id FROM s ORDER BY 1").fetchnumpy()["user_id"]
    inter = con.execute(
        """SELECT u.code, cat.idx, epoch_ms(s.ts) AS ts, s.win, s.rating FROM s
        JOIN (SELECT user_id, (row_number() OVER (ORDER BY user_id) - 1)::INTEGER AS code
              FROM (SELECT DISTINCT user_id FROM s)) u USING (user_id)
        JOIN cat USING (parent_asin) ORDER BY u.code, ts, cat.idx"""
    ).fetchnumpy()
    manifest_path = processed / "manifest.json"
    cutoffs = json.loads(manifest_path.read_text())["splits"]["cutoffs_ms"]
    cat_leaf = items["cat_leaf"].tolist()  # masked NULLs become None
    cat_names = sorted({c for c in cat_leaf if c is not None})
    code = {c: i for i, c in enumerate(cat_names)}
    stores = items["store"].tolist()
    store_code = {s: i for i, s in enumerate(sorted({s for s in stores if s is not None}))}
    return Dataset(
        item_ids=np.asarray(items["parent_asin"], dtype=object),
        n_vocab=int(np.sum(items["vocab"])),
        item_cat=np.array([code.get(c, -1) for c in cat_leaf], dtype=np.int32),
        cat_names=cat_names,
        item_store=np.array([store_code.get(s, -1) for s in stores], dtype=np.int32),
        item_price=np.asarray(np.ma.filled(items["price"].astype(float), np.nan)),
        item_price_pct=np.asarray(np.ma.filled(items["price_pct"].astype(float), np.nan)),
        user_ids=np.asarray(users, dtype=object),
        user_start=np.concatenate([[0], np.cumsum(np.bincount(inter["code"], minlength=len(users)))]),
        inter_item=inter["idx"].astype(np.int32),
        inter_ts=inter["ts"].astype(np.int64),
        inter_win=inter["win"].astype(np.int8),
        inter_rating=inter["rating"].astype(np.float32),
        cutoffs_ms=cutoffs,
        manifest_hash=hashlib.sha256(manifest_path.read_bytes()).hexdigest()[:16],
        processed=processed,
    )


def item_texts(ds: Dataset) -> list[str]:
    """Embedding text per catalog index: 'title. features. description[:300]'."""
    con = connect()
    rows = dict(con.execute(
        "SELECT parent_asin, concat_ws('. ', coalesce(title, ''), array_to_string(features, ' '), "
        "left(array_to_string(description, ' '), 300)) FROM read_parquet(?)", [str(ds.processed / "items.parquet")]
    ).fetchall())
    return [rows.get(a, "") for a in ds.item_ids]
