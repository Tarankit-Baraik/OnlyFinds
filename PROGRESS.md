# PROGRESS

Current: P3 candidate generation. Code + toy tests done; NEXT: run on Video_Games, then gate.
P0, P1, P2 gates passed (2026-11-29).

## Done
- P0: scaffold, config, commit guards, /health + compose, toy generator, CI.
- P1: download (resumable; streamed hash-sampled mode), build_dataset, splits, manifest.
- P2: metrics, protocol (bootstrap CI, segments, W3 guard), baselines. Video_Games W2 (5398 users):
  recall@50 random 0.0018 / pop 0.0677 / pop_cat 0.1072 -> reports/Video_Games/*_W2.json.
- P3 code: knn, mf (BPR), sem (MiniLM), tt (two-tower), pop source, merge, train_retrieval, eval_retrieval.

## Next steps
1. `python pipelines/train_retrieval.py` (Video_Games; embeds 87.7K items on CPU), then
   `python scripts/eval_retrieval.py`; drop sources not beating pop@300 from quotas; check union >= best single.
2. Electronics: confirm `data/raw/Electronics.jsonl.gz` stream finished (10% users), then
   `python pipelines/build_dataset.py --config configs/electronics.yaml`.
3. P4 onward.

## Decisions
- Package `onlyfinds`. Raw host: mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw (handbook URL 404).
- All_Beauty dropped: too sparse (51 W2 eval users). User chose Video_Games (dev, default.yaml, 100%)
  + Electronics (final, configs/electronics.yaml, 10% users, streamed so full raw never stored).
- Per-category dirs: data/processed/{cat}, reports/{cat}, artifacts/{cat}.
- Window column `win`; core flags single-pass, flags only. cat_leaf: VG categories[2].
- Eval positives = window items in vocab; users need >=1. MF/TT epochs selected on W2 Recall@300.
- DuckDB 2.x: con.execute(...).fetch*. CI installs CPU torch first.

## Blockers / unverified
- Electronics download/build not verified. CI warning: Node 20 actions deprecated.
