# PROGRESS

Current: P3 candidate generation on both categories. P0, P1, P2 gates passed (2026-11-29).

## Datasets
- Video_Games (dev, configs/default.yaml): full raw from 2019. 2.0M rows, 1.44M users, 87.7K items, vocab 22,470;
  W2 warm users 9,220 (5,398 with vocab positive).
- Electronics (final, configs/electronics.yaml, source 5core): UCSD 5-core ratings from 2021, meta downloaded
  resumably, filtered to 368K 5-core items, full meta deleted. 3.4M rows, 979K users, 195K items, vocab 75,128;
  warm users W1/W2/W3 81,346 / 77,573 / 89,813.

## Done
- P0-P2 (see git log). VG W2 recall@50: random 0.0018, pop 0.0677, pop_cat 0.1072.
- P3 code: knn, mf, sem, tt, pop, merge, train_retrieval, eval_retrieval (toy-tested).
- Full-catalog scale: partition top-k (exact ties), chunked bootstrap, float32 scores.

## Running / next
- Electronics baselines W2; VG train_retrieval; then Electronics train_retrieval; eval_retrieval both; P3 gate.

## Decisions
- Package `onlyfinds`; raw host mcauleylab.ucsd.edu (handbook URL 404); All_Beauty dropped (too sparse).
- Electronics 5-core: population selected on full timeline (UCSD), documented leakage caveat; no extra <3 pruning
  (eval already needs >= 3 history). verified_purchase NULL for 5core.
- Offline data prep only: download.py is the sole network step; build/train/serve read local files.
- No FAISS: exact matmul (handbook); artifacts bundled at P5 export.
- Per-category dirs data/processed/{cat}, reports/{cat}, artifacts/{cat}; window column `win`.
- Eval positives = window items in vocab. MF/TT epochs selected on W2 Recall@300.

## Blockers / unverified
- CI not re-checked since CPU-torch change. Node 20 actions deprecated warning.
