# Frontend implementation plan

Goal: turn `apps/web` into a product-quality site over the real engine (live mode) while keeping the static demo
(demo mode) working unchanged in behaviour. Read with `FRONTEND_AUDIT.md` and `API_INTEGRATION_MAP.md`.

## Scope decisions (pushed back or cut, with reasons)

| Requested | Decision | Reason |
|---|---|---|
| Product images | Shown from the dataset's own meta `images` URLs (Amazon CDN), monogram fallback | Revised: real photos of the real items, display-only, never used for ranking. |
| Ratings | Not shown | Rating aggregates are dropped at build time (future leakage). Inventing them is forbidden. |
| A shopper of your own | "You" mode: own session id, catalogue browse, cold-start feed | Requested; the engine already serves persona-less sessions, so only a catalogue endpoint was added. |
| Both categories live | One API process mounts each category (`serve_all`); header switch | Requested; no change to the engine. |
| Per-session simulation replay | Aggregates only, labelled "precomputed, offline replay" | `simulation.json` stores aggregates. Per-session traces would need a new simulator run and new artifacts. |
| New simulation endpoint | Not added | The simulation already ships inside `/evaluation/summary`. |
| Mermaid diagrams | Added (`mermaid`), loaded lazily on docs pages only | Requested; keeps the rest of the site light. |
| Markdown rendering for docs | `marked`, at build time on the server | Docs stay the source of truth; zero client JS for article bodies. |
| Charts | Hand-written SVG, no chart library | Four simple forms (bars with CI whiskers, columns); a library adds weight for little. |
| Unit-test runner | `node --test` (built into Node 24) | No new dependency. |
| Persona attributes | Only `user_id` and `history_len` | That is all the API returns; personas are anonymized. |

## Sitemap

```
/                 Home
/discover         Discover (main app)        (/feed redirects here)
/preferences      Natural-language preferences
/evaluation       Offline evaluation dashboard
/simulation       Offline replay results
/docs             Knowledge base index (search)
/docs/[slug]      Knowledge base article (15 articles, statically generated)
```

## Design system

- Light first, warm neutral surfaces, charcoal ink, one muted indigo accent; dark theme selected (not inverted).
- Tokens (CSS variables in `globals.css`, exposed to Tailwind via `@theme inline`): `bg`, `surface`, `tile`, `line`,
  `ink`, `muted`, `faint`, `accent`, `accent-soft`, `ok`, `warn`, `bad`.
- Type: Inter for UI and body; Instrument Serif for display headings only (editorial look of the references).
  Both self-hosted by `next/font` at build time (no runtime font requests).
- Spacing: 4 px grid, sections `py-16`/`py-24`, container `max-w-7xl` with `px-5 md:px-10`. Cards use 1 px borders and
  a hairline shadow on hover only.
