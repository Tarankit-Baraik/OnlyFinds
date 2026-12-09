// Data access: live API (NEXT_PUBLIC_API_BASE_URL) or static demo JSON (NEXT_PUBLIC_DEMO=1). No secrets here.
// Every demo/live branch lives in this file; components call the same functions in both modes.
export const DEMO = process.env.NEXT_PUBLIC_DEMO === "1";
export const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
// Live categories served by one API under {BASE}/{category}/api/v1 (`uvicorn onlyfinds.api.app:serve_all --factory`).
// Unset: a single-category API at {BASE}/api/v1, whose category comes from /health.
const LIVE_CATEGORIES = (process.env.NEXT_PUBLIC_LIVE_CATEGORIES ?? "").split(",").map((c) => c.trim()).filter(Boolean);

export type ItemDetails = {
  item_id: string;
  title: string | null;
  category: string | null;
  store: string | null;
  price: number | null;
  image?: string | null; // Amazon CDN photo URL from the dataset meta; display only
};
export type CatalogPage = { items: ItemDetails[]; total: number; offset: number; limit: number };
export type Item = ItemDetails & { position: number; score: number | null };

export type SourceRanks = Record<string, number | null>; // 0-based rank in each source's candidate list
export type TraceSelected = {
  item: string;
  position: number;
  ranker_score: number;
  rel_norm: number;
  novelty_boost: number;
  diversity_penalty: number;
  mmr: number;
  cap_relaxed: boolean;
  source_ranks: SourceRanks | null;
  preference_match?: number | null;
};
export type TraceDropped = { item: string; dropped: string; of: number; cos: number; source_ranks: SourceRanks | null };
export type Policy = { lam: number; cat_cap: number; brand_cap: number; novelty_w: number; dup_cos: number };
export type TracePrefs = {
  excluded_by: Record<string, number>;
  intent_categories: string[];
  text_retrieval: boolean;
  blend_w: number;
};
export type Trace = {
  candidates: number;
  filtered_out: number;
  hidden: number;
  history_len: number;
  stage_ms: Record<string, number>;
  policy: Policy;
  items: (TraceSelected | TraceDropped)[];
  preferences: TracePrefs | null;
};
export type Feed = {
  request_id: string;
  user_id: string | null;
  items: Item[];
  preferences_status: string;
  preferences: TracePrefs | null;
  stage_ms: Record<string, number>;
  trace?: Trace; // demo files embed the trace
};
export type Persona = { user_id: string; history_len: number };
export type Health = { status: string; category: string; engine: "ready" | "unavailable" };
export type Models = {
  version: string;
  category: string;
  config_hash: string;
  schema_version: string;
  feature_version: string;
  git_commit: string;
  ranker: string;
  policy: Policy;
};

export const ASPECTS = [
  "battery_life", "microphone_quality", "sound_quality", "noise_cancellation", "comfort",
  "durability", "wireless", "portability", "ease_of_use", "value",
] as const;
export type Spec = {
  schema_version: "1";
  intent_categories: string[];
  hard: { max_price_usd: number | null; min_avg_rating: number | null; brands_include: string[]; brands_exclude: string[] };
  price_preference: "low" | "mid" | "high" | "unspecified";
  desired_attributes: { aspect: string; importance: "low" | "medium" | "high" }[];
  use_cases: string[];
  negations: string[];
  retrieval_text: string;
  ambiguities: string[];
  confidence: number;
};
export type ParseResult = {
  status: string;
  spec: Spec | null;
  detail: string;
  cached?: boolean;
  latency_ms?: number | null;
  parser?: string; // demo files only
};
export type EventType = "view" | "click" | "like" | "unlike" | "hide" | "dislike";
export type EventResult = { ok: boolean; history_len?: number; hidden?: number };

export type Report = {
  name: string;
  window: string;
  n_users: number;
  ndcg20: number;
  recall20: number;
  ndcg20_ci?: [number, number] | null;
  recall20_ci?: [number, number] | null;
  coverage20?: number | null;
  novelty20?: number | null;
  ild20?: number | null;
};
export type StagePct = { p50: number; p95: number; p99: number };
export type Latency = {
  requests: number;
  budget_feed_p95_ms: number;
  scope: string;
  concurrency: Record<string, Record<string, StagePct>>;
  within_budget: Record<string, boolean>;
  hardware?: { cpu?: string; logical_cpus?: number; ram_gb?: number; os?: string };
};
export type Retrieval = {
  window: string;
  n_users: number;
  N_candidates: number;
  quotas: Record<string, number>;
  recall: Record<string, Record<string, number>>;
};
export type TestRun = { config_hash: string; git_commit: string; utc: string; names: string[]; forced: boolean };
export type Summary = {
  category?: string;
  reports: Report[];
  retrieval?: Retrieval | null;
  latency?: Latency | null;
  test_runs?: TestRun[] | null;
};
export type Simulation = {
  label: string;
  users: number;
  K: number;
  hit_rate_per_step: (number | null)[];
  hit_rate_overall?: number | null;
  users_per_step: number[];
  catalog_coverage: number;
  mean_ild: number;
  repetition_between_steps: number | null;
  discovery_rate_of_hits: number | null;
  tail_share_of_hits: number | null;
  provenance?: Record<string, string | number>;
};

