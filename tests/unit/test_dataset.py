import gzip
from datetime import UTC, datetime

import duckdb
import pytest

from onlyfinds.data.splits import add_core_flags, connect
from pipelines.build_dataset import build
from tests.fixtures.make_toy import _write

META = [{"parent_asin": "A1", "title": "t", "main_category": "m", "categories": [], "store": "s", "price": "None",
         "description": [], "features": [], "average_rating": 4.5, "rating_number": 3, "bought_together": None}]


def review(user="U1", item="A1", ts=1640995200123, rating=5.0):
    return {"user_id": user, "parent_asin": item, "asin": item, "rating": rating, "timestamp": ts,
            "verified_purchase": True, "title": "x", "text": "y", "helpful_vote": 9}


def build_rows(tmp_path, cfg, reviews):
    raw, out = tmp_path / "raw", tmp_path / "out"
    raw.mkdir()
    _write(raw / f"{cfg.category}.jsonl.gz", reviews)
    _write(raw / f"meta_{cfg.category}.jsonl.gz", META)
    build(cfg, raw, out)
    return duckdb.execute(f"SELECT * FROM '{(out / 'interactions.parquet').as_posix()}' ORDER BY ts").fetchall()


def test_ms_to_utc(tmp_path, toy_cfg):
    rows = build_rows(tmp_path, toy_cfg, [review()])
    assert rows[0][3] == datetime(2022, 1, 1, 0, 0, 0, 123000, tzinfo=UTC)


def test_dedupe_keeps_earliest_and_filters_start_date(tmp_path, toy_cfg):
    rows = build_rows(tmp_path, toy_cfg, [
        review(ts=1640995300000, rating=1.0),
        review(ts=1640995200000, rating=4.0),
        review(item="A2", ts=946684800000),  # 2000-01-01, before start_date
    ])
    assert [(r[1], r[2]) for r in rows] == [("A1", 4.0)]


@pytest.mark.parametrize("bad, match", [
    (review(rating=7.0), "rating outside"),
    (review(ts=1640995200), "timestamp range"),  # seconds, not ms
    (review(user=None), "null"),
])
def test_validation_rejects(tmp_path, toy_cfg, bad, match):
    with pytest.raises(ValueError, match=match):
        build_rows(tmp_path, toy_cfg, [review(user="U2"), bad])


def test_leaky_columns_dropped(toy):
    _, out, _, _ = toy
    cols = lambda name: [c[0] for c in duckdb.execute(f"DESCRIBE SELECT * FROM '{(out / name).as_posix()}'").fetchall()]  # noqa: E731
    assert cols("interactions.parquet") == ["user_id", "parent_asin", "rating", "ts", "verified_purchase"]
    assert set(cols("items.parquet")) == {"parent_asin", "title", "main_category", "categories", "store", "price",
                                          "description", "features", "cat_path", "cat_leaf"}


def test_toy_cat_leaf_level(toy):
    _, _, stats, _ = toy
    assert stats["cat_leaf_source"] == "categories[3]" and stats["distinct_cat_leaf"] == 18


def splits(out):
    con = connect()
    con.execute(f"CREATE TABLE s AS SELECT * FROM '{(out / 'splits.parquet').as_posix()}'")
    return con


def test_windows_strictly_ordered(toy):
    _, out, _, summary = toy
    con = splits(out)
    bounds = con.execute("SELECT win, min(epoch_ms(ts)), max(epoch_ms(ts)) FROM s GROUP BY 1 ORDER BY 1").fetchall()
    assert [b[0] for b in bounds] == [0, 1, 2, 3]
    for (_, _, hi), (_, lo, _), cut in zip(bounds[:-1], bounds[1:], summary["cutoffs_ms"], strict=True):
        assert hi < cut <= lo


def test_no_pair_in_two_windows(toy):
    con = splits(toy[1])
    assert con.execute("SELECT count(*) FROM (SELECT user_id, parent_asin FROM s GROUP BY ALL "
                       "HAVING count(DISTINCT win) > 1)").fetchone()[0] == 0


def test_core_flags_use_train_windows_only(toy, toy_cfg):
    con = splits(toy[1])
    before = con.execute("SELECT user_id, parent_asin, cold_user, cold_item FROM s ORDER BY ALL").fetchall()
    user, item = con.execute("SELECT user_id, parent_asin FROM s WHERE cold_user AND cold_item LIMIT 1").fetchone()
    con.execute("CREATE OR REPLACE TABLE s AS SELECT * EXCLUDE (cold_user, cold_item) FROM s")
    for k in range(20):  # flood test windows with the cold user and cold item
        con.execute("INSERT INTO s SELECT ?, ?, 5.0, now(), true, ?", [user, f"NEW{k}", 2 + k % 2])
        con.execute("INSERT INTO s SELECT ?, ?, 5.0, now(), true, ?", [f"NEWU{k}", item, 2 + k % 2])
    add_core_flags(con, toy_cfg)
    after = con.execute("SELECT user_id, parent_asin, cold_user, cold_item FROM s WHERE "
                        "NOT starts_with(parent_asin, 'NEW') AND NOT starts_with(user_id, 'NEWU') "
                        "ORDER BY ALL").fetchall()
    assert after == before


def test_user_sample_keeps_full_histories(tmp_path, toy, toy_cfg):
    raw, out, _, _ = toy
    half = tmp_path / "half"
    build(toy_cfg.model_copy(update={"user_sample_pct": 50}), raw, half)
    def counts(d):
        return dict(duckdb.execute(f"SELECT user_id, count(*) FROM '{(d / 'interactions.parquet').as_posix()}' "
                                   "GROUP BY 1").fetchall())

    full, part = counts(out), counts(half)
    assert 0.3 < len(part) / len(full) < 0.7
    assert all(full[u] == n for u, n in part.items())


def test_five_core_csv_source(tmp_path, toy_cfg):
    cfg = toy_cfg.model_copy(update={"source": "5core"})
    raw, out = tmp_path / "raw", tmp_path / "out"
    raw.mkdir()
    csv = b"user_id,parent_asin,rating,timestamp\nU1,A1,5.0,1640995200123\nU1,A1,2.0,1640995300000\n"
    (raw / f"{cfg.category}.5core.csv.gz").write_bytes(gzip.compress(csv))
    _write(raw / f"meta_{cfg.category}.jsonl.gz", META)
    build(cfg, raw, out)
    rows = duckdb.execute(f"SELECT * FROM '{(out / 'interactions.parquet').as_posix()}'").fetchall()
    assert rows == [("U1", "A1", 5.0, datetime(2022, 1, 1, 0, 0, 0, 123000, tzinfo=UTC), None)]
