// Knowledge base, assembled at build time from the project's own docs (the source of truth). Server only.
// Articles quote doc sections verbatim; the short connecting text below only links and orients.
import { readFileSync } from "node:fs";
import path from "node:path";
import { Marked, type Renderer, type Tokens } from "marked";

const ROOT = path.join(process.cwd(), "..", ".."); // apps/web -> repo root

type Part = { file: string; section?: string[]; whole?: boolean; dropMermaid?: boolean } | { md: string };
export type ArticleMeta = { slug: string; letter: string; title: string; group: string; summary: string; related: string[] };
type ArticleDef = ArticleMeta & { parts: Part[] };
export type Toc = { id: string; text: string; depth: number }[];

const DOC_LINKS: Record<string, string> = {
  "guide.md": "/docs/overview",
  "architecture.md": "/docs/architecture",
  "data_dictionary.md": "/docs/data-dictionary",
  "leakage_audit.md": "/docs/leakage-audit",
  "model_card.md": "/docs/model-card",
  "threat_model.md": "/docs/threat-model",
  "scaling_discussion.md": "/docs/scaling",
  "RESULTS.md": "/docs/evaluation-protocol",
  "API_INTEGRATION_MAP.md": "/docs/api",
};

const ARTICLES: ArticleDef[] = [
  {
    slug: "overview", letter: "A", group: "Overview", title: "Project overview",
    summary: "What OnlyFinds does, why it exists, and what is implemented.",
    related: ["architecture", "dataset", "evaluation-protocol"],
    parts: [
      { md: "OnlyFinds is a complete recommender stack rather than a single model: several retrievers propose candidates, filters remove what must not be shown, a learned ranker orders the rest, and a re-ranker balances relevance against diversity. Every served item carries a trace, and every number is an offline result with its protocol stated. The text below is quoted from the project guide." },
      { file: "docs/guide.md", section: ["# OnlyFinds guide"] },
      { file: "docs/guide.md", section: ["## Architecture"] },
      { md: "## Capabilities\n\n- **Feed serving** over a verified artifact bundle: `POST /api/v1/feed` for an anonymized persona, a session and an optional preference spec.\n- **Per-item traces**: retrieval ranks per source, ranker score, novelty boost, diversity penalty and MMR score (`GET /api/v1/feed/{request_id}/trace`).\n- **Session feedback**: `view`, `click`, `like`, `unlike`, `hide`, `dislike` events persisted to the database; clicks and likes join the history, hides and dislikes filter at once.\n- **Natural-language preferences**: Gemini fills a strict schema; the engine applies it as filters, a semantic query and score boosts.\n- **Offline evaluation** on a chronological split with bootstrap confidence intervals, a one-time test window, and a replay simulation.\n- **Your own session**: a visitor picks a session id, browses the catalogue (`GET /api/v1/items`) and gets a cold-start feed that personalizes from their own likes and clicks.\n- **Web app** with a static demo mode and a live mode for both categories (this site)." },
      { md: "## Motivation and objectives\n\nMost recommender demos show one model and a headline number. OnlyFinds shows the whole path instead:\n\n- **Leakage-aware data contracts:** chronological windows, as-of features, and a test window that can be run only once per config.\n- **A real multi-stage stack:** several retrievers, a learned ranker and a diversity re-ranker, each chosen on validation data by a pre-set rule.\n- **Explainable serving:** every served item carries its retrieval ranks, scores and re-ranking adjustments.\n- **Session feedback:** clicks and likes change the next feed; hides and dislikes filter at once; events persist.\n- **An LLM with a hard boundary:** Gemini only fills a strict schema. It never retrieves, ranks or sees other users' data.\n- **Honest numbers:** offline metrics with confidence intervals and baselines; no claims of business impact.\n\n## Technology\n\n| Layer | Stack |\n|---|---|\n| Data and models | Python 3.12, DuckDB, NumPy, SciPy, PyTorch, sentence-transformers (MiniLM), LightGBM, scikit-learn, PyArrow |\n| Serving | FastAPI, Uvicorn, Pydantic, SQLAlchemy, SQLite or Postgres 16, google-genai (Gemini) |\n| Web | Next.js 16, React 19, TypeScript, Tailwind CSS 4, marked (docs), Mermaid (diagrams) |\n| Quality | pytest (toy data through the real pipeline), node:test for the web data layer, ESLint, ruff, GitHub Actions |\n\nWhat is implemented and what is only proposed is listed under [limitations and future work](/docs/limitations)." },
      { file: "docs/guide.md", section: ["## Quickstart (API + Postgres)"] },
      { file: "docs/guide.md", section: ["## Web app"] },
    ],
  },
  {
    slug: "dataset", letter: "B", group: "Overview", title: "Dataset and provenance",
    summary: "Amazon Reviews 2023 (McAuley Lab, UCSD): the two categories, how they differ, and their limits.",
    related: ["data-dictionary", "leakage-audit", "limitations"],
    parts: [
      { md: "The data is **Amazon Reviews 2023**, published by the McAuley Lab at UC San Diego. A review is treated as an interaction between a reviewer and a product (`parent_asin`); product metadata supplies titles, categories, store (used as the brand) and price. Two categories are built, each with its own config, processed directory, bundle and reports. The provenance notes below are quoted from the data dictionary." },
      { file: "docs/data_dictionary.md", section: ["# Data dictionary"] },
      { md: "## Category differences\n\n| | Video_Games | Electronics |\n|---|---|---|\n| Role | development category | final category |\n| Source | full raw reviews + meta | UCSD 5-core ratings CSV + meta filtered to 5-core items |\n| Start date | 2019-01-01 | 2021-01-01 |\n| Config | `configs/default.yaml` | `configs/electronics.yaml` |\n| Retrieval quotas (P3 gate) | two-tower 300, popularity 200 | two-tower 500 |\n| Shipped ranker | LightGBM lambdarank | logistic regression (best on W2) |\n| Re-ranking | MMR, λ 1.0, category cap 2 | disabled (no policy within 5% NDCG loss) |\n\nThese decisions are recorded in `handoff.md` and `PROGRESS.md`; the numbers behind them are in [RESULTS.md](RESULTS.md). All_Beauty was dropped (only 51 W2 evaluation users).\n\n## Data selection and preprocessing\n\nOne interaction is kept per (user, item): the earliest on or after the start date. Leaky metadata (average rating, rating count, bought-together) and later-accruing review fields (helpful votes) are never read. Images, review text and videos are dropped, which is why the web app shows no product images. Details per file are in the [data dictionary](data_dictionary.md); the controls are in the [leakage audit](leakage_audit.md)." },
    ],
  },
  {
    slug: "data-dictionary", letter: "C", group: "Overview", title: "Data dictionary",
    summary: "Every processed file and column: interactions, items, splits and the manifest.",
    related: ["dataset", "methodology", "leakage-audit"],
    parts: [
      { md: "Processed data lives in `data/processed/{category}/` and is built by `pipelines/build_dataset.py`. **Identifiers:** `user_id` is the raw reviewer id and never leaves the bundle; the API exposes anonymized persona ids (`p00`, `p01`, ...) only. `parent_asin` is the item key everywhere, including `item_id` in API responses. The tables below are quoted from `docs/data_dictionary.md`." },
      { file: "docs/data_dictionary.md", section: ["## data/processed/interactions.parquet"] },
      { file: "docs/data_dictionary.md", section: ["## data/processed/items.parquet"] },
      { file: "docs/data_dictionary.md", section: ["## data/processed/splits.parquet"] },
      { file: "docs/data_dictionary.md", section: ["## data/processed/manifest.json"] },
    ],
  },
  {
    slug: "methodology", letter: "D", group: "Method", title: "Methodology",
    summary: "From raw reviews to a served feed: preparation, chronological splits, training, serving.",
    related: ["evaluation-protocol", "retrieval", "ranking"],
    parts: [
      { md: "## Stages\n\n1. **Data preparation**: download raw reviews and metadata, validate, de-duplicate, assign time windows ([data dictionary](data_dictionary.md)).\n2. **Chronological split**: W0 trains retrieval, W1 provides ranker labels, W2 validates and tunes, W3 tests once ([evaluation protocol](RESULTS.md)).\n3. **Candidate generation**: five retrievers trained on W0 ([retrieval models](/docs/retrieval)).\n4. **Filtering**: seen items, session-hidden items, items without a title, and preference hard constraints.\n5. **Ranking**: a learned ranker over shared features ([ranking and re-ranking](/docs/ranking)).\n6. **Re-ranking**: MMR with category and brand caps, chosen on W2 by a pre-set rule.\n7. **Serving**: a sha256-verified bundle behind FastAPI, with per-item traces and session feedback ([architecture](architecture.md)).\n\nLeakage prevention runs through every stage; each trap and its test is listed in the [leakage audit](leakage_audit.md).\n\n## Design contracts\n\nQuoted from `docs/architecture.md`:" },
      { file: "docs/architecture.md", section: ["# Architecture"], dropMermaid: true },
      { file: "docs/guide.md", section: ["## Pipeline commands (per phase)"] },
    ],
  },
  {
    slug: "retrieval", letter: "E", group: "Method", title: "Retrieval models",
    summary: "Item-kNN, BPR-MF, two-tower, popularity and MiniLM semantic retrieval, and how they combine.",
    related: ["ranking", "evaluation-protocol", "model-card"],
    parts: [
      { md: "Each retriever ranks up to `N_candidates` = 500 vocabulary items per user. Their lists are merged with **per-source quotas**: a source that does not beat popularity at Recall@300 on W2 gets quota 0, yet its rank and score still reach the ranker as features. Model descriptions are quoted from the model card." },
      { file: "docs/model_card.md", section: ["## Retrieval (trained on W0)"] },
      { md: "## Measured recall (W2)\n\nVideo_Games, from RESULTS.md:" },
      { file: "RESULTS.md", section: ["## Video_Games", "### Retrieval (W2)"] },
      { md: "Electronics, from RESULTS.md:" },
      { file: "RESULTS.md", section: ["## Electronics", "### Retrieval (W2)"] },
    ],
  },
  {
    slug: "ranking", letter: "F", group: "Method", title: "Ranking and re-ranking",
    summary: "Candidate merging, LightGBM lambdarank, preference blending, MMR and category/brand caps.",
    related: ["retrieval", "preferences", "evaluation-protocol"],
    parts: [
      { md: "## Candidate merging\n\nPer-source lists are merged by quota, round-robin over the sources that have one, de-duplicated and capped at 500 (`retrieval/merge.py`). Each candidate keeps its 0-based rank and score in every source, which is what the trace shows as \"retrieval rank\".\n\n## Filtering\n\nBefore ranking, the engine drops items without a title, items the session hid or disliked, and (with a preference spec) items that violate a hard constraint. History items never enter retrieval, so they cannot be recommended again." },
      { file: "docs/model_card.md", section: ["## Ranker"] },
      { md: "Validation results that selected the ranker (Video_Games, from RESULTS.md):" },
      { file: "RESULTS.md", section: ["## Video_Games", "### Ranker (W2, NDCG@20)"] },
      { md: "## Preference blending\n\nWith a preference spec, the ranker score is scaled to 0-1 and combined with the cosine match between each item and the preference text, plus attribute boosts:\n\n```\nscore = unit(ranker_score) + pref_blend_w * match + boost\n```\n\n`pref_blend_w` = 0.3 for both categories, chosen on W2 by a pre-set rule (maximum intent-match@20 within 5% NDCG@20 loss). The trace reports `preference_match` per item." },
      { file: "RESULTS.md", section: ["## Video_Games", "### Preference blend weight (W2, 1000 queries, gemini (gemini-3.5-flash-lite, prompt v2) specs, labels reviewed: True)"] },
      { file: "docs/model_card.md", section: ["## Re-ranking"] },
      { md: "The objective, from `reranking/mmr.py`:\n\n```\nscore_i = lam * (rel_norm_i + novelty_w * novelty_norm_i) - (1 - lam) * max_cos(i, selected)\n```\n\nEvery adjustment (novelty boost, diversity penalty, near-duplicate drops, relaxed caps) is written to the per-item trace.\n\n## Re-rank policy selection (W2)\n\nVideo_Games:" },
      { file: "RESULTS.md", section: ["## Video_Games", "### Re-ranking (W2)"] },
      { md: "Electronics:" },
      { file: "RESULTS.md", section: ["## Electronics", "### Re-ranking (W2)"] },
    ],
  },
  {
    slug: "preferences", letter: "F", group: "Method", title: "Natural-language preferences",
    summary: "How Gemini turns text into a validated spec, and how the engine uses it.",
    related: ["ranking", "threat-model", "api"],
    parts: [
      { md: "The parser converts a sentence into a `PreferenceSpec` (schema version 1): intent categories; hard limits (max price, min average rating, brands to include or exclude); a price preference; desired aspects with importance; use cases; negations; a retrieval text; ambiguities; and a confidence. Strict server-side validation rejects any extra field. The engine applies hard limits as filters, sends the retrieval text to the semantic source, and blends the match into ranking." },
      { file: "docs/model_card.md", section: ["## Preference parser"] },
      { md: "## Measured parser quality\n\nVideo_Games, from RESULTS.md:" },
      { file: "RESULTS.md", section: ["## Video_Games", "### Preference parsing"] },
      { file: "docs/guide.md", section: ["## Gemini free tier notes"] },
    ],
  },
  {
    slug: "architecture", letter: "G", group: "Method", title: "System architecture",
    summary: "Offline pipeline, serving API, database, frontend, and the request and feedback lifecycles.",
    related: ["methodology", "api", "threat-model"],
    parts: [
      { md: "## High-level architecture\n\nFrom `docs/architecture.md`:" },
      { file: "docs/architecture.md", section: ["# Architecture"] },
      { md: "## Recommendation request lifecycle\n\nTraced from `api/app.py` and `api/engine.py`:\n\n```mermaid\nsequenceDiagram\n  participant W as Web app\n  participant A as FastAPI /api/v1\n  participant D as Database\n  participant E as Engine\n  W->>A: POST /feed {user_id, session_id, k, spec?}\n  A->>A: validate body and spec (extra fields rejected)\n  A->>D: load session events (first use after a restart)\n  A->>D: bind session to persona (first binding wins)\n  A->>E: recommend(history + session clicks, hidden, k, spec)\n  E->>E: retrieve 5 sources, merge with quotas\n  E->>E: features, filter, rank, preference blend\n  E->>E: MMR re-rank with caps\n  E-->>A: items + trace\n  A-->>W: {request_id, items, stage_ms}\n  W->>A: GET /feed/{request_id}/trace\n  A-->>W: per-item trace (kept for the last 1,000 requests)\n```\n\n## Feedback lifecycle\n\n```mermaid\nsequenceDiagram\n  participant W as Web app\n  participant A as FastAPI /api/v1\n  participant D as Database\n  W->>A: POST /events {session_id, type, item_id}\n  A->>D: insert event row\n  A->>A: click or like: append to session history\n  A->>A: unlike: remove it from the history\n  A->>A: hide or dislike: add to hidden set\n  A-->>W: {ok, history_len, hidden}\n  W->>A: POST /feed (same session)\n  Note over A: history items leave the feed; hidden items are filtered\n```\n\n## Database\n\nTwo tables (`db.py`): `sessions` (session_id, persona_id, created_at) and `events` (id, session_id, type, item_id, created_at). SQLite by default, Postgres 16 under Docker Compose. Sessions rebuild from events after an API restart. The preference parser keeps its own cache and daily call counter.\n\n## Frontend\n\n```mermaid\nflowchart LR\n  U[Browser] --> N[Next.js app]\n  N -->|NEXT_PUBLIC_DEMO=1| J[(public/demo/category/*.json)]\n  N -->|live| A[FastAPI /api/v1]\n  A --> E[Engine + bundle]\n  A --> D[(sessions, events)]\n  A --> G[Gemini parser]\n```\n\nAll data access goes through `apps/web/lib/api.ts`, which holds every demo/live branch. Live mode never falls back to demo data; the header shows API and engine status from `/health`." },
    ],
  },
  {
    slug: "evaluation-protocol", letter: "H", group: "Method", title: "Evaluation protocol",
    summary: "Windows W0-W3, model selection, baselines, metrics, confidence intervals and the one-time test.",
    related: ["methodology", "leakage-audit", "limitations"],
    parts: [
      { md: "## Windows\n\nInteractions are cut by timestamp quantiles 0.60, 0.75 and 0.875 into four windows. A timestamp equal to a cutoff goes to the later window.\n\n| Window | Role |\n|---|---|\n| W0 | trains the retrievers; defines the item vocabulary |\n| W1 | labels for the learned ranker |\n| W2 | validation: model, quota, policy and blend-weight selection |\n| W3 | final test, run once per config hash (`scripts/run_test_once.py`) |\n\nPrediction time is a window start; features and histories use only earlier rows. Evaluation ranks the full vocabulary minus each user's history, for warm users (at least 3 interactions in earlier windows).\n\n## Model selection and baselines\n\nEvery choice (retrieval quotas, ranker family, re-rank policy, preference blend weight) is made on W2 by a rule written down before the run. Random, popularity and category-weighted popularity are the baselines.\n\n## Metrics and uncertainty\n\nRecall, precision, NDCG, MAP and hit rate at K = 10, 20, 50, plus MRR, coverage, Gini, novelty, category entropy and intra-list diversity. Confidence intervals are bootstrap 95% intervals over users (1,000 resamples).\n\n## Final test restriction\n\nW3 needs an explicit guard, and a second W3 run with the same config hash is refused (`claim_test_run`); a forced re-run is logged in `reports/{category}/test_runs.json`. Results below were produced once." },
      { file: "RESULTS.md", section: ["## Video_Games", "### Model ladder (W3, test window, evaluated once)"] },
      { file: "RESULTS.md", section: ["## Electronics", "### Model ladder (W3, test window, evaluated once)"] },
      { md: "## Reproducibility\n\nEvery report carries provenance: config hash, data manifest hash, bundle version, git commit and seed (42). `RESULTS.md` is generated from `reports/*/*.json` by `scripts/make_results_md.py`; no metric is typed by hand. The full per-phase commands are on the [methodology](/docs/methodology) page." },
    ],
  },
  {
    slug: "model-card", letter: "I", group: "Assurance", title: "Model card",
    summary: "The retrieval, ranking, re-ranking and parsing models, with intended use and limits.",
    related: ["retrieval", "ranking", "limitations"],
    parts: [{ file: "docs/model_card.md", whole: true }],
  },
  {
    slug: "leakage-audit", letter: "J", group: "Assurance", title: "Leakage audit",
    summary: "Each way future data could leak into training or evaluation, its control and its test.",
    related: ["evaluation-protocol", "data-dictionary", "dataset"],
    parts: [{ file: "docs/leakage_audit.md", whole: true }],
  },
  {
    slug: "threat-model", letter: "K", group: "Assurance", title: "Threat model",
    summary: "Assets, threats and the protections implemented in the API, parser and web app.",
    related: ["preferences", "architecture", "api"],
    parts: [{ file: "docs/threat_model.md", whole: true }],
  },
  {
    slug: "scaling", letter: "L", group: "Outlook", title: "Scaling discussion",
    summary: "What would change at 10-100x catalog, users or traffic. Design reasoning, not measured.",
    related: ["architecture", "limitations"],
    parts: [{ file: "docs/scaling_discussion.md", whole: true }],
  },
  {
    slug: "limitations", letter: "M", group: "Outlook", title: "Limitations and future work",
    summary: "What the results do not show, and what is proposed but not implemented.",
    related: ["evaluation-protocol", "scaling", "model-card"],
    parts: [
      { file: "RESULTS.md", section: ["## Limitations"] },
      { file: "docs/model_card.md", section: ["## Intended use and limits"] },
      { md: "## Implemented vs proposed\n\n**Implemented:** the full offline pipeline for two categories, the serving API with traces and sessions, the Gemini parser with strict validation, the one-time W3 evaluation and replay simulation, and this web app in demo and live modes.\n\n**Proposed only (not implemented):** everything in the [scaling discussion](scaling_discussion.md), such as an ANN index, a feature store with point-in-time joins, an event stream with a session cache, and multi-worker parse budgets. Nothing there is measured.\n\n**Known gaps in the web app:** rating aggregates are absent from the data, so they are not shown (product photos are the dataset meta's own image URLs, loaded from Amazon's CDN for display only); the replay simulation is reported as aggregates (no per-session timelines are stored); there is no end-user authentication (out of scope in the [threat model](threat_model.md))." },
    ],
  },
  {
    slug: "api", letter: "", group: "Reference", title: "API reference",
    summary: "Every endpoint, its schema, and how the web app uses and handles it.",
    related: ["architecture", "threat-model"],
    parts: [{ file: "API_INTEGRATION_MAP.md", whole: true }],
  },
];