export class ApiError extends Error {
  status: number; // 0 = no HTTP response (network failure or timeout)
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, body?: unknown, timeoutMs = 10_000): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`${BASE}${LIVE_CATEGORIES.length ? `/${currentCategory()}` : ""}/api/v1${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? undefined : { "content-type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (e) {
    if (e instanceof Error && e.name === "TimeoutError")
      throw new ApiError(0, "timeout", `No response from the API within ${timeoutMs / 1000} s.`);
    throw new ApiError(0, "network", `Cannot reach the API at ${BASE}.`);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new ApiError(r.status, data?.error?.code ?? "http_error", data?.error?.message ?? `HTTP ${r.status}`);
  return data as T;
}

export const errorText = (e: unknown) => (e instanceof Error ? e.message : String(e));

// Demo data exists per category (public/demo/{category}/). Live mode switches only between LIVE_CATEGORIES;
// without them the single API's own category is shown and there is nothing to switch.
export const CATEGORIES = DEMO ? ["Video_Games", "Electronics"] : LIVE_CATEGORIES;
const CATEGORY_KEY = "onlyfinds.category";

export function currentCategory(): string {
  try {
    const c = localStorage.getItem(CATEGORY_KEY);
    return c && CATEGORIES.includes(c) ? c : CATEGORIES[0];
  } catch {
    return CATEGORIES[0];
  }
}

export function setCategory(c: string) {
  try {
    localStorage.setItem(CATEGORY_KEY, c);
  } catch {}
  location.reload(); // every page loads its data on mount; sessions and personas belong to one category
}

async function demo<T>(file: string): Promise<T> {
  const r = await fetch(`/demo/${currentCategory()}/${file}`);
  if (!r.ok) throw new Error(`Demo file ${file} is missing.`);
  return (await r.json()) as T;
}

// created on first use (never during render); randomUUID exists only in secure contexts (https, localhost)
export const newSessionId = () =>
  `web-${globalThis.crypto?.randomUUID?.() ?? Math.random().toString(36).slice(2) + Date.now().toString(36)}`;

// Your own shopper ids, kept per browser tab. `tab` is a random prefix sent with every id, so the same name typed in
// another tab is a different shopper on the API.
export type Own = { tab: string; ids: string[]; cur: string | null };
export const newOwn = (): Own => ({ tab: newSessionId().slice(4, 16), ids: [], cur: null }); // the random part after "web-"
export function parseOwn(raw: string | null): Own {
  try {
    const o = JSON.parse(raw ?? "null");
    if (typeof o?.tab === "string" && Array.isArray(o.ids)) return { tab: o.tab, ids: o.ids, cur: o.cur ?? null };
  } catch {} // an older format or a broken value: start fresh
  return newOwn();
}
export const pickOwn = (o: Own, name: string): Own => ({ ...o, ids: o.ids.includes(name) ? o.ids : [...o.ids, name], cur: name });
export const ownSessionId = (o: Own, name: string) => `${o.tab}-${name}`;

export const getHealth =() => (DEMO ? Promise.resolve(null) : request<Health>("/health", undefined, 5_000));
export const getModels = () => (DEMO ? Promise.resolve(null) : request<Models>("/models"));
export const getPersonas = () => (DEMO ? demo<Persona[]>("personas.json") : request<Persona[]>("/personas"));

export type DemoPref = { text: string; parse: ParseResult; feed: Feed | null };
export const demoPrefs = () => demo<DemoPref[]>("prefs.json");

// A shopper of your own: no persona, so the session's likes and clicks are the whole history (cold start at first).
export const YOU = "you";
// p00 -> "Person 1": the API's persona ids, as people read them
export const personaName = (id: string) => (id === YOU ? "You" : /^p\d+$/.test(id) ? `Person ${Number(id.slice(1)) + 1}` : id);

export async function getFeed(persona: string, sessionId: string, spec?: Spec | null, specText?: string): Promise<Feed> {
  // 30 s: the first request with a spec loads the bundled MiniLM encoder on the server
  const user_id = persona === YOU ? undefined : persona;
  if (!DEMO) return request<Feed>("/feed", { user_id, session_id: sessionId, k: 20, spec: spec ?? undefined }, 30_000);
  if (persona === YOU) throw new Error("Your own session needs live mode: the demo has recorded feeds only.");
  if (!spec) return demo<Feed>(`feed_${persona}.json`);
  const example = (await demoPrefs()).find((e) => e.text === specText)?.feed;
  if (!example) throw new Error("Demo mode stores feeds for the example sentences only.");
  return example;
}

export const getTrace = (feed: Feed) =>
  DEMO
    ? feed.trace
      ? Promise.resolve(feed.trace)
      : Promise.reject(new Error("Demo mode stores traces for persona feeds only, not for preference examples."))
    : request<Trace>(`/feed/${feed.request_id}/trace`);

export const browseCatalog = (q: string, offset = 0) =>
  DEMO
    ? Promise.reject(new Error("The catalogue needs live mode."))
    : request<CatalogPage>(`/items?${new URLSearchParams({ q, offset: String(offset), limit: "24" })}`);

export const getItem = (item: ItemDetails) =>
  DEMO ? Promise.resolve(item) : request<ItemDetails>(`/items/${encodeURIComponent(item.item_id)}`);

export const sendEvent = (sessionId: string, type: EventType, itemId: string): Promise<EventResult> =>
  DEMO ? Promise.resolve({ ok: true }) : request<EventResult>("/events", { session_id: sessionId, type, item_id: itemId });

export const parsePrefs = (text: string): Promise<ParseResult> =>
  DEMO
    ? demoPrefs().then(
        (list) =>
          list.find((e) => e.text === text)?.parse ?? {
            status: "demo_example_only",
            spec: null,
            detail: "Demo mode has stored parses for the example sentences only.",
          },
      )
    : request<ParseResult>("/preferences/parse", { text }, 60_000); // backend worst case: 3 attempts x 15 s + backoff

export const getEvaluation = () => (DEMO ? demo<Summary>("evaluation.json") : request<Summary>("/evaluation/summary"));

export const getSimulation = () =>
  DEMO
    ? demo<Simulation>("simulation.json")
    : request<{ simulation: Simulation | null }>("/evaluation/summary").then((s) => s.simulation);
