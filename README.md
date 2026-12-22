<img src="docs/readme/banner.webp" width="100%" alt="OnlyFinds. Great finds, and the why behind them. A map of 22,470 video game products as the model sees them. Orange rings mark 7 products one shopper reviewed, blue dots mark the 405 candidates found for them, and 20 glowing dots are the final picks, each linked to the closest product they reviewed.">

<div align="center">

# OnlyFinds

**A product recommender you can look inside.**<br>Pick a real shopper, or be one. You get 20 products and the reason each one made the list.

[![CI](https://github.com/Tarankit-Baraik/OnlyFinds/actions/workflows/ci.yml/badge.svg)](https://github.com/Tarankit-Baraik/OnlyFinds/actions/workflows/ci.yml) ![Python 3.12](https://img.shields.io/badge/python-3.12-5a69d8?labelColor=242424) ![5.4M Amazon interactions](https://img.shields.io/badge/Amazon_interactions-5.4M-5a69d8?labelColor=242424) ![LLM key optional](https://img.shields.io/badge/LLM_key-optional-5a69d8?labelColor=242424)

[Watch](#watch) • [Features](#what-it-does) • [Screens](#screens) • [Results](#results) • [Run it](#run-it) • [Docs](#docs)

</div>

<img src="docs/readme/strip-p00.svg" width="100%" alt="">

## Watch

**Promo**

https://github.com/user-attachments/assets/229dce4c-08d9-4f2e-9a49-f1b2fa7749bd

**Walkthrough**: Home • Discover • Why this pick • Preferences • Be the shopper • Evaluation • Simulation • Docs

https://github.com/user-attachments/assets/982842a0-76a4-4b5d-86ad-6366d9507b62

<img src="docs/readme/strip-p01.svg" width="100%" alt="">

## The problem

A recommender is easy to demo and hard to trust.

<table>
<tr>
<td width="33%" align="center" valign="top"><br>
<h3><img src="docs/readme/icons/bestseller.svg" width="26" align="absmiddle" alt="">&nbsp; Bestsellers often win</h3>
Similar items, matrix factorization and text similarity each scored below a plain bestseller list, in both datasets.
<br><br></td>
<td width="33%" align="center" valign="top"><br>
<h3><img src="docs/readme/icons/leak.svg" width="26" align="absmiddle" alt="">&nbsp; The future leaks in</h3>
Star averages in the data include later reviews. The <a href="docs/leakage_audit.md">audit</a> lists 13 traps like this, and tests guard 12 of them.
<br><br></td>
<td width="33%" align="center" valign="top"><br>
<h3><img src="docs/readme/icons/price.svg" width="26" align="absmiddle" alt="">&nbsp; Variety has a price</h3>
Mixing up the Video Games feed cost 5.6% of its ranking score. In Electronics the cost was over the limit, so mixing is off.
<br><br></td>
</tr>
</table>

## What it does

<table>
<tr>
<td width="33%" align="center" valign="top"><br>
<h3><img src="docs/readme/icons/gather.svg" width="26" align="absmiddle" alt="">&nbsp; Gathers candidates</h3>
Five models each rank up to 500 products. The ones weaker than bestsellers add no candidates, only clues for the ranker.
<br><br></td>
<td width="33%" align="center" valign="top"><br>
<h3><img src="docs/readme/icons/rank.svg" width="26" align="absmiddle" alt="">&nbsp; Ranks them</h3>
A trained ranker scores every candidate, using only what was known before that moment.
<br><br></td>
<td width="33%" align="center" valign="top"><br>
<h3><img src="docs/readme/icons/mix.svg" width="26" align="absmiddle" alt="">&nbsp; Keeps it varied</h3>
Limits per category and brand, no near-duplicates and a small boost for lesser-known products.
<br><br></td>
</tr>
<tr>
<td width="33%" align="center" valign="top"><br>
<h3><img src="docs/readme/icons/why.svg" width="26" align="absmiddle" alt="">&nbsp; Shows the why</h3>
Each pick lists its rank in all five models, its score and every change made after ranking.
<br><br></td>
<td width="33%" align="center" valign="top"><br>
<h3><img src="docs/readme/icons/words.svg" width="26" align="absmiddle" alt="">&nbsp; Reads plain words</h3>
Gemini turns a sentence into a checked list of wishes. It never picks products, and it resisted 15 of 15 injection tests.
<br><br></td>
<td width="33%" align="center" valign="top"><br>
<h3><img src="docs/readme/icons/learn.svg" width="26" align="absmiddle" alt="">&nbsp; Learns as you click</h3>
A like changes your next feed, and a hide removes the product at once. Nothing is retrained.
<br><br></td>
</tr>
</table>

<img src="docs/readme/strip-p02.svg" width="100%" alt="">

## Screens

| A shopper's feed | Why this pick |
|:---:|:---:|
| <img src="docs/readme/shot-feed.webp" alt="Feed for Person 2: 405 candidates found, with Super Mario 3D World, a Switch memory card, Mario Kart 8 and a Roblox gift card as the first four picks."> | <img src="docs/readme/shot-why.webp" alt="The panel behind the first pick: its rank in each of the five models, from 14 in the two-tower model to 228 in text similarity."> |
| **Preferences in plain words** | **Replay of real shopping trips** |
| <img src="docs/readme/shot-words.webp" alt="The sentence 'A gaming headset with a good microphone, budget friendly' turned into checked constraints: low price, microphone quality, gaming headset."> | <img src="docs/readme/shot-replay.webp" alt="Bar chart of the share of replayed shoppers whose next real product was in the feed, step by step, with the number of shoppers left at each step."> |

## Results

Models learn from the past and are scored once on a later period. OnlyFinds beats the strongest bestseller list in both categories.

<img src="docs/readme/results.webp" width="100%" alt="NDCG@20 on the test period, higher is better. Video Games: OnlyFinds 0.0405, two-tower model alone 0.0302, bestsellers by category 0.0293, bestsellers overall 0.0164, similar items 0.0084, text similarity 0.0078, matrix factorization 0.0046. Electronics: OnlyFinds 0.0176, two-tower 0.0141, bestsellers by category 0.0080, bestsellers overall 0.0070, similar items 0.0037, text similarity 0.0037, matrix factorization 0.0036.">

The scores look small because each shopper's next products are hidden among 22,470 (Video Games) or 75,128 (Electronics).

<details>
<summary><b>All the numbers</b></summary>

<br>

| Test period | Video Games | Bestsellers by category | Electronics | Bestsellers by category |
|---|---|---|---|---|
| Ranking quality, NDCG@20 | **0.0405** | 0.0293 | **0.0176** | 0.0080 |
| Next products found, Recall@20 | **9.2%** | 6.5% | **3.7%** | 1.9% |
| Share of the catalogue shown | **10.0%** | 0.9% | **7.3%** | 0.6% |
| Variety inside a feed, 0 to 1 | **0.670** | 0.603 | 0.629 | **0.673** |
| Shoppers scored | 3,962 | | 61,822 | |

| Also measured | Video Games | Electronics |
|---|---|---|
| Ranker before mixing, NDCG@20 | 0.0429 | 0.0176 (mixing is off) |
| Time to build a feed, p95, one request at a time | 11.9 ms | 17.7 ms |
| Time to build a feed, p95, 8 at a time (limit 150 ms) | 116 ms | 137 ms |
| Replay of 500 shoppers: next product was in the feed | 7.7% | 4.5% |
| Facts read correctly from a sentence, F1: Gemini / rules | **0.85** / 0.76 | **0.85** / 0.57 |

Times are measured inside the engine, without network or Gemini, on a 16-thread CPU. Confidence ranges, validation scores and ablations are in [RESULTS.md](RESULTS.md), which is generated from [`reports/`](reports).

</details>

<img src="docs/readme/strip-p03.svg" width="100%" alt="">

## How it works

```mermaid
flowchart LR
  A["Amazon Reviews 2023<br/>5.4M interactions"] --> B["Split by date<br/>train, tune, test"]
  B --> C["Five retrievers<br/>up to 500 each"] --> D["Filter<br/>seen, hidden, limits"] --> E["Trained<br/>ranker"] --> F["Mix<br/>variety, caps"] --> G["20 picks,<br/>each with a why"]
  P["Your words"] --> L["Gemini<br/>fills a form"] --> V["Strict check"] --> D
  G -- "like, click, hide" --> C
  G ~~~ S["&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"]
  classDef key fill:#5a69d8,stroke:#8592f0,color:#ffffff
  class G key
  style S fill:none,stroke:none
```

| Layer | Built with | Role |
|---|---|---|
| **Data** | <img src="https://cdn.simpleicons.org/duckdb/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;DuckDB<br><img src="https://cdn.simpleicons.org/apacheparquet/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;Parquet | Cleaning, splits by date and features as they stood at each moment |
| **Retrieval** | <img src="https://cdn.simpleicons.org/pytorch/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;PyTorch<br><img src="https://cdn.simpleicons.org/huggingface/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;MiniLM | Two-tower, matrix factorization, item-kNN, popularity and text similarity |
| **Ranking** | <img src="https://cdn.simpleicons.org/scikitlearn/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;scikit&#8209;learn<br><img src="docs/readme/icons/rank.svg" width="20" align="absmiddle" alt="">&nbsp;LightGBM | LambdaRank for Video Games, logistic regression for Electronics: the best on validation |
| **Service** | <img src="https://cdn.simpleicons.org/fastapi/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;FastAPI<br><img src="https://cdn.simpleicons.org/postgresql/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;Postgres | Feeds, traces and sessions; refuses to start if a model file was changed |
| **Web** | <img src="https://cdn.simpleicons.org/nextdotjs/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;Next.js<br><img src="https://cdn.simpleicons.org/typescript/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;TypeScript | A demo with saved results and a live mode on the engine |
| **LLM** | <img src="https://cdn.simpleicons.org/googlegemini/6b7ae8" width="20" align="absmiddle" alt="">&nbsp;Gemini | Optional. Reads preferences; every reply must pass a strict schema |

## Run it

The demo needs only Node.js 22: no data, no keys, no API.

```powershell
cd apps/web
npm install
$env:NEXT_PUBLIC_DEMO="1"; npm run dev
```

Open http://localhost:3000. On Linux and macOS the last line is `NEXT_PUBLIC_DEMO=1 npm run dev`.

<details>
<summary><b>Run the live engine: API, database and "You" mode</b></summary>

<br>

You need Docker and a model bundle in `artifacts/`, made by the pipeline in the next section. Without a bundle the API starts, but feeds return 503.

```powershell
cp .env.example .env
docker compose up --build
```

Then start the web app in live mode:

```powershell
cd apps/web
$env:NEXT_PUBLIC_DEMO="0"; npm run dev
```

To serve both categories from one process, see the [guide](docs/guide.md#web-app).

</details>

<details>
<summary><b>Build the models from raw data</b></summary>

<br>

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e ".[dev]"

python pipelines/download.py --category Video_Games
python pipelines/build_dataset.py
python pipelines/train_retrieval.py
python scripts/eval_retrieval.py
python pipelines/train_ranker.py
python scripts/eval_rerank.py
python pipelines/export_artifacts.py
```

For Electronics, download with `--category Electronics --five-core` and add `--config configs/electronics.yaml` to the other steps. The [guide](docs/guide.md#pipeline-commands-per-phase) has every command, including evaluation and the one-time test.

</details>

<details>
<summary><b>Turn on Gemini, run the tests</b></summary>

<br>

Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`. On the free tier Google may use what you send, so don't type personal data.

The tests use toy data and need no network:

```powershell
pytest -q
npm --prefix apps/web test
```

</details>

<img src="docs/readme/strip-p04.svg" width="100%" alt="">

## Docs

| Read | For |
|---|---|
| [Guide](docs/guide.md) | Every command, the web app's modes, deployment and Gemini notes |
| [Architecture](docs/architecture.md) | The path from raw data to a served feed |
| [Results](RESULTS.md) | Every score, with confidence ranges |
| [Leakage audit](docs/leakage_audit.md) | Each way the future could leak in, and what stops it |
| [Model card](docs/model_card.md) | How each model works and what it is not for |
| [Threat model](docs/threat_model.md) | Prompt injection, key safety, tampered models |
| [Data dictionary](docs/data_dictionary.md) • [Scaling](docs/scaling_discussion.md) | Every file and column; what changes at a larger size |

<details>
<summary><b>Repository map</b></summary>

<br>

| Path | Purpose |
|---|---|
| `src/onlyfinds/data/`, `features/` | Loading, splits by date and point-in-time features |
| `src/onlyfinds/retrieval/` | The five retrievers and the merge |
| `src/onlyfinds/ranking/`, `reranking/` | Trained ranker, then variety and caps |
| `src/onlyfinds/preferences/` | Gemini client, strict schema, rule-based baseline |
| `src/onlyfinds/evaluation/` | Metrics, baselines, one-time test guard, replay |
| `src/onlyfinds/api/`, `bundle.py` | FastAPI service and verified model bundles |
| `pipelines/`, `scripts/`, `configs/` | Training steps, evaluation runs, one config per category |
| `apps/web/` | Next.js app; `public/demo/` holds the saved results |
| `reports/`, `tests/` | Evaluation output and tests |
| `docs/readme/` | This page's images, with the scripts for the banner, chart and strips |

</details>

## Limits

- Every score is offline. A product the shopper never came across counts as a miss, even if they would have loved it.
- Nothing here shows an effect on sales, clicks or retention.
- A review stands in for a purchase.
- The Electronics data only keeps shoppers and products with 5 or more ratings over the full timeline, so its selection knows a little of the future. Video Games doesn't have this flaw.

<br>

<div align="center">
<sub>The strips on this page are data: one demo shopper each, with their candidates in the order they were retrieved. The tall marks are the 20 that reached the feed.<br>Data: <a href="https://amazon-reviews-2023.github.io/">Amazon Reviews 2023</a>, McAuley Lab, UC San Diego. Product names and photos belong to their owners. Not affiliated with Amazon.</sub>
</div>
