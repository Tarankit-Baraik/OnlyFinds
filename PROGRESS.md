# PROGRESS

Current: P0-P9 built. Video_Games (dev) passed every gate incl. W3 once. Electronics (final) running P3 training.

## Gates
- P0-P2: passed (both categories have W2 baselines; pop > random; random ~ K/|vocab|).
- P3 VG: only tt beats pop@300 -> quotas tt 300 / pop 200; union@500 >= best single. Electronics: pending.
- P4 VG: lambdarank NDCG@20 > union order (non-overlapping CIs). P5 VG: API tests, click/hide, tampered bundle,
  latency (c=1 p95 within 150 ms; c=8 over budget, reported). P6: mocked tests green; hard constraints 100%.
- P7 VG: W3 ladder run once (reports/Video_Games/test_runs.json), simulation, RESULTS.md generated.
- P8: web build + lint pass; demo renders all routes from static JSON (checked in browser). P9: docs written.

## Next (Electronics, configs/electronics.yaml)
train_retrieval (running) -> eval_retrieval -> set quotas by P3 rule -> train_ranker -> eval_rerank ->
export_artifacts -> bench_latency -> eval_prefs -> run_test_once -> simulator -> make_results_md.

## Decisions
- Package onlyfinds; raw host mcauleylab.ucsd.edu (handbook URL 404); All_Beauty dropped (51 eval users).
- Electronics = UCSD 5-core ratings from 2021, meta downloaded resumably then filtered (leakage caveat documented).
- Offline prep is the only network step; serving reads a sha256-verified bundle (incl. MiniLM encoder).
- No FAISS (exact matmul); no C_* features (constant per window); no extra <3-user pruning.
- Gemini: lax twin schema to SDK, strict re-validation; SDK uses httpx2 (timeouts caught for httpx2 and httpx).
- Window column `win`; eval positives = vocab items; MF/TT epochs on a <= 20K-user W2 subsample.

## Unverified / needs user
- Live Gemini eval pending: needs GEMINI_API_KEY + GEMINI_MODEL (scripts/eval_prefs.py resumes).
- tests/evaluation/pref_set.jsonl labels are drafts ("reviewed": false) until the user reviews them.
- Vercel deploy of apps/web demo is the user's step. CI Node 20 action deprecation warning.
