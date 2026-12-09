"""Product photo URLs for display: artifacts/{category}/images.json ({parent_asin: url}) and the demo fixtures.

Images were dropped from the model data (docs/data_dictionary.md); they never reach features, ranking or the
verified bundle. The URLs come from the raw Amazon Reviews 2023 meta (`images`, MAIN variant first, "large" size)
and point at Amazon's image CDN: the browser loads them directly, nothing is copied into this repo.
Usage: python scripts/export_images.py [--config configs/default.yaml]
"""

import argparse
import json
from pathlib import Path

import duckdb

from onlyfinds.api.app import bundle_path
from onlyfinds.config import load_config

DEMO = Path("apps/web/public/demo")


def image_map(meta: Path, items: Path) -> dict[str, str]:
    cols = "{'parent_asin': 'VARCHAR', 'images': 'STRUCT(large VARCHAR, variant VARCHAR)[]'}"
    rows = duckdb.execute(f"""
        WITH m AS (SELECT * FROM read_json('{meta.as_posix()}', format='newline_delimited', columns={cols}))
        SELECT m.parent_asin, coalesce(list_filter(m.images, lambda x: x.variant = 'MAIN')[1].large, m.images[1].large)
        FROM m JOIN read_parquet(?) i USING (parent_asin)""", [str(items)]).fetchall()
    return {a: u for a, u in rows if u and u.startswith("https://")}


def patch_demo(folder: Path, images: dict[str, str]) -> int:
    """Add `image` to every item in the stored demo feeds, as the live API now returns it."""
    n = 0
    for f in sorted(folder.glob("feed_*.json")) + [folder / "prefs.json"]:
        data = json.loads(f.read_text(encoding="utf-8"))
        feeds = [data] if f.name.startswith("feed_") else [e["feed"] for e in data if e.get("feed")]
        for feed in feeds:
            for it in feed["items"]:
                it["image"] = images.get(it["item_id"])
                n += 1
        f.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    meta = Path("data/raw") / f"meta_{cfg.category}.jsonl.gz"  # same file pipelines/build_dataset.py reads
    images = image_map(meta, bundle_path(cfg) / "processed" / "items.parquet")
    out = Path("artifacts") / cfg.category / "images.json"
    out.write_text(json.dumps(images), encoding="utf-8")
    patched = patch_demo(DEMO / cfg.category, images) if (DEMO / cfg.category).exists() else 0
    print(f"{cfg.category}: {len(images)} image urls -> {out}; {patched} demo items patched")
