# Data dictionary

Source: Amazon Reviews 2023 raw files from `https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/`
(the handbook's `datarepo.eng.ucsd.edu` host returns 404). Built by `pipelines/build_dataset.py`.

Categories (one processed dir each, `data/processed/{category}/`):
- **Video_Games** (dev, `configs/default.yaml`): full raw reviews + meta, start 2019-01-01.
- **Electronics** (final, `configs/electronics.yaml`, `source: 5core`): UCSD 5-core benchmark ratings CSV
  (`benchmark/5core/rating_only/Electronics.csv.gz`: user_id, parent_asin, rating, timestamp) from 2021-01-01;
  full meta downloaded (resumable), filtered locally to 5-core items, then deleted. `verified_purchase` is NULL.
  **Leakage caveat:** the 5-core filter (users and items with >= 5 ratings) was computed by UCSD over the full
  timeline, so population selection uses future (W2/W3) activity. Train-window core flags below still apply.
  Reported Electronics metrics carry this limitation.

## data/processed/interactions.parquet
One row per (user_id, parent_asin): earliest interaction on/after `start_date`, after user hash-sampling.

| column | type | note |
|---|---|---|
| user_id | VARCHAR | raw reviewer id |
| parent_asin | VARCHAR | item key |
| rating | DOUBLE | 1..5 |
| ts | TIMESTAMPTZ | UTC, from raw `timestamp` (Unix ms) |
| verified_purchase | BOOLEAN | |

Dropped: review title, text, images, helpful_vote (text unused; votes accrue after the review).

## data/processed/items.parquet
Meta rows for items present in interactions; one row per parent_asin.

| column | type | note |
|---|---|---|
| parent_asin | VARCHAR | |
| title, main_category, store | VARCHAR | store is the brand proxy |
| categories | VARCHAR[] | raw path, often empty |
| price | DOUBLE | NULL when raw price missing or non-numeric |
| description, features | VARCHAR[] | |
| cat_path | VARCHAR | categories joined with ` > `; NULL if empty |
| cat_leaf | VARCHAR | see rule below |

Dropped: average_rating, rating_number, bought_together (snapshot taken after the reviews: future leakage),
images, videos, details. For display only, `scripts/export_images.py` writes `artifacts/{category}/images.json`
(parent_asin -> main image URL from the raw meta); it is outside the bundle and never reaches features or ranking.

**cat_leaf rule:** the first `categories` level (1-based) with 10-200 distinct values over the item table.
If no level qualifies, `main_category` is used. Recorded in `manifest.json` as `build.cat_leaf_source`.
- Video_Games: level 2. All_Beauty (dropped: 51 W2 eval users) had empty `categories`, hence the fallback.
- Toy fixture: level 3 (18 values).

## data/processed/splits.parquet
interactions plus:

| column | type | note |
|---|---|---|
| win | TINYINT | 0..3 = W0..W3; cutoffs are ts quantiles `window_quantiles`; ts equal to a cutoff goes to the later window |
| cold_user | BOOLEAN | user has < `min_user_train` rows in W0+W1 |
| cold_item | BOOLEAN | item has < `min_item_w0` rows in W0 (not in vocab) |

Core flags are single-pass on train windows only and drop no rows. Vocab = items with `win = 0 AND NOT cold_item`.

## data/processed/manifest.json
category, config_hash, seed, git_commit, per-file parquet schema hash, sha256 of raw and processed files,
build stats (row counts, null/missing counts, category levels), splits summary (cutoffs, per-window rows/users/
items/warm users, vocab size, core users). Warm user in Wk = at least 3 interactions in earlier windows.
