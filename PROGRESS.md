# PROGRESS

Current: P0-P9 complete for both categories; W3 evaluated once each. Remaining items need the user (below).

## Gates
- P0-P2: passed (both categories have W2 baselines; pop > random; random ~ K/|vocab|).
- P3 VG: only tt beats pop@300 -> quotas tt 300 / pop 200. Electronics: only tt -> quotas tt 500 (union = tt).
- P4 VG: lambdarank NDCG@20 > union order (non-overlapping CIs). P5 VG: API tests, click/hide, tampered bundle,
  latency (c=1 p95 within 150 ms; c=8 over budget, reported). P6: mocked tests green; hard constraints 100%.
- P4 Electronics: lambdarank > union on W2; logistic best on W2 and shipped. Re-rank: no policy within 5% NDCG
  loss (best 13.7%) -> disabled for Electronics. Latency with 2 BLAS threads: VG c=8 p95 within budget,
  Electronics c=8 p95 over budget (reported).
- P7: W3 ladder run once per category (reports/*/test_runs.json), simulation, RESULTS.md generated.
- P8: web build + lint pass; demo renders all routes from static JSON (checked in browser). P9: docs written.

## Decisions
- Package onlyfinds; raw host mcauleylab.ucsd.edu (handbook URL 404); All_Beauty dropped (51 eval users).
- Electronics = UCSD 5-core ratings from 2021, meta downloaded resumably then filtered (leakage caveat documented).
- Offline prep is the only network step; serving reads a sha256-verified bundle (incl. MiniLM encoder).
- No FAISS (exact matmul); no C_* features (constant per window); no extra <3-user pruning.
- Gemini: lax twin schema to SDK, strict re-validation; SDK uses httpx2 (timeouts caught for httpx2 and httpx).
- Window column `win`; eval positives = vocab items; MF/TT epochs on a <= 20K-user W2 subsample.
- GPU (RTX 3050, torch cu132) used for MiniLM fp16 encode and AMP two-tower training when available; serving/CI CPU.

## Unverified / needs user
- Live Gemini eval done (gemini-3.5-flash-lite, prompt v2): 77/77 valid, fact F1 0.848 vs rules 0.755, 15/15
  injections resisted (v1: 12/15). pref_blend_w 0.3 kept by W2 sweep (pref_blend_W2.json); labels in
  pref_relevance.jsonl are drafts too.
- tests/evaluation/pref_set.jsonl labels are drafts ("reviewed": false) until the user reviews them.
- Vercel deploy of apps/web demo is the user's step. CI Node 20 action deprecation warning.
