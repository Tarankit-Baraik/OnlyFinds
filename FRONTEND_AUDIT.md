# Frontend audit (apps/web, before the redesign)

Audited 2026-12-08 against `main` at `4a53b06`. Sources read: README, PROGRESS, handoff, RESULTS, all of `docs/`,
`src/onlyfinds/api/{app,engine}.py`, `preferences/{schema,gemini_client}.py`, `reranking/mmr.py`, `db.py`,
`scripts/export_demo.py`, every page under `apps/web/app/`, `lib/api.ts`, the demo fixtures and the report JSON.

## Stack

- Next.js 16.4.6 (App Router, `cacheComponents: true`, `partialPrefetching: true`), React 19.3, TypeScript strict,
  Tailwind 4.3 via `@tailwindcss/turbopack`. ESLint 9 with `eslint-config-next`. No test runner, no UI library.
- No fonts loaded (globals.css sets Arial; `--font-geist-*` variables are referenced but never defined).
- Dark mode only through `prefers-color-scheme`; no toggle.

## Pages

| Route | What it does | Data |
|---|---|---|
| `/` | Three paragraphs and links | none |
| `/feed` | Persona `<select>`, 20-item grid, Click / Hide / Why? per card, raw trace drawer | personas, feed, trace, events |
| `/preferences` | Textarea, Parse, removable chips, "Show feed with these preferences" | parse, feed with spec |
| `/evaluation` | One SVG bar chart (NDCG@20) and a table per window | `/evaluation/summary` |
| `/simulation` | Bar chart of hit rate per step and a bullet list | `simulation` from the summary |
| `/about` | Three paragraphs | none |

## Data layer (`lib/api.ts`)

- `DEMO = NEXT_PUBLIC_DEMO === "1"`; `BASE = NEXT_PUBLIC_API_BASE_URL ?? http://localhost:8000`.
- One `api()` helper (GET without body, POST with JSON) that throws `Error(error.message)` on non-2xx.
- Demo reads `/demo/{category}/{file}` with the category from `localStorage` (`onlyfinds.category`); switching
  reloads the page. Demo never calls the API or Gemini.
- Demo fixtures are produced by `scripts/export_demo.py` through the real API (TestClient), so shapes match live:
  `personas.json` (5 personas), `feed_pNN.json` (feed + `trace`), `prefs.json` (12 example sentences with the stored
  parse and a 12-item feed for p00, no trace), `evaluation.json` (`{category, reports[]}`), `simulation.json`.

## Backend contract (verified in code)

- `/health` returns `{status, category, engine: ready|unavailable}`, or 503 `db_unavailable`.
- Feeds, traces, items, personas and models return 503 `unavailable` without a bundle.
- A session binds to the first persona it is used with (atomic, first binding wins) and stays bound.
- `click`/`like` join the session history (the item then leaves the feed, history is excluded); `hide`/`dislike`
  add to the hidden set; `view` is stored only.
- `/preferences/parse` statuses: `ok`, `invalid_input`, `disabled`, `quota_exhausted`, `upstream_error`, `timeout`,
  `blocked`, `schema_invalid`; HTTP 429 after 10 calls per minute per IP.
- `/items/{id}` returns the same five fields as a feed item: `item_id, title, category, store, price`. The data has
  no images or ratings (dropped at build time: `docs/data_dictionary.md`).
- `/evaluation/summary` returns only NDCG@20 and Recall@20 means per report, plus the simulation report.

## Defects found

1. **Persona switch serves the wrong persona (live).** `/feed` keeps one session id for the whole page. The backend
   binds a session to its first persona, so after switching personas the API keeps returning the first persona's
   feed while the selector shows the new one.
2. **Preferences ignore the shopper.** The preference feed is requested for a hard-coded `p00` with no session, so
   it ignores the chosen persona and any clicks or hides.
3. **Stale responses.** Rapid persona changes race: whichever feed resolves last wins, even if it is for an older
   persona. No request ordering or cancellation.
4. **Events.** Only `click` and `hide` exist; `like`, `dislike` and `view` are missing. No duplicate-submission
   guard, no success feedback, and a failed event is an unhandled promise rejection (no message).
5. **No API status.** A stopped API surfaces as "Failed to fetch"; no distinction between API down, database down
   and engine (bundle) missing; no timeouts.
6. **Trace drawer** prints raw keys (`rel_norm`, `mmr`, ...) with no explanation of sources, filtering or ranking.
7. **No product detail view**; `/items/{id}` is unused.
8. **Evaluation** shows NDCG@20 bars only: no confidence intervals, coverage, novelty, ILD, retrieval recall or
   latency, although `reports/` holds all of them. The summary endpoint does not expose them.
9. **Live category** is never shown; the header has no mode or status indicator in live mode.
10. **Docs are not exposed**: no knowledge base for the methodology, data dictionary, model card, leakage audit,
    threat model or scaling notes.
11. Navigation has no active state, no mobile layout, and the theme cannot be chosen.

Not defects (checked): titles render correctly (UTF-8 fixtures; an earlier "mojibake" reading was a cp1252 console
decode); demo pages render from static JSON; no secrets in `NEXT_PUBLIC_*`.
