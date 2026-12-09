import gzip
import json

import duckdb

from scripts.export_images import image_map, patch_demo

CDN = "https://m.media-amazon.com/images/I"


def test_image_map_main_photo_catalogue_only_https(tmp_path):
    meta = tmp_path / "meta.jsonl.gz"
    rows = [
        {"parent_asin": "A1", "images": [{"large": f"{CDN}/side.jpg", "variant": "PT01"},
                                         {"large": f"{CDN}/main.jpg", "variant": "MAIN"}]},
        {"parent_asin": "A2", "images": [{"large": f"{CDN}/only.jpg", "variant": "PT02"}]},  # no MAIN: first image
        {"parent_asin": "A3", "images": [{"large": "http://insecure/x.jpg", "variant": "MAIN"}]},  # not https: dropped
        {"parent_asin": "A4", "images": []},  # no photo
        {"parent_asin": "Z9", "images": [{"large": f"{CDN}/z.jpg", "variant": "MAIN"}]},  # not in the catalogue
    ]
    with gzip.open(meta, "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    items = tmp_path / "items.parquet"
    duckdb.execute(f"COPY (SELECT unnest(['A1', 'A2', 'A3', 'A4']) AS parent_asin) "
                   f"TO '{items.as_posix()}' (FORMAT parquet)")
    assert image_map(meta, items) == {"A1": f"{CDN}/main.jpg", "A2": f"{CDN}/only.jpg"}


def test_patch_demo_adds_image_to_every_stored_item(tmp_path):
    (tmp_path / "feed_p00.json").write_text(json.dumps({"items": [{"item_id": "A1"}, {"item_id": "B2"}]}))
    (tmp_path / "prefs.json").write_text(json.dumps([{"feed": {"items": [{"item_id": "A1"}]}}, {"feed": None}]))
    assert patch_demo(tmp_path, {"A1": "u"}) == 3
    assert [i["image"] for i in json.loads((tmp_path / "feed_p00.json").read_text())["items"]] == ["u", None]
    assert json.loads((tmp_path / "prefs.json").read_text())[0]["feed"]["items"][0]["image"] == "u"