- Theme: `data-theme` on `<html>`, set by an inline head script before paint (Next's documented pattern), toggled by
  a small round button fixed at the bottom-right corner, persisted in `localStorage`.
- Components (shared): `Button`, `Chip`, `Badge`, `Skeleton`, `Empty`, `ErrorState` (with retry), `Drawer`
  (focus trap light: focus on open, Escape closes, returns focus), `Toast`, `Stat`, `SectionHeading`, `Segmented`.

## Application state

- `StatusProvider`: one `/health` call on load (and on retry). States: `demo`, `checking`, `offline`, `db_down`,
  `no_engine`, `ready`. Exposes the live category.
- `ShopperProvider`: active persona, session id (new on persona change or reset), active preference spec (+ source
  text), session counters from event responses. Survives client navigation (lives in the root layout).
- `ToastProvider`: short confirmations and failures, `aria-live="polite"`.

## Pages

**Home.** Serif headline, one-paragraph value statement, primary CTA "Explore recommendations", secondary "Read
the methodology". Pipeline strip (6 stages, real parameters). Dataset cards (two categories). Metrics strip from
the evaluation summary (W3, final system vs popularity, with n users). Links to Evaluation and Docs.

```
[OnlyFinds]  Discover Preferences Evaluation Simulation Docs About      [Live · Video_Games ●]
Recommendations you can trace,                       ┌ pipeline: retrieve → merge → filter → rank → re-rank → feed ┐
end to end.  [Explore] [Methodology]                 └──────────────────────────────────────────────────────────────┘
NDCG@20 0.0405  Recall@20 0.0924  Coverage@20 0.100  ILD@20 0.670   (W3 test, 3,962 users, offline)
```

**Discover.** Persona chips row; session bar (session id, history/hidden counts, reset); active preference chips
(removable in live); product grid (4/3/2/1 columns). Card: neutral tile with rank, retrieval source label and store
monogram; title, price (only if known), store and category. Hover/focus reveals Like, Dislike, Hide, Why. Card click
opens the product drawer and sends `click`. Cards send `view` once per session after being half visible for 1 s.
Hide/Dislike remove the card at once, then the feed refreshes; Like/Click refresh the feed (the item joins history
and leaves the feed). Buttons disable while their event is in flight. "Why recommended?" opens the trace panel:
retrieval sources with ranks, ranker score, normalized relevance, novelty boost, diversity penalty, MMR score, cap
relaxation, preference match, plus request-level candidates/filtered/stage timings and the re-rank policy.

```
Persona  (p00·5) (p01·7) (p02·5) ...          Session web-3fa2…  2 in history · 1 hidden  [Reset]
Preferences: [max $60 ×] [wireless (high) ×]  [Edit] [Clear]
┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐
│01 tt │ │02 pop│ │ ...  │ │      │   Title ............ $59.99
│  aF  │ │  M   │ │      │ │      │   amFilm · Nintendo Switch
└──────┘ └──────┘ └──────┘ └──────┘
```

**Preferences.** Textarea with character count (300, the parser cap), example sentences, Parse. Status panel names
the parser status and its detail (disabled / quota / timeout / blocked / schema_invalid / invalid_input / rate
limit). Validated spec as chips (hard limits, price preference, desired attributes, intent categories, use cases,
negations, ambiguities, confidence). Supported constraints are removable; max price and minimum rating are editable
numbers within the schema limits. "Apply to Discover" stores the spec and opens Discover. Demo: examples only, no
request, chips read-only, applying shows the stored example feed.

**Evaluation.** Window switch (W3 test / W2 validation). Stat tiles for the shipped system. Model ladder bars with
95% CI whiskers (metric switch NDCG@20 / Recall@20), grouped Baselines / Retrieval / Combined / Ranking / Re-rank.
Full table (users, NDCG, Recall, Coverage, Novelty, ILD). Retrieval recall@N bars (W2) with the shipped quotas.
Latency table (p50/p95/p99 by stage and concurrency vs the 150 ms budget). Metric glossary (what, why, direction,
stage). Protocol strip W0 | W1 | W2 | W3 and the one-time W3 run record.

**Simulation.** Workflow diagram (4 steps), hit rate per step columns with users per step, coverage, ILD,
repetition, discovery and long-tail share, provenance. Labelled "offline replay of logged W3 interactions,
precomputed".

**Knowledge base.** Left nav grouped A-M, article in the middle, "On this page" TOC on the right (sticky, desktop).
Search box filters articles by title, summary and body text (client side, index built at build time); `/` or
Ctrl/Cmd+K focuses it. Articles are assembled from sections of the real docs (README, RESULTS, `docs/*.md`,
`API_INTEGRATION_MAP.md`) at build time, with short connecting text and links between articles. Mermaid blocks
render as diagrams.

**About** was merged into Home (two screens: what it is and why; how it works and what it achieved). Its
objectives and stack moved to the knowledge-base overview; `/about` redirects to `/`.

## Demo / live configuration

| | Demo (`NEXT_PUBLIC_DEMO=1`) | Live (`NEXT_PUBLIC_DEMO=0` or unset) |
|---|---|---|
| Data | `public/demo/{category}/*.json` | FastAPI at `NEXT_PUBLIC_API_BASE_URL` |
| Category | Header switch (Video Games / Electronics) | Category from `/health`; no switch |
| Indicator | "Demo · static data" badge | "Live" badge with status dot and tooltip |
| Events | Local only (hide/dislike remove the card), labelled | Sent to `/events`, feed refreshes |
| Preferences | Example sentences, stored parses | `/preferences/parse` |
| Failure | Missing fixture: error state | Actionable message per health state; never falls back to demo data |

Branching lives only in `lib/api.ts`; components call the same functions in both modes.

## Phases

1. Audit and plan (this file, the audit, the API map).
2. Backend: extend `evaluation_summary` (additive), test, regenerate demo `evaluation.json` with the same function.
3. Shell: fonts, tokens, theme script and toggle, header with active nav and mobile menu, status, footer, toasts.
4. Discover: personas, feed, sessions, events, trace panel, product drawer.
5. Preferences: parse, status, editable chips, apply.
6. Evaluation and simulation dashboards.
7. Knowledge base, home, about.
8. QA: lint, typecheck/build (demo and live builds separately), `node --test`, pytest, browser checks against the
   real API with the trained bundle, and against the mock API.

## Testing strategy

- `npm test` (`node --test tests/`): integration layer (`lib/api.ts`) against an in-process mock of the API
  contract (`tests/mock-api.mjs`): error parsing, network failure, timeouts, event payloads, demo isolation (no
  request leaves the browser in demo mode).
- `npm run mock-api` serves the same mock on port 8000 so the live UI can be exercised without a trained bundle.
- `pytest -q -m "not slow"` for the backend change.
- Manual browser pass in both modes: every route, both themes, mobile width, keyboard navigation.
