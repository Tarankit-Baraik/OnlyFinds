// Data access: live API (NEXT_PUBLIC_API_BASE_URL) or static demo JSON (NEXT_PUBLIC_DEMO=1). No secrets here.
export const DEMO = process.env.NEXT_PUBLIC_DEMO === "1";
const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export type Item = {
  item_id: string;
  title: string | null;
  category: string | null;
  store: string | null;
  price: number | null;
  position: number;
  score: number | null;
};
export type TraceItem = Record<string, unknown> & { item: string };
export type Trace = { stage_ms: Record<string, number>; items: TraceItem[]; candidates: number; filtered_out: number };
export type Feed = {
  request_id: string;
  user_id: string | null;
  items: Item[];
  preferences_status: string;
  stage_ms: Record<string, number>;
  trace?: Trace;
};
export type Persona = { user_id: string; history_len: number };
export type Spec = Record<string, unknown>;
export type ParseResult = { status: string; spec: Spec | null; detail: string; parser?: string };
export type Report = { name: string; window: string; n_users: number; ndcg20: number; recall20: number };

async function api<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(`${BASE}/api/v1${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data?.error?.message ?? `HTTP ${r.status}`);
  return data as T;
}

// Demo data exists per category (public/demo/{category}/); live mode serves whatever bundle the API loaded.
export const CATEGORIES = ["Video_Games", "Electronics"];
const CATEGORY_KEY = "onlyfinds.category";

export function demoCategory(): string {
  try {
    const c = localStorage.getItem(CATEGORY_KEY);
    return c && CATEGORIES.includes(c) ? c : CATEGORIES[0];
  } catch {
    return CATEGORIES[0];
  }
}

export function setDemoCategory(c: string) {
  try {
    localStorage.setItem(CATEGORY_KEY, c);
  } catch {}
  location.reload(); // every page loads its demo data on mount
}

async function demo<T>(file: string): Promise<T> {
  const r = await fetch(`/demo/${demoCategory()}/${file}`);
  if (!r.ok) throw new Error(`demo file ${file} missing`);
  return (await r.json()) as T;
}

export const getPersonas = () => (DEMO ? demo<Persona[]>("personas.json") : api<Persona[]>("/personas"));

export const getFeed = (userId: string, sessionId?: string, spec?: Spec) =>
  DEMO
    ? demo<Feed>(`feed_${userId}.json`)
    : api<Feed>("/feed", { user_id: userId, session_id: sessionId, k: 20, spec });

export const getTrace = (feed: Feed) =>
  DEMO && feed.trace ? Promise.resolve(feed.trace) : api<Trace>(`/feed/${feed.request_id}/trace`);

export const sendEvent = (sessionId: string, type: "click" | "hide", itemId: string) =>
  DEMO ? Promise.resolve({ ok: true }) : api("/events", { session_id: sessionId, type, item_id: itemId });

export type DemoPref = { text: string; parse: ParseResult; feed: Feed };
export const demoPrefs = () => demo<DemoPref[]>("prefs.json");
export const parsePrefs = (text: string) =>
  DEMO
    ? demoPrefs().then(
        (list) =>
          list.find((e) => e.text === text)?.parse ?? {
            status: "disabled",
            spec: null,
            detail: "Demo mode: choose one of the example sentences.",
          },
      )
    : api<ParseResult>("/preferences/parse", { text });

export const getEvaluation = () =>
  DEMO ? demo<{ reports: Report[] }>("evaluation.json") : api<{ reports: Report[] }>("/evaluation/summary");

export type Simulation = {
  label: string;
  users: number;
  K: number;
  hit_rate_per_step: (number | null)[];
  users_per_step: number[];
  catalog_coverage: number;
  mean_ild: number;
  repetition_between_steps: number | null;
  discovery_rate_of_hits: number | null;
  tail_share_of_hits: number | null;
};
export const getSimulation = () =>
  DEMO ? demo<Simulation>("simulation.json") : api<{ simulation: Simulation | null }>("/evaluation/summary").then((s) => s.simulation);
