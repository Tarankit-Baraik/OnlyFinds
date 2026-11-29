# OnlyFinds

A multi-stage product recommender (retrieve, filter, rank, re-rank, feed, feedback) on Amazon Reviews 2023, with
optional natural-language preferences parsed by Gemini into a validated spec that the engine applies. Everything is
evaluated offline on a chronological split; results are in [RESULTS.md](RESULTS.md) (generated from `reports/`).

Why: to show a complete, leakage-aware recommender stack end to end (data contracts, retrieval, learned ranking,
diversity, serving with traces, session feedback, LLM-assisted preferences) with honest offline numbers.

## Architecture

Retrieval (item-kNN, BPR-MF, two-tower, popularity, MiniLM semantic) -> merge with per-source quotas -> filter
(seen, hidden, missing metadata, preference hard constraints) -> LightGBM lambdarank -> MMR re-rank with category and
brand caps -> feed + per-item trace. Clicks and likes join the session history; hides and dislikes filter at once.
See [docs/architecture.md](docs/architecture.md).

Categories: **Video_Games** (dev, full raw reviews from 2019, `configs/default.yaml`) and **Electronics** (final,
UCSD 5-core ratings from 2021, `configs/electronics.yaml`).

## Quickstart (API + Postgres)

```
cp .env.example .env                       # then set GEMINI_API_KEY / GEMINI_MODEL there (optional)
docker compose up --build                  # API on http://localhost:8000/api/v1/health
```

Without Docker: `uvicorn onlyfinds.api.app:serve --factory` (reads `.env`). Scripts that call Gemini
(`eval_prefs.py`, `export_demo.py`) also read `.env`.

The API serves the newest bundle in `artifacts/{category}/bundles/` (mounted read-only). Without a bundle it still
starts and feeds return 503. A bundle whose files do not match its manifest aborts startup.

## Pipeline commands (per phase)

```
python -m venv .venv && .venv/Scripts/python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv/Scripts/python -m pip install -e ".[dev]"     # Linux/macOS: .venv/bin/python
git config core.hooksPath scripts/hooks              # rejects AI co-author trailers
pytest -q                                            # toy data only; no network

# P1 data (offline prep: the only step that uses the network)
python pipelines/download.py --category Video_Games
python pipelines/download.py --category Electronics --five-core
python pipelines/build_dataset.py [--config configs/electronics.yaml]
# P2 baselines (W2)
python scripts/eval_baselines.py [--config ...]
# P3 retrieval
python pipelines/train_retrieval.py [--config ...] && python scripts/eval_retrieval.py [--config ...]
# P4 ranker
python pipelines/train_ranker.py [--config ...]
# P5 re-rank policy, bundle, latency
python scripts/eval_rerank.py [--config ...] && python pipelines/export_artifacts.py [--config ...]
python scripts/bench_latency.py [--config ...]
# P6 preferences (live Gemini part needs a key)
python scripts/eval_prefs.py [--config ...]
python scripts/eval_pref_blend.py [--config ...]   # pref_blend_w sweep on W2; set the chosen weight in the config
# P7 test window (once per config hash), simulation, results
python scripts/run_test_once.py [--config ...]
python -m onlyfinds.evaluation.simulator [--config ...]
python scripts/make_results_md.py
# P8 demo data for the web app (one folder per category)
python scripts/export_demo.py
python scripts/export_demo.py --config configs/electronics.yaml
```

## Web app

`apps/web` (Next.js, TypeScript, Tailwind). Live: `cd apps/web && NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm run dev`.
Demo mode (`NEXT_PUBLIC_DEMO=1`) reads static JSON from `apps/web/public/demo/{category}/` (header switch:
Video Games / Electronics) and never calls Gemini or the API.

Deploy the demo to Vercel (you perform this): import the repo in Vercel, set Root Directory to `apps/web`, add the
environment variable `NEXT_PUBLIC_DEMO=1`, deploy. Do not put any secret in a `NEXT_PUBLIC_*` variable.

## Gemini free tier notes

- The parser is optional. With no `GEMINI_API_KEY` the engine runs and responses carry `preferences_status`.
- Free-tier prompts and responses may be used by Google to improve its products; do not send personal data.
- Free-tier quotas are small and change; the app enforces `GEMINI_MAX_CALLS_PER_DAY` and backs off on 429/5xx.
- Linking a billing account changes the terms that apply. Re-check Google's current Gemini API terms before exposing
  live parsing to other people.
- The model id comes only from `GEMINI_MODEL` (pick one in Google AI Studio); nothing is hard-coded.

## Docs

[architecture](docs/architecture.md) · [data dictionary](docs/data_dictionary.md) ·
[leakage audit](docs/leakage_audit.md) · [model card](docs/model_card.md) · [threat model](docs/threat_model.md) ·
[scaling discussion](docs/scaling_discussion.md)

Data: Amazon Reviews 2023, McAuley Lab (UCSD). Results are offline; no claims of business impact.
