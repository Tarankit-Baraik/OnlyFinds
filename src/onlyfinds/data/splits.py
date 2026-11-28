"""Temporal windows W0..W3 and train-window core flags over processed interactions.

Windows: cutoffs are timestamp quantiles of all filtered interactions; a row with ts equal to a
cutoff belongs to the later window. Core flags use only train windows (W0 for items, W0+W1 for
users) and never drop rows: cold_user / cold_item mark what retrieval training must skip.
"""

from datetime import UTC, datetime
from pathlib import Path

import duckdb

from onlyfinds.config import Config


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    return con


def ms_to_iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).isoformat()


def add_windows(con: duckdb.DuckDBPyConnection, quantiles: tuple[float, float, float]) -> list[int]:
    """Add `win` (0..3) to table s; return cutoffs as Unix ms."""
    cuts = con.execute("SELECT quantile_disc(epoch_ms(ts), ?) FROM s", [list(quantiles)]).fetchone()[0]
    con.execute(
        "CREATE OR REPLACE TABLE s AS SELECT *, CASE WHEN epoch_ms(ts) < $1 THEN 0 WHEN epoch_ms(ts) < $2 THEN 1 "
        "WHEN epoch_ms(ts) < $3 THEN 2 ELSE 3 END::TINYINT AS win FROM s",
        cuts,
    )
    sizes = dict(con.execute("SELECT win, count(*) FROM s GROUP BY 1").fetchall())
    if any(sizes.get(w, 0) == 0 for w in range(4)):
        raise ValueError(f"empty window(s): rows per window {sizes}, cutoffs {cuts}")
    return cuts


def add_core_flags(con: duckdb.DuckDBPyConnection, cfg: Config) -> None:
    """Add cold_user (< min_user_train rows in W0+W1) and cold_item (< min_item_w0 rows in W0) to s."""
    con.execute(
        f"""CREATE OR REPLACE TABLE s AS
        WITH u AS (SELECT user_id FROM s WHERE win <= 1 GROUP BY 1 HAVING count(*) >= {cfg.min_user_train}),
             i AS (SELECT parent_asin FROM s WHERE win = 0 GROUP BY 1 HAVING count(*) >= {cfg.min_item_w0})
        SELECT s.*, u.user_id IS NULL AS cold_user, i.parent_asin IS NULL AS cold_item
        FROM s LEFT JOIN u USING (user_id) LEFT JOIN i USING (parent_asin)"""
    )


def summary(con: duckdb.DuckDBPyConnection, cuts: list[int]) -> dict:
    per_window = con.execute(
        """WITH uw AS (SELECT user_id, win, count(*) n FROM s GROUP BY ALL),
        h AS (SELECT user_id, win, coalesce(sum(n) OVER (PARTITION BY user_id ORDER BY win
              ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) hist FROM uw),
        warm AS (SELECT win, count(*) FILTER (hist >= 3) warm_users FROM h GROUP BY 1)
        SELECT win, count(*) rows, count(DISTINCT user_id) users, count(DISTINCT parent_asin) items,
               any_value(warm_users) warm_users, count(*) FILTER (NOT cold_item) rows_vocab_items
        FROM s JOIN warm USING (win) GROUP BY win ORDER BY win"""
    ).fetchall()
    cols = ["rows", "users", "items", "warm_users", "rows_vocab_items"]
    vocab, core_users = con.execute(
        "SELECT count(DISTINCT parent_asin) FILTER (win = 0 AND NOT cold_item), "
        "count(DISTINCT user_id) FILTER (NOT cold_user) FROM s"
    ).fetchone()
    return {
        "cutoffs_ms": cuts,
        "cutoffs_utc": [ms_to_iso(c) for c in cuts],
        "windows": {f"W{w}": dict(zip(cols, rest, strict=True)) for w, *rest in per_window},
        "vocab_items": vocab,
        "core_users": core_users,
    }


def make_splits(cfg: Config, processed: Path) -> dict:
    """processed/interactions.parquet -> processed/splits.parquet; return window/core summary."""
    con = connect()
    con.execute("CREATE TABLE s AS SELECT * FROM read_parquet(?)", [str(processed / "interactions.parquet")])
    cuts = add_windows(con, cfg.window_quantiles)
    add_core_flags(con, cfg)
    out = (processed / "splits.parquet").as_posix()
    con.execute(f"COPY (SELECT * FROM s ORDER BY ts, user_id, parent_asin) TO '{out}'")
    return summary(con, cuts)
