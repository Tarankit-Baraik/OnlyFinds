# API integration map

Base: `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`) + `/api/v1`. With
`NEXT_PUBLIC_LIVE_CATEGORIES=Video_Games,Electronics` the base is `{BASE}/{category}/api/v1` for the category chosen in
the header, matching `uvicorn onlyfinds.api.app:serve_all --factory`, which mounts one API per category in one
process. Every error body is
`{"error": {"code": string, "message": string}}`. All calls go through `apps/web/lib/api.ts` (`request()`), which
adds a timeout (10 s; 30 s for feeds, whose first preference request loads the MiniLM encoder; 60 s for parsing, which may retry Gemini three times), parses the error body into `ApiError {status, code, message}`, and maps
network failures to `ApiError {status: 0, code: "network"}`. In demo mode (`NEXT_PUBLIC_DEMO=1`) no function in
this table makes a network request to the API; the demo column says what is read instead.

| Endpoint | Method | Request | Response | Frontend use | Demo source | Errors handled |
|---|---|---|---|---|---|---|
| `/health` | GET | none | `{status: "ok", category, engine: "ready" \| "unavailable"}` | Header status dot, live category, engine gate on Discover/Preferences | none (shows "Demo") | network: "API unreachable"; 503 `db_unavailable`; `engine: unavailable`: "no bundle loaded" |
| `/personas` | GET | none | `[{user_id, history_len}]` (20 anonymized W3 warm users) | Persona chips | `personas.json` (5) | 503 `unavailable` |
| `/feed` | POST | `{user_id?, session_id?, k (1-100, default 20), spec?}` (extra fields rejected) | `{request_id, user_id, items: [{item_id, title, category, store, price, position, score}], preferences_status: "ok" \| "none", preferences, stage_ms}` | Discover feed (k 20), with session and active spec | `feed_pNN.json`; with an example spec, the stored feed in `prefs.json` | 404 unknown persona; 422 invalid spec; 503 |
| `/feed` | GET | `?user_id&k` | same as POST | not used (POST covers sessions) | | |
| `/feed/{request_id}/trace` | GET | none | `{candidates, filtered_out, hidden, history_len, stage_ms, policy, items: [{item, position, ranker_score, rel_norm, novelty_boost, diversity_penalty, mmr, cap_relaxed, source_ranks, preference_match?} \| {item, dropped, of, cos}], preferences}` | "Why recommended?" panel, per-card source label, pipeline summary | `trace` inside `feed_pNN.json` (no trace for example feeds) | 404 (trace evicted after 1,000 requests): ask to refresh |
| `/items` | GET | `?q` (<= 100 chars, every word must appear in the title) `&offset` (0-10,000) `&limit` (1-48, default 24) | `{items: [{item_id, title, category, store, price, image}], total, offset, limit}`; vocab items with a title, most popular (W0) first | "You" mode: browse the catalogue to build your own history | not available (live only, labelled) | 422 out-of-range query |
| `/items/{item_id}` | GET | none | `{item_id, title, category, store, price, image}` | Product detail drawer | the feed item itself | 404 unknown item |
| `/events` | POST | `{session_id (^[A-Za-z0-9_-]{1,64}$), type: view \| click \| like \| unlike \| hide \| dislike, item_id}` | `{ok, history_len, hidden}` | Card actions (a second heart click sends `unlike`, which takes the item out of the history); `click` when a card opens the detail drawer; `view` once per item and session after the card is half visible for 1 s | not sent (local only, labelled) | 404 unknown item; 422; network: toast, item restored |
| `/preferences/parse` | POST | `{text (<= 2,000 chars; parser caps at 300)}` | `{status, spec \| null, detail, cached, latency_ms}` | Preferences page | `prefs.json` (example sentences only) | 429 `rate_limited`; every non-ok status shown with its detail |
| `/models` | GET | none | `{version, category, config_hash, schema_version, feature_version, git_commit, ranker, policy}` | Discover "Engine" details, About | not available (labelled) | 503 |
| `/evaluation/summary` | GET | none | see below | Home metrics, Evaluation, Simulation | `evaluation.json` + `simulation.json` | network / 5xx: error state with retry |

## `/evaluation/summary` (extended in this change, additive)

```
{
  category: string,
  reports: [{name, window: "W2" | "W3", n_users, ndcg20, recall20,
             ndcg20_ci: [lo, hi] | null, recall20_ci: [lo, hi] | null,
             coverage20: number | null, novelty20: number | null, ild20: number | null}],
  retrieval: {window, n_users, N_candidates, quotas: {source: int},
              recall: {source: {"recall@100": mean, "recall@300": mean, "recall@500": mean}}} | null,
  latency: <reports/{category}/latency.json as written by scripts/bench_latency.py> | null,
  test_runs: <reports/{category}/test_runs.json> | null,
  simulation: <reports/{category}/simulation.json> | null
}
```

Why extended: the dashboard must show confidence intervals, coverage, novelty, ILD, retrieval recall and latency,
which exist only in the report files. The endpoint reads fixed file names from `reports/{category}/` (never a path
from the request), so it stays read-only and cannot reach other files. No new route was needed for the simulation:
it was already part of this response. Test: `tests/unit/test_evaluation_summary.py`.

## Session rules the frontend follows

- A session id (`web-<uuid>`) is created on first use, never during render. In "You" mode the shopper types the id
  (3-40 of `A-Z a-z 0-9 _ -`); feeds then omit `user_id`, so the session's own events are the whole history (cold
  start until the first like or click). Re-entering the id resumes it; there are no accounts.
- Every item carries `image`: the main photo URL from the dataset meta (`artifacts/{category}/images.json`, built by
  `scripts/export_images.py`), or null. It is display-only, outside the verified bundle, and never used for ranking.
- Changing persona starts a new session (the backend binds a session to its first persona for good).
- "Reset session" starts a new session for the same persona.
- Responses that arrive after a newer request started are dropped (sequence counter), so a feed never shows a stale
  persona or spec.
