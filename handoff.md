# OnlyFinds handoff

Start here in a new chat. Read this file, then `PROGRESS.md`, then the handbook phase you touch
(`PULSERANK_BUILD.md` at repo root: local only, git-excluded; original in the user's Downloads).
Repo: https://github.com/Tarankit-Baraik/OnlyFinds (branch `main`; `316eb19` CI green, run 46286433582).

## 1. Aim

A full multi-stage product recommender (retrieve -> filter -> rank -> re-rank -> feed -> feedback) on Amazon
Reviews 2023, with Gemini (free tier) turning plain-language preferences into a validated spec the engine applies.
Offline-evaluated on a chronological split (W0 train | W1 ranker labels | W2 validation | W3 test, once).
No business-impact claims. The handbook (`PULSERANK_BUILD.md`, project renamed OnlyFinds, package `onlyfinds`)
defines phases P0-P9 and the Definition of Done (section 6).

## 2. Working rules (user + handbook)

- **Never** add `Co-Authored-By` or any AI attribution to commits/PRs (hook `scripts/hooks/commit-msg` rejects it;
  CI runs `scripts/check_commits.sh HEAD`). Before push: `git log origin/main..HEAD --format=%B | grep -i co-authored`.
- One task = one Conventional commit; push after each phase/gate. Keep going phase to phase without stopping;
  ask the user only for keys, hardware/disk limits or material decisions.
- All numbers come from `reports/*/*.json`; `RESULTS.md` is generated (`scripts/make_results_md.py`). Never hand-type
  metrics. W3 runs only through `scripts/run_test_once.py` (once per config hash; `--force` is logged).
- Never commit `.env`, `data/`, `artifacts/`, `reports/prefs_cache.db`, `reports/*/prefs_checkpoint*.jsonl`.
- Style the user set: caveman (terse) + ponytail ultra (smallest complete change; push back on unjustified scope).

## 3. Environment

- Windows 11, Ryzen 7 (16 threads), 15.4 GB RAM, RTX 3050 4 GB. Disk C: ~21 GB free (watch it).
- `.venv` (Python 3.12): torch `2.15.0+cu132` (GPU used for MiniLM fp16 encode and AMP two-tower training; serving and
  CI are CPU). CI installs CPU torch first. Node 24 / npm for `apps/web` (Next 16).
- Docker Desktop works: `docker compose up --build` (api + postgres 16) serves the newest bundle.
- `.env` exists (gitignored) with `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-3.5-flash-lite`. Entry points that read it:
  `uvicorn onlyfinds.api.app:serve --factory`, `scripts/eval_prefs.py`, `scripts/export_demo.py`. Tests never read it.
- Gemini daily guard `GEMINI_MAX_CALLS_PER_DAY=200`; 176 used on 2026-11-29 (counter in `reports/prefs_cache.db`).

## 4. Data and decisions (do not re-deliberate)

| Item | Decision |
|---|---|
| Dev category | **Video_Games**, full raw reviews from 2019 (`configs/default.yaml`) |
| Final category | **Electronics**, UCSD 5-core ratings CSV from 2021 + meta filtered to 5-core items (`configs/electronics.yaml`, `source: 5core`) |
| Dropped | All_Beauty (only 51 W2 eval users) |
| Raw host | `mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/` (handbook URL is 404) |
| Leakage caveat | 5-core filter uses the full timeline (documented in docs and RESULTS limitations) |
| Quotas (P3 gate) | VG `tt 300, pop 200`; Electronics `tt 500`; other sources quota 0 but still ranker features |
| Ranker shipped | VG lambdarank; Electronics logistic (best on W2; scored in numpy for latency) |
| Re-rank policy | VG lambda 1.0, cat_cap 2 (`configs/policy.yaml`); Electronics disabled (no policy within 5% NDCG loss) |
| Gemini prompt | v2 hardened (`PROMPT_VERSION = "2"`): 15/15 injections resisted, fact F1 0.848 |
| Not used (by choice) | FAISS, polars, implicit ALS, C_* features, pruning users with < 3 interactions |

Per-category dirs: `data/processed/{cat}`, `artifacts/{cat}/{retrieval,ranker,bundles}`, `reports/{cat}`.
Window column is `win` (DuckDB reserves `window`).

## 5. Phase status

| Phase | Status | Key outputs |
|---|---|---|
| P0 scaffold, guards, CI | done | `pyproject.toml`, config loader, hooks, compose, toy data, `.github/workflows/ci.yml` (actions v7) |
| P1 data | done (both) | `pipelines/download.py`, `build_dataset.py`, `src/onlyfinds/data/splits.py`, manifests |
| P2 eval harness + baselines | done (both) | `evaluation/{metrics,protocol,baselines}.py`, `reports/*/{random,pop,pop_cat}_W2.json` |
| P3 retrieval | done (both) | knn, BPR-MF, MiniLM semantic, two-tower, pop, merge; `reports/*/retrieval_W2.json` |
| P4 features + ranker | done (both) | `features/{asof,build,registry}.py`, `pipelines/train_ranker.py`, `reports/*/ranker_W2.json` |
| P5 re-rank + serving | done (both) | `reranking/mmr.py`, `scripts/eval_rerank.py`, bundles, `/api/v1`, `reports/*/latency.json` (both within budget) |
| P6 Gemini | done (live) | `preferences/*`, `reports/*/prefs_eval.json`, opt-in live test |
| P7 W3 + simulation | done (both, W3 claimed) | `reports/*/*_W3.json`, `simulation.json`, `test_runs.json`, `RESULTS.md` |
| P8 web + demo | done (both) | `apps/web`, `apps/web/public/demo/{category}/*.json` (real Gemini parses), header category switch |
| P9 docs + review | done | README, `docs/*`, audit fixes, clean-clone test pass |

Tests: `pytest -q` -> 110 passed, 1 skipped (live Gemini test, opt-in).

## 6. What is left

### 6.1 Needs the user
1. **Preference labels**: reviewed by the user 2026-12-05 (`pref_set.jsonl` 77/77, `pref_relevance.jsonl` 35/35,
   flags only, no label edits); eval_prefs and eval_pref_blend re-run for both categories.
2. **Deploy the demo to Vercel**: import repo, Root Directory `apps/web`, env `NEXT_PUBLIC_DEMO=1`, deploy.
   Never put secrets in `NEXT_PUBLIC_*`.

### 6.2 Optional improvements (agent can do; each needs the user's OK)
1. **Preference relevance** (done 2026-11-29): `scripts/eval_pref_blend.py` sweeps `pref_blend_w` on W2 (engine moved
   to W2 start, 1000 queries, Gemini parses from cache). Pre-set rule (max intent-match@20 within 5% NDCG@20 loss vs
   w=0) kept 0.3 for both categories (again with reviewed labels, 2026-12-05); higher weights pull intent hard but
   cost 13-20% NDCG. Reports
   `reports/*/pref_blend_W2.json`, table in RESULTS.md. Config unchanged, so bundles were not re-exported.
2. **Brand matching** (done 2026-12-05): `brand_hits` matches whole words (no "bose" -> "Bosenay", "xbox" ->
   "FOXBOX"), keeps symbol brands ("PWR+", "Mount-It!"), ignores blank brands, and maps same-company store names
   (Sony <-> PlayStation, Microsoft <-> Xbox; VG splits them ~1037/756 and ~896/300 items).
3. **Electronics web demo** (done): `export_demo.py --config` writes `public/demo/{category}/`; header switch
   (localStorage, demo mode only). Live mode serves whichever bundle the API loaded.
4. **eslint 9** is out of support (npm warning in CI). Checked 2026-11-29: eslint 10 runs, but
   `eslint-config-next` 16.4.6 plugins (import, jsx-a11y, react) cap peers at eslint 9, so the bump waits.
5. **Re-run with GPU**: declined 2026-12-05. Nothing needs retraining; a retrain changes every artifact and spends
   W3 a second time (`--force`, logged). `train_retrieval.py` uses CUDA automatically if a retrain is ever needed.
6. **Audit follow-ups** (done 2026-12-05): build_dataset deletes the old manifest first (an interrupted build cannot
   pass as the old data); session binding and parse-cache writes survive concurrent inserts (IntegrityError handled,
   events no longer create session rows); `rules.py` shares `brand_pattern` with `brand_hits` and negates whole brand
   names ("not Logitech G"). Rule baseline fact F1 on VG 0.755 -> 0.760.
   Verified 2026-12-05 against Postgres 16 (`docker compose up`), 20-way bursts on new session ids: 20x same-persona
   binding, 20x events, 10 bindings + 10 clicks mixed, 4x same new parse text -> all HTTP 200, no tracebacks, one
   session row per id, all event rows stored, one parse_cache row. Known limit (pre-existing): 20 bindings that
   mix two personas on one new session end consistent in DB and memory (last writer wins), but 4/20 responses served
   the losing persona. Fix if needed: bind with `UPDATE sessions SET persona_id=:p WHERE session_id=:s AND persona_id
   IS NULL`. The web UI binds one persona per session id, so it never hits this.

## 7. How to re-run a category end to end (reference)

```
C=configs/electronics.yaml            # or omit --config for Video_Games
python pipelines/download.py --category Electronics --five-core          # VG: --category Video_Games
python pipelines/build_dataset.py --config $C
python scripts/eval_baselines.py --config $C
python pipelines/train_retrieval.py --config $C
python scripts/eval_retrieval.py --config $C      # then set quotas by the P3 rule in the config
python pipelines/train_ranker.py --config $C
python scripts/eval_rerank.py --config $C         # writes configs/policy.yaml[category]
python pipelines/export_artifacts.py --config $C  # bundle + LATEST
python scripts/eval_prefs.py --config $C          # live Gemini if key set (watch daily budget)
python scripts/run_test_once.py --config $C       # W3, once per config hash
python -m onlyfinds.evaluation.simulator --config $C
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 python scripts/bench_latency.py --config $C
python scripts/export_demo.py && python scripts/make_results_md.py
```
Use `.venv/Scripts/python` on Windows. In chained shells use `set -o pipefail` (a pipe into `tail` hides failures).

## 8. Gotchas learned

- DuckDB 2.x: use `con.execute(...).fetch*()`; relations have no `fetchone()`; views cannot take `?` params.
- Git Bash has no `/usr/bin/time`; heredoc `\\n` inside Python strings turns into real newlines (use the Edit tool).
- google-genai 3.x uses `httpx2`; timeouts are caught for both `httpx2` and `httpx`.
- sklearn `predict_proba` retries failed optional imports per call (import-lock contention); logistic is scored in numpy.
- In-memory SQLite is per thread under FastAPI TestClient; use a file DB for parsers in scripts.
- Bundles are sha256-verified at API startup; any file change needs a re-export.
