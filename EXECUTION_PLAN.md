# OnlyFinds: Master Execution Plan

A step-by-step guide for someone who has never worked on this project, or on a project like it. Follow the parts
in order the first time. After that, use **Part 7 (Daily routine)** and the **Cheat sheet** at the end.

All commands are for **Windows + PowerShell** (the terminal VS Code opens by default on Windows). Type them exactly.
Lines starting with `#` inside code blocks are comments: do not type them.

---

## Contents

0. [What this project is, in plain words](#0-what-this-project-is-in-plain-words)
1. [The map: what lives where](#1-the-map-what-lives-where)
2. [Fresh computer: install the tools](#2-fresh-computer-install-the-tools)
3. [Get the code and open it in VS Code](#3-get-the-code-and-open-it-in-vs-code)
4. [Set up the Python backend environment](#4-set-up-the-python-backend-environment)
5. [Create your settings file (.env)](#5-create-your-settings-file-env)
6. [First win: run the website in demo mode (no data needed)](#6-first-win-run-the-website-in-demo-mode)
7. [Already set up? Daily routine](#7-already-set-up-daily-routine)
8. [Build the data and models from scratch (the pipeline)](#8-build-the-data-and-models-from-scratch)
9. [Run the backend API](#9-run-the-backend-api)
10. [Run the website against the live API](#10-run-the-website-against-the-live-api)
11. [Talk to the API by hand](#11-talk-to-the-api-by-hand)
12. [Understand the code: one request, end to end](#12-understand-the-code-one-request-end-to-end)
13. [Tests and quality checks](#13-tests-and-quality-checks)
14. [Making a change safely](#14-making-a-change-safely)
15. [Deploy the demo website (Vercel)](#15-deploy-the-demo-website-vercel)
16. [Troubleshooting](#16-troubleshooting)
17. [Glossary](#17-glossary)
18. [Cheat sheet](#18-cheat-sheet)

---

## 0. What this project is, in plain words

OnlyFinds is a **product recommender**, like the "you might also like" row on a shopping site. It learns from
real Amazon reviews (the public *Amazon Reviews 2023* dataset) and suggests products to a shopper.

It works in stages, like a funnel:

1. **Retrieve**: several simple models each pull out a few hundred possible products (out of tens of thousands).
2. **Filter**: throw out products the shopper already has, hid, or that break their rules ("under $50").
3. **Rank**: a trained model (LightGBM or logistic regression) scores what is left and sorts it.
4. **Re-rank**: shuffle the top slightly so the list is not 20 near-identical items (MMR, category/brand caps).
5. **Feed**: send the top 20 to the website, with a "trace" that explains why each item is there.
6. **Feedback**: when the shopper clicks or hides an item, the next feed changes.

Optional extra: the shopper can type a wish in plain English ("wireless headphones under $100, not Sony").
**Gemini** (Google's AI) turns that sentence into a strict, checked form; the engine applies the form. The AI never
picks products itself.

Two product categories are built: **Video_Games** (the default) and **Electronics**.

The project has three big parts:

| Part | Language | What it does | Where |
|---|---|---|---|
| Offline pipeline | Python | Download data, clean it, train models, evaluate, package a "bundle" | `pipelines/`, `scripts/` |
| Backend API | Python (FastAPI) | Loads the bundle, answers web requests with recommendations | `src/onlyfinds/api/` |
| Frontend website | TypeScript (Next.js, React, Tailwind) | Pages you click through in a browser | `apps/web/` |

Plus a database (SQLite on your laptop, or Postgres in Docker) that remembers sessions and clicks.

---

## 1. The map: what lives where

```
OnlyFinds/
├── README.md              Short overview + command list
├── EXECUTION_PLAN.md      This guide
├── RESULTS.md             All measured results (generated, never hand-edited)
├── PROGRESS.md            Phase status
├── handoff.md             Notes for whoever continues the work
├── pyproject.toml         Python package definition + list of Python libraries
├── .env.example           Template for your private settings (.env)
├── Dockerfile             Recipe to package the API as a container
├── docker-compose.yml     Starts API + Postgres database together
├── configs/
│   ├── default.yaml       Settings for Video_Games (the default category)
│   ├── electronics.yaml   Settings for Electronics
│   └── policy.yaml        Re-rank settings chosen by evaluation
├── pipelines/             Offline steps that PRODUCE data and models
│   ├── download.py          1. download raw review files
│   ├── build_dataset.py     2. clean, dedupe, split by time
│   ├── train_retrieval.py   3. train the "retrieve" models
│   ├── train_ranker.py      4. train the ranker
│   └── export_artifacts.py  5. package everything into a bundle
├── scripts/               Offline steps that MEASURE things (evaluation, latency, demo export)
├── src/onlyfinds/         The Python library (shared by pipeline, scripts and API)
│   ├── config.py            loads + validates configs/*.yaml and .env
│   ├── db.py                database tables: sessions, events
│   ├── bundle.py            checks a bundle's sha256 fingerprints
│   ├── data/                load/split/sample the dataset
│   ├── retrieval/           item_knn, mf, two_tower, semantic (MiniLM), merge
│   ├── features/            features the ranker reads (time-safe "as of" features)
│   ├── ranking/             the ranker model
│   ├── reranking/mmr.py     diversity re-ranking
│   ├── preferences/         Gemini client, schema, rule-based fallback, apply to feed
│   ├── evaluation/          metrics (NDCG, recall...), baselines, simulator
│   └── api/
│       ├── app.py           the web API routes (/api/v1/...)
│       └── engine.py        the recommender engine the API calls
├── apps/web/              The website (Next.js)
│   ├── app/                 one folder per page: feed, preferences, evaluation, simulation, about
│   ├── app/components.tsx   shared UI pieces (item card, trace drawer, bar chart)
│   ├── lib/api.ts           the ONLY file that talks to the API (or to demo JSON)
│   └── public/demo/         static JSON so the site works with no backend
├── tests/                 Automated tests (unit, integration, security, evaluation)
├── docs/                  Architecture, data dictionary, model card, threat model, ...
├── data/        (not in git) raw downloads + processed parquet files      ~2.3 GB
├── artifacts/   (not in git) trained models + bundles                     ~3.0 GB
└── reports/     (in git)     JSON results of every evaluation
```

**Important:** `data/` and `artifacts/` are **not** in git (too big). A fresh copy of the repo has no trained
models. You can still run the **demo website** (Part 6) and the **tests** (Part 13) right away. To run the real
backend you must first build data and models (Part 8), which takes hours and several GB of disk.

---

## 2. Fresh computer: install the tools

Skip any tool you already have. Check by running the "verify" command; if it prints a version, you have it.

Open **PowerShell** (Start menu, type "PowerShell"). `winget` is Windows' built-in installer.

### 2.1 Git (version control)
```powershell
winget install --id Git.Git -e
```
Verify (open a **new** PowerShell window after installing): `git --version`

Tell git who you are (once per computer):
```powershell
git config --global user.name "Your Name"
```
```powershell
git config --global user.email "you@example.com"
```

### 2.2 Python 3.12 (exactly 3.12: the project refuses 3.11 and 3.13)
```powershell
winget install --id Python.Python.3.12 -e
```
Verify: `py -3.12 --version` should print `Python 3.12.x`.

### 2.3 Node.js (for the website). Version 22 or newer.
```powershell
winget install --id OpenJS.NodeJS.LTS -e
```
Verify: `node -v` and `npm -v`.

### 2.4 VS Code
```powershell
winget install --id Microsoft.VisualStudioCode -e
```

### 2.5 VS Code extensions
Open VS Code, press `Ctrl+Shift+X`, search and install:

| Extension | Why |
|---|---|
| **Python** (Microsoft) | run/debug Python, pick the virtual environment |
| **Pylance** (Microsoft) | autocomplete, "go to definition" |
| **Ruff** (Astral) | Python lint + format (the project uses ruff) |
| **ESLint** (Microsoft) | lint for the website code |
| **Tailwind CSS IntelliSense** | autocomplete for CSS class names in the website |
| **Container Tools / Docker** (Microsoft) | optional, only if you use Docker |
| **Markdown Preview Mermaid Support** | optional, draws the diagram in `docs/architecture.md` |

### 2.6 Docker Desktop (optional)
Only needed for the "API + Postgres" setup (Part 9, option B). Everything else works without it.
```powershell
winget install --id Docker.DockerDesktop -e
```
Restart the computer, start Docker Desktop once, accept its setup. Verify: `docker --version`.

### 2.7 Disk space
- Demo website + tests only: about **3 GB** (mostly Python libraries).
- Full pipeline (both categories): add about **6 GB** (data + artifacts), more while building. Keep **15 GB free**.

---

## 3. Get the code and open it in VS Code

### 3.1 Fresh: clone the repository
Pick a parent folder, for example `Documents\Code`:
```powershell
cd $HOME\Documents\Code
```
```powershell
git clone https://github.com/Tarankit-Baraik/OnlyFinds.git
```
```powershell
cd OnlyFinds
```
```powershell
code .
```
`code .` opens the current folder in VS Code. If VS Code asks "Do you trust the authors?", choose **Yes**.

### 3.2 Already have it: update it
```powershell
cd $HOME\Documents\Code\OnlyFinds
```
```powershell
git pull
```

### 3.3 Find your way around VS Code
- **Explorer** (left, `Ctrl+Shift+E`): the file tree.
- **Terminal** (`` Ctrl+` ``, the key under Esc): a PowerShell prompt already inside the project folder.
  The `+` button opens more terminals. You will often want **two**: one for the backend, one for the website.
- **Command palette** (`Ctrl+Shift+P`): type any action, for example "Python: Select Interpreter".
- **Go to file** (`Ctrl+P`): type part of a file name.
- **Go to definition**: hold `Ctrl` and click a function name.

From now on, **every command runs in the VS Code terminal, in the project root folder** (`...\OnlyFinds`)
unless the step says otherwise. The prompt shows the current folder.

---

## 4. Set up the Python backend environment

A **virtual environment** (`.venv`) is a private copy of Python for this project, so its libraries do not clash
with anything else on your computer.

### 4.1 Create it (fresh setup only, once)
```powershell
py -3.12 -m venv .venv
```

### 4.2 Activate it (every time you open a new terminal)
```powershell
.venv\Scripts\Activate.ps1
```
Your prompt now starts with `(.venv)`. That means "python" now means the project's Python.

If you see *"running scripts is disabled on this system"*, run this once, then activate again:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Tell VS Code to use it: `Ctrl+Shift+P` -> **Python: Select Interpreter** -> pick the one showing `.venv`.
After that, new VS Code terminals usually activate it for you.

### 4.3 Install the libraries (fresh setup only, takes 5-15 minutes)
First PyTorch (the deep-learning library). The CPU version is smaller and works everywhere:
```powershell
python -m pip install --upgrade pip
```
```powershell
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
```
> Have an NVIDIA GPU and want faster training? Install the CUDA build instead, using the command that
> pytorch.org "Get Started" shows for your setup. Training then uses the GPU automatically. Not required.

Then the project itself plus developer tools (pytest, ruff, httpx):
```powershell
python -m pip install -e ".[dev]"
```
`-e` means "editable": edits you make in `src/onlyfinds/` take effect without reinstalling.

### 4.4 Turn on the commit guard (once per clone)
```powershell
git config core.hooksPath scripts/hooks
```
This makes git reject commit messages that carry AI co-author lines (a project rule).

### 4.5 Prove it works
```powershell
pytest -q
```
Expected: about `111 passed, 1 skipped` (the skipped one needs a live Gemini key). The tests build a tiny fake
dataset, so they need no downloads and no internet. If they pass, your Python setup is correct.

---

## 5. Create your settings file (.env)

Settings that differ per computer, or are secret, live in `.env` in the project root. git ignores this file, so
your secrets never get uploaded.

### 5.1 Create it (fresh setup only)
```powershell
Copy-Item .env.example .env
```
Open `.env` in VS Code. What each line means:

| Setting | Meaning | Default / what to put |
|---|---|---|
| `GEMINI_API_KEY` | Key for Google Gemini (plain-English preferences) | Leave empty to run without it. Get one free in Google AI Studio. **Secret.** |
| `GEMINI_MODEL` | Which Gemini model to use | A model id from Google AI Studio, e.g. a "flash-lite" model. Empty = off. |
| `GEMINI_MAX_CALLS_PER_DAY` | Safety cap on Gemini calls per day | `200` |
| `GEMINI_RPM` | Max Gemini calls per minute | `10` |
| `DATABASE_URL` | Where sessions/clicks are stored | `sqlite:///onlyfinds.db` (a local file; fine) |
| `ONLYFINDS_CONFIG` | Which category the API serves | `configs/default.yaml` (Video_Games) or `configs/electronics.yaml` |
| `ONLYFINDS_CORS_ORIGINS` | Which website address may call the API | `http://localhost:3000` |
| `NEXT_PUBLIC_API_BASE_URL` | Where the website finds the API | `http://localhost:8000` |
| `NEXT_PUBLIC_DEMO` | `1` = website uses static demo files, `0` = uses the live API | `0` |

> **Security:** never paste a key into anything named `NEXT_PUBLIC_*`. Those values are shipped to every
> visitor's browser. Never commit `.env`. Gemini's free tier may let Google use what you send it, so never type
> personal data into the preferences box.

Note: the website (`apps/web`) does **not** read this root `.env`. For the website you set the two
`NEXT_PUBLIC_*` values in the terminal (Part 6 and Part 10) or in `apps/web/.env.local`.

---

## 6. First win: run the website in demo mode

Demo mode needs **no data, no models, no backend, no keys**. It reads ready-made JSON files from
`apps/web/public/demo/`. Do this first: it shows you what the finished product looks like.

### 6.1 Install website libraries (fresh setup only, once)
```powershell
cd apps\web
```
```powershell
npm ci
```
`npm ci` installs the exact versions listed in `package-lock.json` into `apps/web/node_modules/`.

### 6.2 Start the website in demo mode
Still inside `apps\web`:
```powershell
$env:NEXT_PUBLIC_DEMO="1"; npm run dev
```
Wait for `Ready` and a line with `http://localhost:3000`. `Ctrl+click` that link (or type it in a browser).

Leave this terminal running. To stop the website later: click in that terminal and press `Ctrl+C`.

> Want this permanent instead of typing `$env:` each time? Create `apps/web/.env.local` containing
> `NEXT_PUBLIC_DEMO=1`. It is git-ignored.

### 6.3 Tour the site

| Page | What to try | What it shows |
|---|---|---|
| **Home** `/` | Read it | Links to every page |
| **Feed** `/feed` | Pick a persona (a real past shopper), click an item's "why" / trace | 20 recommendations and, per item, which retriever found it, its scores, and why it ranked there |
| **Preferences** `/preferences` | Click an example sentence | Gemini's parsed form shown as chips (max price, brands, wanted features) and the feed it produces |
| **Evaluation** `/evaluation` | Read the bars | Offline accuracy (NDCG@20, Recall@20) of every model, from simple to full system |
| **Simulation** `/simulation` | Read the charts | Replay of real shoppers step by step: how often the feed contained what they bought next |
| **About** `/about` | Read it | Summary of the method |

The header has a **Video Games / Electronics** switch (demo mode only). Clicks and hides in demo mode do not
change anything: the data is static.

Go back to the project root when done: `cd ..\..`

---

## 7. Already set up? Daily routine

You have done Parts 2-6 before. Each day:

1. Open VS Code in the project: `code $HOME\Documents\Code\OnlyFinds` (or File -> Open Recent).
2. Get the latest code: `git pull`
3. Open a terminal (`` Ctrl+` ``) and activate Python: `.venv\Scripts\Activate.ps1`
4. If `pyproject.toml` changed in the pull: `python -m pip install -e ".[dev]"`
5. If `apps/web/package-lock.json` changed: `cd apps\web; npm ci; cd ..\..`
6. Pick what to run:

| I want... | Needs bundle? | Commands |
|---|---|---|
| Just the website with sample data | No | Part 6.2 |
| Run the tests | No | `pytest -q` |
| Real backend on my laptop | **Yes** | Part 9 option A |
| Real backend + Postgres in Docker | **Yes** | Part 9 option B |
| Website using the real backend | **Yes** | Part 9, then Part 10 |
| Retrain / rebuild everything | No (it makes one) | Part 8 |

"Needs bundle" = you must have `artifacts\Video_Games\bundles\LATEST` (or the Electronics one). Check:
```powershell
Test-Path artifacts\Video_Games\bundles\LATEST
```
`True` = you have one. `False` = run Part 8 first (or copy the `artifacts/` folder from a machine that has it).

---

## 8. Build the data and models from scratch

This is the **offline pipeline**: it turns raw reviews into a trained, packaged recommender. You only need it
on a fresh machine, or when you change data, features or models.

**Before you start:**
- Activate the venv (Part 4.2). Stay in the project root.
- Expect **hours** in total per category, and several GB of disk. Steps print progress; let them finish.
- Only step 8.1 uses the internet. Everything after runs offline.
- Each step reads the previous step's output, so run them **in order**.
- Every command below builds **Video_Games**. For **Electronics**, add `--config configs/electronics.yaml`
  to every command from 8.2 on (8.1 has its own Electronics form).

### Why the data is split by time (read this once)
The reviews are sorted by date and cut into four windows:

```
older ─────────────────────────────────────────────────────────────▶ newer
|        W0: train models         | W1: train ranker | W2: tune/validate | W3: final test |
```

Models only ever learn from the past and are tested on the future, like real life. **W3 is the final exam: it is
used exactly once.** The script that touches W3 refuses to run twice for the same settings.

### 8.1 Download raw data (internet; large files)
```powershell
python pipelines/download.py --category Video_Games
```
```powershell
python pipelines/download.py --category Electronics --five-core
```
Output: `data/raw/*.gz` + `data/raw/checksums.json`. Video_Games is about 0.9 GB, Electronics about 0.65 GB.
Source: McAuley Lab (UCSD) public Amazon Reviews 2023 files.

### 8.2 Build the clean dataset
```powershell
python pipelines/build_dataset.py
```
Validates rows, removes duplicates, keeps reviews after the config's `start_date`, assigns W0-W3, flags "cold"
users/items (too little history). Output: `data/processed/Video_Games/` with `interactions.parquet`,
`items.parquet`, `splits.parquet`, `manifest.json`. Column meanings: `docs/data_dictionary.md`.

### 8.3 Baselines (the "dumb" models to beat)
```powershell
python scripts/eval_baselines.py
```
Scores random and "most popular" recommendations on W2. Output: `reports/Video_Games/{random,pop,pop_cat}_W2.json`.
Every real model must beat these.

### 8.4 Train and evaluate the retrievers
```powershell
python pipelines/train_retrieval.py
```
```powershell
python scripts/eval_retrieval.py
```
Trains five candidate sources on W0:
- **knn**: "people who bought X also bought Y" (item similarity)
- **mf**: matrix factorization (BPR), learns hidden "taste" numbers per user and item
- **tt**: two-tower neural net (PyTorch), user tower + item tower
- **pop**: popularity
- **sem**: MiniLM text embeddings of product titles (meaning similarity)

Output: `artifacts/Video_Games/retrieval/`, `reports/Video_Games/retrieval_W2.json`.
The `quotas:` line in the config says how many candidates each source contributes. It is already set from these
reports; change it only if a retrain gives clearly different results.

### 8.5 Train the ranker
```powershell
python pipelines/train_ranker.py
```
Builds features (time-safe: only data before the prediction moment), learns from W1, picks the best ranker type on
W2. Output: `artifacts/Video_Games/ranker/`, `reports/Video_Games/ranker*_W2.json`.

### 8.6 Choose the re-rank policy
```powershell
python scripts/eval_rerank.py
```
Tries diversity settings on W2 and writes the chosen one into `configs/policy.yaml`.

### 8.7 Package the bundle
```powershell
python pipelines/export_artifacts.py
```
Copies everything the API needs (processed data, retrievers, ranker, policy, MiniLM encoder) into
`artifacts/Video_Games/bundles/<version>/` with a sha256 fingerprint for every file, and writes `LATEST`.
The API refuses to start if any bundle file was changed afterwards. **Any change to models = re-run this step.**

### 8.8 Measure speed
```powershell
$env:OMP_NUM_THREADS=2; $env:OPENBLAS_NUM_THREADS=2; $env:MKL_NUM_THREADS=2; python scripts/bench_latency.py
```
Output: `reports/Video_Games/latency.json` (p50/p95 response times).

### 8.9 Preferences (Gemini) evaluation (optional, uses Gemini quota)
```powershell
python scripts/eval_prefs.py
```
```powershell
python scripts/eval_pref_blend.py
```
Without a key, it evaluates the rule-based fallback only. With a key, it calls Gemini (watch the daily cap; answers
are cached in `reports/prefs_cache.db`). Checks parse accuracy and resistance to prompt-injection sentences.

### 8.10 The final exam (W3) — once only
```powershell
python scripts/run_test_once.py
```
Evaluates the full ladder (random -> pop -> ... -> ranker -> rerank) on W3. It records itself in
`reports/Video_Games/test_runs.json` and **refuses to run again for the same config**. This repo already contains
those results, so on a clone it will refuse. `--force` overrides it and is logged: do not use it to "try again
until the number looks good" — that defeats the purpose of a test set.

### 8.11 Simulation + results page
```powershell
python -m onlyfinds.evaluation.simulator
```
```powershell
python scripts/make_results_md.py
```
The simulator replays real W3 sessions. `make_results_md.py` regenerates `RESULTS.md` from every report.
Never edit `RESULTS.md` by hand.

### 8.12 Refresh the website's demo files
```powershell
python scripts/export_demo.py
```
```powershell
python scripts/export_demo.py --config configs/electronics.yaml
```
Writes `apps/web/public/demo/{category}/*.json` from the real engine (and real Gemini parses if a key is set).

---

## 9. Run the backend API

Needs a bundle (Part 7 check). Pick **one** option.

### Option A: on your laptop (simplest; SQLite database file)
In a terminal with the venv active, project root:
```powershell
uvicorn onlyfinds.api.app:serve --factory --port 8000
```
It reads `.env`, loads the bundle (takes a little while: models load into memory), then prints
`Uvicorn running on http://127.0.0.1:8000`. Leave it running. `Ctrl+C` stops it.

To serve **Electronics** instead, start it like this:
```powershell
$env:ONLYFINDS_CONFIG="configs/electronics.yaml"; uvicorn onlyfinds.api.app:serve --factory --port 8000
```

### Option B: Docker (API + Postgres, closest to production)
Start Docker Desktop first, then in the project root:
```powershell
docker compose up --build
```
The first build takes several minutes. It starts a Postgres 16 database and the API, mounts `artifacts/` and
`reports/` read-only, and reads `GEMINI_*` and `ONLYFINDS_CONFIG` from your `.env`.
Stop: `Ctrl+C`, then `docker compose down`. (`docker compose down -v` also deletes the database's saved data.)

### Check it is alive
Open in a browser: <http://localhost:8000/api/v1/health>

Expected: `{"status":"ok","category":"Video_Games","engine":"ready"}`.
`"engine":"unavailable"` means no bundle was found: feeds will return 503 until you build one (Part 8).

Interactive API docs (auto-generated by FastAPI; you can click "Try it out" on every route):
<http://localhost:8000/docs>

---

## 10. Run the website against the live API

Keep the API from Part 9 running in terminal 1. Open terminal 2 (`+` in the terminal panel):
```powershell
cd apps\web
```
```powershell
$env:NEXT_PUBLIC_DEMO="0"; $env:NEXT_PUBLIC_API_BASE_URL="http://localhost:8000"; npm run dev
```
Open <http://localhost:3000>. Now:
- **Feed**: clicks and hides are real. Click a few items, the feed adapts on reload; hidden items disappear.
- **Preferences**: type your own sentence. With a Gemini key it is parsed live (max 10 per minute per visitor);
  without one you get a clear "disabled" status.
- No category switch in live mode: the site shows whatever category the API loaded (`ONLYFINDS_CONFIG`).

Production-style build instead of dev mode (faster pages, no hot reload):
```powershell
npm run build
```
```powershell
npm start
```
`NEXT_PUBLIC_*` values are baked in at **build** time, so set them before `npm run build`.

---

## 11. Talk to the API by hand

With the API running, try these in a terminal (PowerShell's `Invoke-RestMethod`, short `irm`). Every route lives
under `/api/v1`. Errors always look like `{"error": {"code": ..., "message": ...}}`.

```powershell
$api = "http://localhost:8000/api/v1"
```
List personas (real past shoppers you can recommend for):
```powershell
irm "$api/personas"
```
Feed for persona `p00`, 5 items:
```powershell
irm "$api/feed?user_id=p00&k=5" | Select-Object -ExpandProperty items
```
Feed tied to a session, so clicks count:
```powershell
$f = irm "$api/feed" -Method Post -ContentType "application/json" -Body '{"user_id":"p00","session_id":"my-test-1","k":5}'
```
```powershell
$f.items | Format-Table position, item_id, title
```
Why is each item there? (the trace)
```powershell
irm "$api/feed/$($f.request_id)/trace"
```
Click the first item, then ask again: the feed changes.
```powershell
$body = @{ session_id = "my-test-1"; type = "click"; item_id = $f.items[0].item_id } | ConvertTo-Json
```
```powershell
irm "$api/events" -Method Post -ContentType "application/json" -Body $body
```
Parse a plain-English preference (needs a Gemini key):
```powershell
irm "$api/preferences/parse" -Method Post -ContentType "application/json" -Body '{"text":"cheap wireless controller, not Logitech"}'
```
Other routes: `GET /items/{item_id}`, `GET /models` (which bundle is loaded), `GET /evaluation/summary`.

| Route | Method | Purpose |
|---|---|---|
| `/health` | GET | Is the API and database up, is a bundle loaded |
| `/personas` | GET | 20 sample shoppers |
| `/feed` | GET / POST | Recommendations (POST adds `session_id` and a preference `spec`) |
| `/feed/{request_id}/trace` | GET | Per-item explanation of a recent feed |
| `/events` | POST | Record `view` / `click` / `like` / `hide` / `dislike` |
| `/preferences/parse` | POST | Sentence -> validated preference spec (Gemini) |
| `/items/{item_id}` | GET | One product's details |
| `/models` | GET | Bundle version, config hash, ranker type, re-rank policy |
| `/evaluation/summary` | GET | Offline metrics shown on the Evaluation page |

---

## 12. Understand the code: one request, end to end

Follow one click through the system. Open each file as you read (`Ctrl+P`, type the name).

### 12.1 Website side
1. You open `/feed`. Next.js renders `apps/web/app/feed/page.tsx`.
2. On load it calls `getPersonas()` and then `getFeed(persona, sessionId)` from `apps/web/lib/api.ts`.
3. `lib/api.ts` checks `DEMO`: in demo mode it fetches `/demo/{category}/feed_p00.json`; otherwise it sends
   `POST http://localhost:8000/api/v1/feed`.
4. Items are drawn by `ItemCard` in `apps/web/app/components.tsx`. The "why" panel is `TraceDrawer`.
5. Clicking "hide" calls `sendEvent(...)` -> `POST /api/v1/events`, then refetches the feed.

### 12.2 API side (`src/onlyfinds/api/app.py`)
6. At startup, `create_app()` loads the config (`config.py`), connects the database (`db.py`) and builds an
   `Engine` from the bundle (`engine.py`). `bundle.py::verify` checks every file's sha256 first.
7. `post_feed()` validates the body (pydantic models `FeedBody`, `PreferenceSpec`), loads or creates the session
   (rebuilding it from the `events` table after a restart), then calls `feed()`.
8. `feed()` joins the persona's past history with this session's clicks, and calls `Engine.recommend(...)`.

### 12.3 Engine side (`src/onlyfinds/api/engine.py::recommend`)
9. **Retrieve**: each source in `retrieval/` (`item_knn.py`, `mf.py`, `two_tower.py`, `semantic.py`) returns its
   top items; `retrieval/merge.py` combines them by the config `quotas` and removes duplicates.
10. **Filter**: drop items already seen, hidden, without a title, or breaking preference hard rules
    (`preferences/apply.py`).
11. **Rank**: `features/build.py::build_matrix` turns each candidate into a row of numbers (the same function is
    used in training, so training and serving can never disagree); `ranking/ranker.py` scores them; the preference
    match is blended in with weight `pref_blend_w`.
12. **Re-rank**: `reranking/mmr.py` trades a little score for variety (caps per category and brand, skip near-
    duplicates).
13. A trace (what each stage did, timing per stage in `stage_ms`) is saved under the `request_id` and the feed is
    returned.

### 12.4 Preferences path
14. `POST /preferences/parse` -> `preferences/gemini_client.py::GeminiParser.parse`: checks length and the daily
    cap, looks in the cache, asks Gemini for JSON matching a schema, then **re-validates strictly**
    (`preferences/schema.py`, `validators.py`). If Gemini is off or fails, `preferences/rules.py` is a simple
    rule-based fallback.
15. The website shows the spec as removable chips and sends it back as `spec` in `POST /feed`.

### 12.5 Offline side (how the bundle came to exist)
- `data/` modules: load and split (`splits.py`), record provenance (`provenance.py`).
- `evaluation/protocol.py`: builds the "queries" (user + history + true next items) and runs metrics from
  `evaluation/metrics.py` (NDCG, recall, coverage, novelty, diversity) with bootstrap confidence intervals.
- `evaluation/simulator.py`: step-by-step replay of real sessions.

### 12.6 Where to read more
| Doc | Answers |
|---|---|
| `docs/architecture.md` | Diagram of the whole system |
| `docs/data_dictionary.md` | Every column in every data file |
| `docs/leakage_audit.md` | How the project avoids "peeking at the future" |
| `docs/model_card.md` | What the models are, how good, limits |
| `docs/threat_model.md` | Security: what could go wrong and the defenses |
| `docs/scaling_discussion.md` | What would change at real-company scale |
| `RESULTS.md` | All numbers |

**Suggested learning order:** Part 6 demo -> `docs/architecture.md` -> `apps/web/lib/api.ts` ->
`src/onlyfinds/api/app.py` -> `api/engine.py` -> one retriever (`retrieval/item_knn.py` is the simplest) ->
`ranking/ranker.py` -> `reranking/mmr.py` -> `evaluation/metrics.py` -> `preferences/`.

### 12.7 Debugging in VS Code (step through code line by line)
1. Click left of a line number in, say, `app.py` inside `post_feed` to set a red breakpoint.
2. `Ctrl+Shift+D` -> "create a launch.json file" -> **Python Debugger** -> **Module**, module name `uvicorn`.
   Then in the created `.vscode/launch.json` set `"args": ["onlyfinds.api.app:serve", "--factory", "--port", "8000"]`.
3. Press `F5`. Call the feed (Part 11). VS Code stops at your breakpoint; hover variables to see values; `F10` steps.

---

## 13. Tests and quality checks

Run these before every commit. They are exactly what CI (GitHub Actions, `.github/workflows/ci.yml`) runs.

Backend, project root, venv active:
```powershell
ruff check .
```
```powershell
pytest -q -m "not slow"
```
Website, inside `apps\web`:
```powershell
npm run lint
```
```powershell
$env:NEXT_PUBLIC_DEMO="1"; npm run build
```

What the test folders cover:

| Folder | Checks |
|---|---|
| `tests/unit/` | Config loading, dataset build, splits, features, metrics, retrieval, ranker, re-rank |
| `tests/integration/` | The API end to end on toy data: health, feeds, events, preferences. `test_gemini_live.py` is opt-in |
| `tests/security/` | Preference input hardening, commit guard |
| `tests/evaluation/` | Evaluation protocol, preference label sets |

Run one file or one test: `pytest tests/unit/test_metrics.py -q` or `pytest -k ndcg -q`.
VS Code: the beaker icon (Testing panel) can run tests with one click after "Configure Python Tests" -> pytest.

---

## 14. Making a change safely

1. Get latest: `git pull`.
2. Make a branch: `git switch -c fix/short-description`.
3. Edit code. Keep the app running in dev mode to see changes (website reloads by itself; restart uvicorn for
   Python changes, or add `--reload` to the uvicorn command while developing).
4. Run Part 13 checks.
5. If you changed anything that goes into the bundle (models, features, retrieval, policy, config): re-run the
   affected pipeline steps from Part 8 and `pipelines/export_artifacts.py`, otherwise the API keeps serving the old
   bundle (or refuses to start if files no longer match).
6. If you changed results: `python scripts/make_results_md.py` (never type numbers into `RESULTS.md`).
7. Commit with a Conventional Commit message: `git add -A`, then
   `git commit -m "fix: what changed and why"`. Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`.
8. Push: `git push -u origin fix/short-description`, then open a Pull Request on GitHub. CI must be green.

Never commit: `.env`, `data/`, `artifacts/`, `reports/prefs_cache.db`, `reports/*/prefs_checkpoint*.jsonl`
(`.gitignore` already blocks them; do not force-add them).

---

## 15. Deploy the demo website (Vercel)

The public demo is static (no backend, no keys), so it can be hosted free on Vercel.
1. Sign in at vercel.com with GitHub.
2. **Add New -> Project**, import the `OnlyFinds` repository.
3. **Root Directory**: `apps/web`.
4. **Environment Variables**: add `NEXT_PUBLIC_DEMO` = `1`. Add nothing secret.
5. **Deploy**. Vercel gives you a public URL. Every push to `main` redeploys.

---

## 16. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `running scripts is disabled on this system` | PowerShell policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, reopen terminal |
| `python` opens Microsoft Store / wrong version | venv not active | `.venv\Scripts\Activate.ps1`; check `python --version` = 3.12 |
| `requires a different Python: ... not in '<3.13,>=3.12'` | venv made with wrong Python | delete `.venv`, recreate with `py -3.12 -m venv .venv` |
| `ModuleNotFoundError: onlyfinds` | package not installed in this venv | `python -m pip install -e ".[dev]"` from project root |
| Script says file/folder not found | Running from wrong folder | `cd` to project root (the folder with `pyproject.toml`) |
| Health shows `"engine":"unavailable"`, feeds give 503 | No bundle | Part 8 (or copy `artifacts/` from a machine that has it) |
| API crashes at startup about bundle/manifest/sha256 | A bundle file changed after export | Re-run `python pipelines/export_artifacts.py` |
| Website shows `Failed to fetch` | API not running, wrong URL, or CORS | Start Part 9; check `NEXT_PUBLIC_API_BASE_URL`; site must be on `http://localhost:3000` (or add its address to `ONLYFINDS_CORS_ORIGINS`) |
| Website still shows demo data / no demo data | `NEXT_PUBLIC_DEMO` baked at build | Set it, then restart `npm run dev` or re-run `npm run build` |
| `Port 3000/8000 is already in use` | Old server still running | `Ctrl+C` in its terminal, or start on another port (`npm run dev -- -p 3001`, `--port 8001`) |
| Preferences say `disabled` | No Gemini key/model | Fill `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`, restart API |
| Preferences say rate limited (429) | 10 parses/min per visitor, or daily cap reached | Wait; daily cap is `GEMINI_MAX_CALLS_PER_DAY` |
| `run_test_once.py` refuses to run | W3 already evaluated for this config | Intended. Only use `--force` if you truly changed the system and accept it is logged |
| `docker compose` cannot connect | Docker Desktop not started | Start Docker Desktop, wait until it says running |
| Pipeline killed / very slow | Low RAM or disk | Close other apps; keep 15 GB free disk; run one category at a time |
| `git commit` rejected mentioning co-author | Commit guard hook | Remove AI attribution lines from the message |

---

## 17. Glossary

| Term | Meaning |
|---|---|
| **Recommender** | Software that suggests items a user will probably like |
| **Persona** | A real past shopper from the data, used as a sample user |
| **Session** | One visit; clicks/hides in it change the next feed |
| **Candidate** | A product that passed retrieval and may be shown |
| **Retrieval** | Fast first pass picking hundreds of candidates from the whole catalog |
| **Ranker** | Slower, smarter model that orders the candidates |
| **MMR re-rank** | Maximal Marginal Relevance: keeps the list relevant but varied |
| **Bundle** | Folder with every file the API needs, fingerprinted with sha256 |
| **Window (W0-W3)** | Time slices of the data: train, ranker-train, validate, test |
| **Leakage** | Accidentally using future data when training: makes results look better than reality |
| **NDCG@20** | Accuracy score that rewards putting the right items near the top of a 20-item list (0-1, higher better) |
| **Recall@20** | Share of the user's real next items that appear in the 20 shown |
| **Coverage / Novelty / ILD** | How much of the catalog gets shown / how un-obvious items are / how different items are from each other |
| **Cold user/item** | Too little history to learn from |
| **Embedding** | A list of numbers representing meaning; similar things get similar numbers |
| **Gemini** | Google's AI model; here only converts a sentence into a checked preference form |
| **Spec** | That checked preference form: max price, brands in/out, wanted features, etc. |
| **venv** | Project-private Python install |
| **API** | The backend's web address that the website calls for data |
| **CORS** | Browser rule controlling which websites may call an API |
| **CI** | Automatic checks GitHub runs on every push |
| **Parquet** | Compact column-based data file format |

---

## 18. Cheat sheet

Fresh setup (once):
```powershell
git clone https://github.com/Tarankit-Baraik/OnlyFinds.git
```
```powershell
cd OnlyFinds; py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1
```
```powershell
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu; python -m pip install -e ".[dev]"
```
```powershell
git config core.hooksPath scripts/hooks; Copy-Item .env.example .env; pytest -q
```
```powershell
cd apps\web; npm ci; cd ..\..
```

Every session:
```powershell
.venv\Scripts\Activate.ps1
```

Demo website (terminal in `apps\web`):
```powershell
$env:NEXT_PUBLIC_DEMO="1"; npm run dev
```

Backend API (project root; needs a bundle):
```powershell
uvicorn onlyfinds.api.app:serve --factory --port 8000
```
or with Postgres:
```powershell
docker compose up --build
```

Website on live API (terminal 2, in `apps\web`):
```powershell
$env:NEXT_PUBLIC_DEMO="0"; $env:NEXT_PUBLIC_API_BASE_URL="http://localhost:8000"; npm run dev
```

Checks before commit:
```powershell
ruff check .; pytest -q -m "not slow"
```
```powershell
cd apps\web; npm run lint; $env:NEXT_PUBLIC_DEMO="1"; npm run build; cd ..\..
```

Full pipeline, Video_Games (add `--config configs/electronics.yaml` for Electronics from step 2 on):
```powershell
python pipelines/download.py --category Video_Games
python pipelines/build_dataset.py
python scripts/eval_baselines.py
python pipelines/train_retrieval.py
python scripts/eval_retrieval.py
python pipelines/train_ranker.py
python scripts/eval_rerank.py
python pipelines/export_artifacts.py
python scripts/eval_prefs.py
python scripts/run_test_once.py
python -m onlyfinds.evaluation.simulator
python scripts/make_results_md.py
python scripts/export_demo.py
```

URLs: website <http://localhost:3000> · API health <http://localhost:8000/api/v1/health> ·
API docs <http://localhost:8000/docs>
