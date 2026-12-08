# Frontend test report

Date: 2026-12-08. Machine: Windows 11, Node 24.21, Python 3.12 (`.venv`). Live checks used the real API with the
trained Video_Games bundle (`artifacts/Video_Games/bundles/cef13a67-6bb0eeff`) and a separate SQLite file
(`DATABASE_URL=sqlite:///web_qa.db`) so the developer database was not touched.

## Automated checks

| Check | Command | Result |
|---|---|---|
| Lint | `cd apps/web && npm run lint` | pass, 0 problems |
| Web tests | `cd apps/web && npm test` | 12/12 pass |
| Demo build | `NEXT_PUBLIC_DEMO=1 npm run build` | pass; 25 pages, docs prerendered |
| Live build | `NEXT_PUBLIC_DEMO=0 NEXT_PUBLIC_LIVE_CATEGORIES=Video_Games,Electronics npm run build` | pass |
| Backend lint | `ruff check .` | pass |
| Backend tests | `pytest -q -m "not slow"` | 117 passed, 1 deselected (live Gemini, opt-in) |

`npm test` covers, without a trained bundle:

- live mode against `tests/mock-api.mjs` (the API contract served from the demo fixtures): health, personas,
  feed, trace, item details, event counts, `ApiError` status/code parsing (404, 422), parser `disabled` status,
  network failure (`code: "network"`) and timeout (`code: "timeout"`);
- demo mode for both categories: every request goes to `/demo/{category}/`, none to the API, including parsing,
  example feeds, evaluation and simulation;
- knowledge base: all 15 articles render from the real docs, every internal link points at an existing page,
  related articles exist, Mermaid blocks are emitted, raw HTML is escaped.

New backend tests: `tests/unit/test_evaluation_summary.py` (extended summary fields, optional reports, older reports
without beyond-accuracy metrics); `tests/integration/test_api.py` (catalogue browse and search, image field, a
session without a persona going from cold start to its own likes, `multi_app` mounts, one parse rate limit across
categories, `serve_all` refusing `ONLYFINDS_BUNDLE`); `tests/unit/test_export_images.py` (main photo first, first
photo otherwise, https only, catalogue items only; demo fixtures patched).

## Second round (2026-12-08): You mode, photos, both categories live

| Area | Result |
|---|---|
| `serve_all` with both bundles; header switch Video Games / Electronics | pass: health, personas, feeds and evaluation per category |
| Home: two screens at 1280x720 (hero 658 px + header; second section 731 px) | pass |
| Discover explainer note (who, how, what actions do) | pass |
| You mode: id `qa-tester-1`, catalogue (popular first, search), 3 likes, history 3, feed without `user_id` | pass: Echo / Fire TV likes gave Alexa-device recommendations, no cold-start note |
| Product photos: 20/20 cards loaded from the Amazon CDN; monogram fallback on error | pass |
| Page gutter at 1440 px: 120 px before, 60 px after | pass |
| Docs search: no keyboard hint, no accent ring on focus (neutral border instead) | pass |
| Review and audit findings 1-9 | fixed: image override removed, `serve_all` bundle guard, shared parse limit, stale session counts, export test, coverage `n/a`, You-mode wording, README rebuild order, unused icons |

## Third round (2026-12-08): dropdowns, like toggle, copy

| Area | Result |
|---|---|
| Category switch while in You mode (Video Games to Electronics) | was a defect: the reload reset the shopper to p00. Fixed: the own id is kept for the tab (sessionStorage) and restored; Electronics then starts cold under the same id ("You're new here" notice, 20 popular picks) |
| You mode in Electronics with a new id | pass: catalogue, search, likes (could not reproduce a failure; the reported one was the reset above) |
| Themed dropdowns: category (header) and shopper (Discover: You, Person 1 to Person 20) | pass: mouse, Arrow keys, Enter, Escape, click outside |
| Like toggle: heart, then heart again | pass: history 2, 3, 2; `unlike` stored and replayed after an API restart (pytest) |
| Catalogue search suggestions | pass: 6 matching products while typing; Arrow keys + Enter open the product |
| Discover sidebar preferences (type and apply) | rendered; Gemini parse not re-run this round (budget) |
| Evaluation W3/W2 toggle centred above Model comparison, larger | pass |
| Docs: "Start here" in the sidebar; index header text removed | pass |
| Home: five-step strip removed; stats split by vertical lines; new headline | pass |
| Logo and favicon (`app/icon.svg`, traced from the supplied open-box photo) | pass, light and dark |
| Footer: one compact row | pass |

## Fourth round (2026-12-09): own ids, drawer, preferences, search

