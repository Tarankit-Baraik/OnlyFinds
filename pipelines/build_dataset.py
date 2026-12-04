"""Raw jsonl.gz -> data/processed/{category}/{interactions,items,splits}.parquet + manifest.json.

Usage: python pipelines/build_dataset.py [--config configs/default.yaml] [--raw data/raw] [--out DIR]
"""

import argparse
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from onlyfinds.config import SEED, Config, config_hash, load_config
from onlyfinds.data.load import processed_dir
from onlyfinds.data.provenance import git_commit, sha256_file
from onlyfinds.data.sample import keep_user_sql
from onlyfinds.data.splits import connect, make_splits

# Dropped on purpose: review title/text/images/helpful_vote; meta average_rating, rating_number,
# bought_together (future-snapshot leakage), images, videos, details.
REVIEW_COLS = {"user_id": "VARCHAR", "parent_asin": "VARCHAR", "rating": "DOUBLE", "timestamp": "BIGINT",
               "verified_purchase": "BOOLEAN"}
META_COLS = {"parent_asin": "VARCHAR", "title": "VARCHAR", "main_category": "VARCHAR", "categories": "VARCHAR[]",
             "store": "VARCHAR", "price": "VARCHAR", "description": "VARCHAR[]", "features": "VARCHAR[]"}
EARLIEST_SANE = datetime(1995, 1, 1, tzinfo=UTC)


def raw_files(cfg: Config, raw_dir: Path) -> tuple[Path, Path]:
    reviews = f"{cfg.category}.5core.csv.gz" if cfg.source == "5core" else f"{cfg.category}.jsonl.gz"
    return raw_dir / reviews, raw_dir / f"meta_{cfg.category}.jsonl.gz"


def reviews_sql(cfg: Config, raw_dir: Path) -> str:
    path = raw_files(cfg, raw_dir)[0]
    if cfg.source == "5core":  # benchmark CSV has user_id, parent_asin, rating, timestamp only
        cols = "{'user_id': 'VARCHAR', 'parent_asin': 'VARCHAR', 'rating': 'DOUBLE', 'timestamp': 'BIGINT'}"
        return (f"(SELECT *, NULL::BOOLEAN AS verified_purchase FROM "
                f"read_csv('{path.as_posix()}', header = true, columns = {cols}))")
    return read_json(path, REVIEW_COLS)


def read_json(path: Path, cols: dict[str, str]) -> str:
    spec = ", ".join(f"'{k}': '{v}'" for k, v in cols.items())
    return f"read_json('{path.as_posix()}', format='newline_delimited', columns={{{spec}}})"


def validate_raw(con) -> dict:
    n, nulls, rmin, rmax, tmin, tmax = con.execute(
        """SELECT count(*), count(*) FILTER (user_id IS NULL OR parent_asin IS NULL OR ts IS NULL OR rating IS NULL),
                  min(rating), max(rating), min(ts), max(ts) FROM raw"""
    ).fetchone()
    errors = []
    if n == 0:
        errors.append("no review rows")
    if nulls:
        errors.append(f"{nulls} rows with null user_id/parent_asin/timestamp/rating")
    if n and not (1 <= rmin and rmax <= 5):
        errors.append(f"rating outside [1, 5]: min={rmin} max={rmax}")
    if n and not (EARLIEST_SANE <= tmin and tmax <= datetime.now(UTC) + timedelta(days=1)):
        errors.append(f"timestamp range not sane (expect Unix ms): min={tmin} max={tmax}")
    if errors:
        raise ValueError("raw review validation failed: " + "; ".join(errors))
    return {"raw_rows": n, "raw_ts_min": str(tmin), "raw_ts_max": str(tmax)}


