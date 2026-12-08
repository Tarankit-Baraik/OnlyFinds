"use client";

// App-wide client state: API status, shopper session, toasts, theme. Lives in the root layout, so it survives
// client navigation between pages.
import { createContext, type ReactNode, useCallback, useContext, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { ApiError, CATEGORIES, DEMO, type Own, type Spec, YOU, currentCategory, errorText, getHealth, newSessionId, ownSessionId, parseOwn, pickOwn } from "@/lib/api";

// ---------- theme (data-theme on <html>, persisted; the inline script in layout.tsx applies it before paint)
const themeListeners = new Set<() => void>();
export function setTheme(t: "light" | "dark") {
  document.documentElement.setAttribute("data-theme", t);
  try {
    localStorage.setItem("onlyfinds.theme", t);
  } catch {}
  themeListeners.forEach((f) => f());
}
export function useTheme(): "light" | "dark" {
  return useSyncExternalStore(
    (f) => (themeListeners.add(f), () => themeListeners.delete(f)),
    () => (document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light"),
    () => "light",
  );
}

// ---------- API status
export type StatusState = "demo" | "checking" | "offline" | "db_down" | "no_engine" | "ready";
type Status = { state: StatusState; category: string | null; detail: string; retry: () => void };
const StatusCtx = createContext<Status | null>(null);

function useStoredCategory() {
  // server render uses the default; the client reads the stored choice (no hydration mismatch)
  return useSyncExternalStore(() => () => {}, currentCategory, () => CATEGORIES[0] ?? null);
}

function StatusProvider({ children }: { children: ReactNode }) {
  const stored = useStoredCategory();
  const [s, setS] = useState<{ state: StatusState; category: string | null; detail: string }>({
    state: DEMO ? "demo" : "checking",
    category: null,
    detail: "",
  });
  const check = useCallback(() => {
    if (DEMO) return;
    getHealth()
      .then((h) =>
        setS(h && h.engine === "ready"
          ? { state: "ready", category: h.category, detail: "" }
          : { state: "no_engine", category: h?.category ?? null, detail: "The API is up but no verified model bundle is loaded." }),
      )
      .catch((e) =>
        setS({
          state: e instanceof ApiError && e.code === "db_unavailable" ? "db_down" : "offline",
          category: null,
          detail: errorText(e),
        }),
      );
  }, []);
  useEffect(check, [check]);
  const retry = useCallback(() => {
    setS((p) => ({ ...p, state: "checking" }));
    check();
  }, [check]);
  const value = { ...s, category: CATEGORIES.length ? stored : s.category, retry };
  return <StatusCtx.Provider value={value}>{children}</StatusCtx.Provider>;
}

export const useStatus = () => useContext(StatusCtx)!;
export const engineReady = (s: StatusState) => s === "ready" || s === "demo";

// ---------- toasts
type Toast = { id: number; text: string; tone: "ok" | "bad" | "neutral" };
const ToastCtx = createContext<(text: string, tone?: Toast["tone"]) => void>(() => {});
export const useToast = () => useContext(ToastCtx);

function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(0);
  const push = useCallback((text: string, tone: Toast["tone"] = "neutral") => {
    const id = ++next.current;
    setToasts((t) => [...t.slice(-2), { id, text, tone }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4000);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-6 z-50 flex flex-col items-center gap-2 px-4">
        {toasts.map((t) => (
          <div key={t.id} role={t.tone === "bad" ? "alert" : "status"}
            className="pointer-events-auto flex max-w-md items-center gap-2.5 rounded-full border border-line bg-ink px-5 py-2.5 text-sm text-bg shadow-lg">
            <span className={`size-1.5 shrink-0 rounded-full ${t.tone === "bad" ? "bg-bad" : t.tone === "ok" ? "bg-ok" : "bg-faint"}`} />
            {t.text}
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

// ---------- shopper: persona, session, active preferences
export type ActiveSpec = { spec: Spec; text: string };
type Shopper = {
  persona: string | null;
  setPersona: (p: string) => void;
  pickDefault: (ids: string[]) => void; // first persona, unless You or a listed persona is already chosen
  sessionId: string;
  session: () => string; // the current session id, created on first use
  resetSession: () => void;
  startOwn: (name: string) => void; // be the shopper yourself, under a name you chose (new or one of `owned`)
  owned: string[]; // your names in this tab, oldest first
  ownName: string | null; // the one in use
  counts: { history: number; hidden: number } | null; // known after the first event of a session
  setCounts: (c: { history: number; hidden: number }) => void;
  active: ActiveSpec | null;
  setActive: (a: ActiveSpec | null) => void;
};
const ShopperCtx = createContext<Shopper | null>(null);
export const useShopper = () => useContext(ShopperCtx)!;

// Your own ids and your preferences live in this tab only (sessionStorage): they survive a category switch (a page
// reload) and go when the tab closes.
const OWN_KEY = "onlyfinds.own";
const PREFS_KEY = "onlyfinds.prefs";
const load = (key: string) => {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null;
  }
};
const save = (key: string, v: unknown) => {
  try {
    if (v == null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, JSON.stringify(v));
  } catch {}
};

// active preferences: an external store, so a reload hydrates with none and then shows the saved ones
let prefs: ActiveSpec | null | undefined; // undefined until first read on the client
const prefsListeners = new Set<() => void>();
const subscribePrefs = (f: () => void) => (prefsListeners.add(f), () => void prefsListeners.delete(f));
function getPrefs(): ActiveSpec | null {
  if (prefs === undefined) {
    try {
      const p = JSON.parse(load(PREFS_KEY) ?? "null");
      prefs = p?.spec?.hard && typeof p.text === "string" ? p : null; // anything else is stale: drop it
    } catch {
      prefs = null;
    }
  }
  return prefs ?? null;
}
function setPrefs(a: ActiveSpec | null) {
  prefs = a;
  save(PREFS_KEY, a);
  prefsListeners.forEach((f) => f());
}

function ShopperProvider({ children }: { children: ReactNode }) {
  const [persona, setPersonaState] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState("");
  const [counts, setCounts] = useState<{ history: number; hidden: number } | null>(null);
  const active = useSyncExternalStore(subscribePrefs, getPrefs, () => null);
  const sid = useRef("");
  const current = useRef<string | null>(null);
  const own = useRef<Own | null>(null); // read lazily: sessionStorage is client-only
  const getOwn = () => (own.current ??= parseOwn(load(OWN_KEY)));
  const [owned, setOwned] = useState<string[]>([]);
  const [ownName, setOwnName] = useState<string | null>(null);
  const session = useCallback(() => {
    if (!sid.current) {
      sid.current = newSessionId();
      setSessionId(sid.current);
    }
    return sid.current;
  }, []);
  const resetSession = useCallback(() => {
    sid.current = "";
    setSessionId("");
    setCounts(null);
    setOwnName(null);
    if (own.current) save(OWN_KEY, (own.current = { ...own.current, cur: null })); // names stay listed; none is in use
  }, []);
  // the API binds a session to its first persona for good: a new persona needs a new session
  const setPersona = useCallback(
    (p: string) => {
      if (p === current.current) return;
      current.current = p;
      setPersonaState(p);
      resetSession();
    },
    [resetSession],
  );
  const startOwn = useCallback((name: string) => {
    const o = (own.current = pickOwn(getOwn(), name));
    save(OWN_KEY, o);
    setOwned(o.ids);
    setOwnName(name);
    current.current = YOU;
    setPersonaState(YOU);
    sid.current = ownSessionId(o, name); // switching back resumes its history: the API keeps it per id and category
    setSessionId(sid.current);
    setCounts(null);
  }, []);
  const pickDefault = useCallback(
    (ids: string[]) => {
      if (current.current === null && !DEMO) {
        const o = getOwn();
        setOwned(o.ids);
        if (o.cur) return startOwn(o.cur); // back after a reload (a category switch)
      }
      if (ids.length && current.current !== YOU && !ids.includes(current.current ?? "")) setPersona(ids[0]);
    },
    [setPersona, startOwn],
  );
  return (
    <ShopperCtx.Provider value={{ persona, setPersona, pickDefault, sessionId, session, resetSession, startOwn, owned, ownName, counts, setCounts, active, setActive: setPrefs }}>
      {children}
    </ShopperCtx.Provider>
  );
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <StatusProvider>
      <ToastProvider>
        <ShopperProvider>{children}</ShopperProvider>
      </ToastProvider>
    </StatusProvider>
  );
}