export const GROUPS = ["Overview", "Method", "Assurance", "Outlook", "Reference"];

function read(file: string): string {
  try {
    // read at build time only (pages are prerendered); keep the repo out of the server file trace
    return readFileSync(/*turbopackIgnore: true*/ path.join(ROOT, file), "utf-8").replace(/\r\n/g, "\n");
  } catch {
    throw new Error(`Knowledge base source ${file} not found under ${ROOT}; build from a full checkout of the repo.`);
  }
}

// Lines of `section` (a heading path, outer first) up to the next heading of the same or higher level.
// A document title ("# ...") yields only its preamble, up to the first heading of any level.
function extract(file: string, sectionPath: string[]): string {
  let lines = read(file).split("\n");
  for (const h of sectionPath) {
    const level = h.indexOf(" ");
    const start = lines.findIndex((l) => l.trim() === h);
    if (start < 0) throw new Error(`Section "${h}" not found in ${file}`);
    const rest = lines.slice(start + 1);
    const end = rest.findIndex((l) => /^#+ /.test(l) && (level === 1 || l.indexOf(" ") <= level));
    lines = [lines[start], ...(end < 0 ? rest : rest.slice(0, end))];
  }
  return lines.join("\n");
}

function partMarkdown(p: Part): string {
  if ("md" in p) return p.md;
  const where = p.section ?? [];
  let md = p.whole ? read(p.file) : extract(p.file, where);
  if (p.dropMermaid) md = md.replace(/```mermaid[\s\S]*?```\n?/g, "");
  if (p.whole || where.at(-1)?.startsWith("# ")) return md.replace(/^# .*\n/, ""); // the page has its own title
  // a nested section names its parent, e.g. "Retrieval (W2) · Video_Games"
  if (where.length > 1) return md.replace(/^#+ (.*)\n/, `### $1 · ${where[0].replace(/^#+ /, "")}\n`);
  return md;
}

const slugify = (s: string) => s.toLowerCase().replace(/<[^>]+>/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const escapeHtml = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

function render(md: string): { html: string; toc: Toc } {
  const toc: Toc = [];
  const used = new Map<string, number>();
  const marked = new Marked({
    gfm: true,
    renderer: {
      heading(this: Renderer, { tokens, depth, text }: Tokens.Heading) {
        const inner = this.parser.parseInline(tokens);
        const base = slugify(text) || "section";
        const n = used.get(base) ?? 0;
        used.set(base, n + 1);
        const id = n ? `${base}-${n + 1}` : base;
        if (depth <= 3) toc.push({ id, text: inner.replace(/<[^>]+>/g, ""), depth });
        return `<h${depth} id="${id}">${inner}</h${depth}>\n`;
      },
      html({ text }: Tokens.HTML | Tokens.Tag) {
        return escapeHtml(text); // raw HTML in a doc is shown as text, never injected
      },
      code({ text, lang }: Tokens.Code) {
        if (lang === "mermaid") return `<div class="mermaid-block"><pre class="mermaid" data-src="${escapeHtml(text)}">${escapeHtml(text)}</pre></div>\n`;
        return `<pre><code>${escapeHtml(text)}</code></pre>\n`;
      },
      link(this: Renderer, { href, tokens }: Tokens.Link) {
        const inner = this.parser.parseInline(tokens);
        if (/^https?:\/\//.test(href)) return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${inner}</a>`;
        if (href.startsWith("/")) return `<a href="${escapeHtml(href)}">${inner}</a>`;
        const target = DOC_LINKS[href.split("#")[0].split("/").pop() ?? ""];
        return target ? `<a href="${target}">${inner}</a>` : inner; // repo-only files have no page here
      },
    },
  });
  const html = marked.parse(md, { async: false });
  return { html, toc };
}

const metaOf = (a: ArticleDef): ArticleMeta => ({
  slug: a.slug, letter: a.letter, title: a.title, group: a.group, summary: a.summary, related: a.related,
});
export const articles: ArticleMeta[] = ARTICLES.map(metaOf);

export function getArticle(slug: string) {
  const def = ARTICLES.find((a) => a.slug === slug);
  if (!def) return null;
  return { ...metaOf(def), ...render(def.parts.map(partMarkdown).join("\n\n")) };
}

export type SearchEntry = ArticleMeta & { text: string };
export function searchIndex(): SearchEntry[] {
  return ARTICLES.map((a) => ({
    ...metaOf(a),
    text: getArticle(a.slug)!.html.replace(/<[^>]+>/g, " ").replace(/&[a-z]+;/g, " ").replace(/\s+/g, " ").trim(),
  }));
}