def build(cfg: Config, raw_dir: Path, out_dir: Path) -> dict:
    """Write interactions.parquet and items.parquet to out_dir; return build stats."""
    out_dir.mkdir(parents=True, exist_ok=True)
    con = connect()
    con.execute(
        "CREATE TABLE raw AS SELECT user_id, parent_asin, rating, epoch_ms(timestamp)::TIMESTAMPTZ AS ts, "
        f"verified_purchase FROM {reviews_sql(cfg, raw_dir)}"
    )
    stats = validate_raw(con)

    # Hash sample keeps or drops whole users, so sampled histories stay complete.
    sample = "" if cfg.user_sample_pct >= 100 else f"AND {keep_user_sql('user_id', cfg.user_sample_pct)}"
    con.execute(
        f"""CREATE TABLE inter AS SELECT * FROM raw WHERE ts >= '{cfg.start_date.isoformat()}'::TIMESTAMPTZ {sample}
        QUALIFY row_number() OVER (PARTITION BY user_id, parent_asin ORDER BY ts, rating, verified_purchase) = 1"""
    )
    stats["rows_after_start_date_sample"] = con.execute(
        f"SELECT count(*) FROM raw WHERE ts >= '{cfg.start_date.isoformat()}'::TIMESTAMPTZ {sample}").fetchone()[0]
    n, pairs, users, items = con.execute(
        "SELECT count(*), count(DISTINCT (user_id, parent_asin)), count(DISTINCT user_id), "
        "count(DISTINCT parent_asin) FROM inter").fetchone()
    if n != pairs:
        raise ValueError(f"(user_id, parent_asin) not unique after dedupe: {n} rows, {pairs} pairs")
    if n == 0:
        raise ValueError(f"no interactions on/after start_date {cfg.start_date}")
    stats |= {"rows": n, "users": users, "items": items}

    con.execute(f"CREATE TABLE meta AS SELECT * FROM {read_json(raw_files(cfg, raw_dir)[1], META_COLS)}")
    con.execute(
        """CREATE TABLE items0 AS SELECT parent_asin, title, main_category, categories, store,
        try_cast(price AS DOUBLE) AS price, description, features FROM meta
        WHERE parent_asin IN (SELECT parent_asin FROM inter)
        QUALIFY row_number() OVER (PARTITION BY parent_asin ORDER BY title NULLS LAST) = 1"""
    )
    # cat_leaf = first categories level with 10-200 distinct values; main_category if none qualifies.
    levels = con.execute("SELECT l, count(DISTINCT categories[l]) FROM items0, range(1, 10) t(l) "
                     "WHERE len(categories) >= l GROUP BY l ORDER BY l").fetchall()
    level = next((lvl for lvl, k in levels if 10 <= k <= 200), None)
    con.execute(
        f"""CREATE TABLE items AS SELECT *, nullif(array_to_string(categories, ' > '), '') AS cat_path,
        {f'categories[{level}]' if level else 'main_category'} AS cat_leaf FROM items0"""
    )
    stats |= dict(zip(
        ["meta_rows", "meta_duplicate_asins", "items_with_meta", "items_missing_title", "items_with_price",
         "items_with_cat_leaf", "distinct_cat_leaf"],
        con.execute("""SELECT (SELECT count(*) FROM meta), (SELECT count(*) - count(DISTINCT parent_asin) FROM meta),
                   count(*), count(*) FILTER (coalesce(title, '') = ''), count(price),
                   count(cat_leaf), count(DISTINCT cat_leaf) FROM items""").fetchone(),
        strict=True,
    ))
    stats["items_missing_meta"] = items - stats["items_with_meta"]
    stats["cat_leaf_source"] = f"categories[{level}]" if level else "main_category"
    stats["category_levels_distinct"] = dict(levels)

    inter_path, items_path = (out_dir / "interactions.parquet").as_posix(), (out_dir / "items.parquet").as_posix()
    con.execute(f"COPY (SELECT * FROM inter ORDER BY ts, user_id, parent_asin) TO '{inter_path}'")
    con.execute(f"COPY (SELECT * FROM items ORDER BY parent_asin) TO '{items_path}'")
    return stats


def schema_hash(path: Path) -> str:
    con = connect()
    schema = con.execute("SELECT name, type FROM parquet_schema(?) ORDER BY name", [str(path)]).fetchall()
    return hashlib.sha256(json.dumps(schema).encode()).hexdigest()[:16]


def run(cfg: Config, raw: Path, out: Path) -> dict:
    """Full pipeline: build, splits, manifest.json. Returns the manifest."""
    (out / "manifest.json").unlink(missing_ok=True)  # interrupted build: no stale manifest over new data
    build_stats = build(cfg, raw, out)
    splits = make_splits(cfg, out)
    files = [*raw_files(cfg, raw),
             *(out / f"{n}.parquet" for n in ("interactions", "items", "splits"))]
    manifest = {
        "category": cfg.category,
        "config_hash": config_hash(cfg),
        "seed": SEED,
        "git_commit": git_commit(),
        "schema_hash": {n: schema_hash(out / f"{n}.parquet") for n in ("interactions", "items", "splits")},
        "checksums": {f.name: sha256_file(f) for f in files},
        "build": build_stats,
        "splits": splits,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    ap.add_argument("--raw", type=Path, default=Path("data/raw"))
    ap.add_argument("--out", type=Path, help="default: data/processed/{category}")
    a = ap.parse_args()
    cfg = load_config(a.config)
    manifest = run(cfg, a.raw, a.out or processed_dir(cfg.category))
    build_stats = manifest["build"]
    print(json.dumps({k: manifest[k] for k in ("category", "config_hash", "splits")}, indent=2))
    print(json.dumps({k: build_stats[k] for k in ("rows", "users", "items", "items_missing_meta",
                                                  "items_missing_title", "cat_leaf_source")}))


if __name__ == "__main__":
    main()
