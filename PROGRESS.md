# PROGRESS

Current: P2 evaluation harness + baselines. P0, P1 gates passed (2026-11-29).

## Done
- P0: scaffold, config loader, commit guards, /health + compose, toy generator, CI (run green).
- P1: download.py (resumable, sha256), build_dataset.py (validated, dedupe, hash sample), splits.py, manifest.
  All_Beauty: 422,059 rows; W0/W1/W2/W3 rows 253235/63309/52757/52758; warm users 0/509/500/386;
  vocab 11,165 items; core users 653. config_hash daab2c322839d4e8.

## Decisions
- Package `onlyfinds` (handbook: pulserank). Handbook copy at root, git-excluded locally.
- Raw host moved: mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw (handbook URL 404).
- All_Beauty `categories` 100% empty -> cat_leaf = main_category fallback (2 values). See docs/data_dictionary.md.
- Window column named `win` (`window` is reserved in DuckDB).
- Core flags single-pass, flags only, no rows dropped: cold_user (<5 in W0+W1), cold_item (<5 in W0).
- DuckDB 2.x: use con.execute(...).fetch*, relations have no fetchone.
- App via `uvicorn onlyfinds.api.app:create_app --factory`; DATABASE_URL default sqlite:///onlyfinds.db.
- CI check_commits over full history.

## Blockers / unverified
- Disk: C: has ~12 GB free; Electronics raw = 6.5 GB + 1.3 GB. Ask user before final-category download.
- CI warning: checkout@v4 / setup-python@v5 use deprecated Node 20.