| Area | Result |
|---|---|
| Own ids: start `alice`, "Use another id" `bob`; both listed in the Shopper menu; switch back to `alice` | pass: the menu button shows the id in use; history resumes per id |
| Own ids are private to the tab | pass: a random per-tab prefix goes with every id (`parseOwn`, `pickOwn`, `ownSessionId` in `lib/api.ts`, unit-tested) |
| Own ids and preferences survive a reload (category switch) | pass: both restored from sessionStorage; Preferences editor refills |
| Preferences in You mode | was a defect: the page stayed on "Browse catalogue", which ignores preferences. Now applying or editing them switches to "Your picks" (wireless earbuds query: TOZO and other earbuds instead of Echo Dots) |
| Catalogue search, Enter with no suggestion highlighted | pass: suggestions close; all matches listed ("earbuds": 2,069, 24 at a time) |
| Product drawer at 1366x680 | pass: no scroll, photo beside the title, duplicate Category/Price rows removed |
| Drawer backdrop blur in light theme | was a defect: the drawer photo's `mix-blend-multiply` stopped Chromium's backdrop blur. Fixed with `isolate` on the photo tile |
| Home: earlier tagline, five-step strip back (divider lines), Explore links removed, first footer restored | pass |
| Evaluation and Simulation: 56 px between sections | pass |
| Accessibility fixes from the design review | `faint` text now 4.5:1 or more in both themes; form fields get a 3:1 border (`--field`) and the accent focus ring; the drawer makes the page behind it inert (Tab stays inside) and returns focus to the page when the opened card has left the feed; Edit, Clear, More options, Model bundle and footer links are 24 px or taller; eyebrow labels share one colour; `ButtonLink` matches `Button` (40 px) |

## Manual browser checks

### Demo mode (`NEXT_PUBLIC_DEMO=1`, no API running)

| Area | Result |
|---|---|
| All routes render (`/`, `/discover`, `/preferences`, `/evaluation`, `/simulation`, `/docs`, 15 articles, `/about`, 404) | pass, no console errors |
| No request to the API host | pass (network log and automated test) |
| Discover: personas, 20 cards, best retrieval source per card, trace panel | pass |
| Preferences: example sentence, stored Gemini parse, chips read-only, apply opens Discover with the stored feed | pass |
| Evaluation: headline (W3), ladder with CI whiskers, table view, retrieval recall, latency, glossary, protocol | pass |
| Simulation: workflow, hit rate per step, session metrics, provenance | pass |
| Docs: search, nav, TOC, Mermaid diagrams (light and dark) | pass |
| Dark theme toggle, persisted across reload, no flash | pass |
| Mobile 375 px: no horizontal overflow on any route | pass (after the fix below) |

### Live mode (`NEXT_PUBLIC_DEMO=0`, real API, real bundle)

| Area | Result |
|---|---|
| Header status: Live · Video Games from `/health` | pass |
| 20 personas from `/personas`; feed of 20 from `POST /feed` with a session id | pass |
| Like: event stored, history 1, feed refreshed with different items | pass |
| Hide / dislike: card removed at once, hidden count rises, item absent after refresh | pass |
| Card click: `click` event, detail drawer from `GET /items/{id}`, "Why" opens the trace (ranks per source, scores, MMR, caps) | pass |
| Views: sent once per card per session after 1 s at least half visible | pass (16 `view` rows) |
| Events persisted | pass: `events` table had click, like, hide, dislike, view rows; `sessions` bound p00 and p07 |
| Rapid persona switching (p03, p05, p07 in one tick) | pass: one feed request, for p07, with a new session |
| Preferences: real Gemini parse of the example sentence (status ok, 12.5 s; a repeat came from cache in 2 ms) | pass |
| Apply to Discover: 500 candidates, 16 filtered, "preferences applied"; removing "Not Logitech" refetched with 0 filtered | pass |
| Evaluation from the extended `/evaluation/summary` | pass |
| API stopped: header "Offline", Discover shows start command and Retry, no demo data shown | pass |

## Defects found during QA and fixed

1. Three synchronous clicks sent three `hide` events (state guard lagged a render). Now a ref guard: one event.
2. On 375 px screens the page was 582 px wide (header cluster and an implicit grid track sized to the persona row).
   Fixed with shrinkable grid tracks and a compact header.
3. The first feed with a preference spec loads the MiniLM encoder on the server and exceeded the 10 s timeout. Feed
   timeout is now 30 s; parse timeout 60 s (the parser may retry Gemini three times at 15 s each).
4. `/docs/[slug]` read `params` outside `<Suspense>` (Cache Components warning). Wrapped.
5. Mermaid diagrams shrank to unreadable size; they now render at natural size and scroll horizontally.
6. The KB loader's file read made the build trace the whole repo; marked as build-time only.

## Not verified

- Gemini statuses other than `ok` against the real service (`disabled`, `quota_exhausted`, `timeout`, `blocked`,
  `schema_invalid` are rendered from the backend's documented statuses; `disabled` is covered by the mock test).
- Postgres under Docker for the web flows (SQLite was used; Postgres was verified earlier for the API itself).
- Browsers other than the Chromium-based app pane; screen-reader pass; Vercel deployment.
