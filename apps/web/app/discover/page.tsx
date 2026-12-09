"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  DEMO, type DemoPref, type EventType, type Feed, type ItemDetails, type Models, type Persona, type Trace, type TraceSelected, YOU,
  browseCatalog, demoPrefs, errorText, getFeed, getModels, getPersonas, getTrace, parsePrefs, personaName, sendEvent,
} from "@/lib/api";
import { CardSkeletons, ChipList, Drawer, EngineGate, ProductCard, ProductPanel, Select, TracePanel, isSelected, price } from "../components";
import { engineReady, useShopper, useStatus, useToast } from "../providers";
import { Button, Container, Empty, Eyebrow, Icon, Notice, Segmented, Skeleton } from "../ui";

const DONE: Partial<Record<EventType, string>> = {
  like: "Liked. Your picks are updating.",
  unlike: "Like removed. Your picks are updating.",
  hide: "Hidden. You won't see it again this session.",
  dislike: "Got it, not for you.",
};
const ID_RE = /^[A-Za-z0-9_-]{3,40}$/;
// liked items per session id, kept for the tab: after a reload the heart still shows, so a like can be taken back
const likesKey = (sid: string) => `onlyfinds.likes.${sid}`;
function storedLikes(sid: string): string[] {
  try {
    const v = JSON.parse(sessionStorage.getItem(likesKey(sid)) ?? "[]");
    return Array.isArray(v) ? v : [];
  } catch {
    return [];
  }
}
function storeLike(sid: string, id: string, on: boolean) {
  const ids = storedLikes(sid).filter((x) => x !== id);
  try {
    sessionStorage.setItem(likesKey(sid), JSON.stringify(on ? [...ids, id] : ids));
  } catch {}
}

type Shown = ItemDetails & { position?: number; score?: number | null };
type Panel = { kind: "item" | "why"; item: Shown; entry?: TraceSelected; trace: Trace | null; traceError: string };

export default function DiscoverPage() {
  const status = useStatus();
  const ready = engineReady(status.state);
  const shop = useShopper();
  const { persona, setPersona, pickDefault, session, active, setCounts } = shop;
  const toast = useToast();
  const [personas, setPersonas] = useState<Persona[] | null>(null);
  const [personaError, setPersonaError] = useState("");
  const [feed, setFeed] = useState<Feed | null>(null);
  const [feedError, setFeedError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [trace, setTrace] = useState<Trace | null>(null);
  const [traceError, setTraceError] = useState("");
  const [busy, setBusy] = useState<Set<string>>(new Set());
  const [removed, setRemoved] = useState<Set<string>>(new Set());
  const [done, setDone] = useState<Record<string, EventType>>({});
  const [panel, setPanel] = useState<Panel | null>(null);
  const [models, setModels] = useState<Models | null>(null);
  const [reload, setReload] = useState(0);
  const [tab, setTab] = useState<"feed" | "browse">(active ? "feed" : "browse"); // the catalogue ignores preferences
  const [shownActive, setShownActive] = useState(active);
  if (active !== shownActive) {
    // new or edited preferences (or saved ones after a reload): show the picks they shape
    setShownActive(active);
    if (active) setTab("feed");
  }
  const seq = useRef(0); // only the newest feed request may update the page
  const seen = useRef(new Set<string>());
  const refocus = useRef(false); // focus was on a card when the feed changed
  const inflight = useRef(new Set<string>()); // synchronous guard: state would lag a render behind fast clicks
  const you = persona === YOU;
  const needsId = you && !shop.sessionId; // your own session waits for the id you choose

  useEffect(() => {
    if (!ready) return;
    getPersonas()
      .then((p) => {
        setPersonas(p);
        setPersonaError("");
        pickDefault(p.map((x) => x.user_id));
      })
      .catch((e) => setPersonaError(errorText(e)));
    getModels().then(setModels).catch(() => setModels(null));
  }, [ready, pickDefault]);

  const load = useCallback(
    (quiet: boolean) => {
      if (!persona) return;
      const n = ++seq.current;
      Promise.resolve().then(() => {
        if (n !== seq.current) return;
        setRefreshing(true);
        if (!quiet) {
          setFeed(null);
          setRemoved(new Set());
          setDone(Object.fromEntries(storedLikes(session()).map((id): [string, EventType] => [id, "like"])));
        }
      });
      getFeed(persona, session(), active?.spec, active?.text)
        .then((f) => {
          if (n !== seq.current) return;
          refocus.current = !!document.getElementById("feed-list")?.contains(document.activeElement);
          setFeed(f);
          setFeedError("");
          setTrace(null);
          setTraceError("");
          getTrace(f)
            .then((t) => n === seq.current && setTrace(t))
            .catch((e) => n === seq.current && setTraceError(errorText(e)));
        })
        .catch((e) => n === seq.current && setFeedError(errorText(e)))
        .finally(() => n === seq.current && setRefreshing(false));
    },
    [persona, active, session],
  );

  useEffect(() => {
    // a refresh can drop the focused card (a clicked item joins the history): keep keyboard focus on the page
    if (refocus.current && document.activeElement === document.body) document.getElementById("feed-title")?.focus();
    refocus.current = false;
  }, [feed]);

  useEffect(() => {
    if (ready && !needsId) load(false);
  }, [ready, load, reload, needsId]);

  const view = useCallback(
    (id: string) => {
      const key = `${session()}:${id}`;
      if (DEMO || seen.current.has(key)) return;
      seen.current.add(key);
      sendEvent(session(), "view", id).catch(() => seen.current.delete(key)); // views are best-effort
    },
    [session],
  );

  async function act(item: Shown, type: EventType) {
    const id = item.item_id;
    if (inflight.current.has(id)) return; // one event per item at a time
    inflight.current.add(id);
    setBusy((b) => new Set(b).add(id));
    const drops = type === "hide" || type === "dislike";
    if (drops) setRemoved((r) => new Set(r).add(id));
    const sid = session();
    try {
      const r = await sendEvent(sid, type, id);
      if (type === "like" || type === "unlike") storeLike(sid, id, type === "like");
      if (type === "unlike")
        setDone((d) => {
          const n = { ...d };
          delete n[id];
          return n;
        });
      else if (!drops && type !== "click") setDone((d) => ({ ...d, [id]: type }));
      if (DEMO) {
        if (type !== "click") toast("Demo: this stays on the page. Live mode sends it to the engine.");
        return;
      }
      if (sid === session()) setCounts({ history: r.history_len ?? 0, hidden: r.hidden ?? 0 }); // not after a switch
      if (DONE[type]) toast(DONE[type], "ok");
      load(true);
    } catch (e) {
      if (drops)
        setRemoved((r) => {
          const n = new Set(r);
          n.delete(id);
          return n;
        });
      toast(`Couldn't send that ${type}: ${errorText(e)}`, "bad");
    } finally {
      inflight.current.delete(id);
      setBusy((b) => {
        const n = new Set(b);
        n.delete(id);
        return n;
      });
    }
  }

  const entryFor = (id: string) => trace?.items.find((t): t is TraceSelected => isSelected(t) && t.item === id);
  const open = (item: Shown) => {
    setPanel({ kind: "item", item, entry: entryFor(item.item_id), trace, traceError });
    act(item, "click");
  };
  const why = (item: Shown) => setPanel({ kind: "why", item, entry: entryFor(item.item_id), trace, traceError });
  const close = useCallback(() => setPanel(null), []);
  const newSession = () => (shop.resetSession(), setReload((r) => r + 1));

  const items = (feed?.items ?? []).filter((i) => !removed.has(i.item_id));
  const total = feed ? Object.values(feed.stage_ms).reduce((a, b) => a + b, 0) : 0;
  const cardProps = (it: Shown) => ({
    item: it, busy: busy.has(it.item_id), done: done[it.item_id], onOpen: () => open(it),
    onAction: (t: EventType) => act(it, t), onSeen: DEMO ? undefined : view,
  });

  return (
    <Container className="pt-10 pb-12">
      <HowItWorks />
      <div className="mt-10 grid grid-cols-1 gap-12 lg:grid-cols-[260px_minmax(0,1fr)]">
        <aside className="min-w-0 space-y-10 lg:sticky lg:top-24 lg:self-start">
          <section className="space-y-3">
            <Eyebrow as="h2">Shopper</Eyebrow>
            {personaError && <p role="alert" className="text-sm text-bad">{personaError}</p>}
            {!personas && !personaError && ready && <Skeleton className="h-11" />}
            {personas && (
              <Select label="Shopper" className="h-11 text-sm"
                value={you ? (shop.ownName ? `own:${shop.ownName}` : YOU) : (persona ?? personas[0]?.user_id ?? YOU)}
                onChange={(v) => {
                  // "own:" cannot clash with a persona id or a typed id: ID_RE has no ":"
                  if (v.startsWith("own:")) {
                    shop.startOwn(v.slice(4));
                    setReload((r) => r + 1);
                  } else if (v === YOU && you) newSession();
                  else setPersona(v);
                  if (v === YOU || v.startsWith("own:")) setTab("browse");
                }}
                options={[
                  ...shop.owned.map((n) => ({ value: `own:${n}`, label: n, hint: "your id" })),
                  { value: YOU, label: shop.owned.length ? "New id" : "You", hint: DEMO ? "live only" : shop.owned.length ? "start another" : "your own taste", disabled: DEMO },
                  ...personas.map((p) => ({ value: p.user_id, label: personaName(p.user_id), hint: `${p.history_len} past items` })),
                ]} />
            )}
          </section>

          <section className="space-y-3">
            <Eyebrow as="h2">Session</Eyebrow>
            {DEMO ? (
              <p className="text-sm leading-relaxed text-muted">Demo: your clicks stay on this page.</p>
            ) : (
              <>
                <p className="text-sm">
                  <span className="tabular-nums">{shop.counts?.history ?? "–"}</span> in history ·{" "}
                  <span className="tabular-nums">{shop.counts?.hidden ?? "–"}</span> hidden
                </p>
                <p className="truncate font-mono text-[11px] text-faint" title={shop.sessionId}>{shop.sessionId || "new session"}</p>
                <Button size="sm" onClick={newSession} disabled={!ready}>
                  <Icon name="refresh" className="size-3.5" />
                  {you ? "Use another id" : "Start over"}
                </Button>
              </>
            )}
          </section>

          <section className="space-y-3">
            <Eyebrow as="h2">Preferences</Eyebrow>
            <QuickPrefs />
          </section>

          {models && (
            <details className="text-xs text-muted">
              <summary className="cursor-pointer py-1 font-medium text-ink">Model bundle</summary>
              <dl className="mt-2 space-y-1">
                <div>Version <code>{models.version}</code></div>
                <div>Ranker <code>{models.ranker}</code></div>
                <div>Config <code>{models.config_hash}</code></div>
                <div>Features v{models.feature_version} · schema v{models.schema_version}</div>
              </dl>
            </details>
          )}
        </aside>

        <section aria-labelledby="feed-title" className="min-w-0 space-y-8">
          <div className="flex flex-col gap-4 border-b border-line pb-6 sm:flex-row sm:items-end sm:justify-between">
            <div className="space-y-2">
              <h1 id="feed-title" tabIndex={-1} className="font-serif text-5xl tracking-tight outline-none">
                {you ? "For you" : persona ? `For ${personaName(persona)}` : "Discover"}
                {feed && !needsId && (!you || tab === "feed") && <sup className="ml-1 align-super font-sans text-sm text-muted">({items.length})</sup>}
              </h1>
              <p className="text-sm text-muted">
                {you && tab === "browse"
                  ? "Like or open anything you'd buy. Your picks reshape as you go."
                  : trace
                    ? `${trace.candidates} candidates found · ${trace.filtered_out} filtered out · ranked in ${total.toFixed(1)} ms`
                    : feed
                      ? `Ready in ${total.toFixed(1)} ms`
                      : "Find, filter, rank and mix, live from the engine."}
                {active && feed?.preferences_status === "ok" && (!you || tab === "feed") && " · your preferences are on"}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              {you && !needsId && (
                <Segmented label="View" value={tab} onChange={setTab} options={[["browse", "Browse catalogue"], ["feed", "Your picks"]]} />
              )}
              {refreshing && feed && <span className="text-xs text-muted" role="status">Updating…</span>}
              {(!you || tab === "feed") && (
                <Button size="sm" onClick={() => load(true)} disabled={!ready || !persona || needsId || refreshing}>
                  <Icon name="refresh" className="size-3.5" />
                  Refresh
                </Button>
              )}
            </div>
          </div>

          <EngineGate>
            {needsId ? (
              <OwnIdForm onStart={(id) => (shop.startOwn(id), setTab("browse"))} />
            ) : you && tab === "browse" ? (
              <Catalogue removed={removed} cardProps={cardProps} onPick={open} />
            ) : feedError ? (
              <Notice tone="bad" title="Couldn't load the picks" action={<Button size="sm" onClick={() => load(false)}>Retry</Button>}>
                {feedError}
              </Notice>
            ) : !feed ? (
              <CardSkeletons />
            ) : items.length === 0 ? (
              <Empty title="Nothing left to show" action={<Button size="sm" onClick={newSession}>Start over</Button>}>
                {active ? "No product fits these preferences. Remove one and try again." : "You've hidden everything there was to show."}
              </Empty>
            ) : (
              <>
                {you && trace?.history_len === 0 && (
                  <Notice tone="accent" title="You're new here, so these are popular picks">
                    Like a few products in the catalogue and this feed becomes yours. (This is called a cold start.)
                  </Notice>
                )}
                <ul id="feed-list" className="grid grid-cols-2 gap-x-5 gap-y-10 md:grid-cols-3 xl:grid-cols-4">
                  {items.map((it) => (
                    <ProductCard key={it.item_id} {...cardProps(it)} trace={entryFor(it.item_id)} onWhy={() => why(it)} />
                  ))}
                </ul>
              </>
            )}
          </EngineGate>
          <p className="border-t border-line pt-5 text-xs text-faint">
            Photos come from Amazon and don&apos;t affect the picks. Star ratings are left out so later reviews can&apos;t leak
            into the test.
          </p>
        </section>
      </div>

      <Drawer open={!!panel} onClose={close} title={panel?.kind === "why" ? "Why this pick?" : "Product details"}>
        {panel?.kind === "item" && (
          <ProductPanel item={panel.item} entry={panel.entry} onWhy={() => setPanel({ ...panel, kind: "why" })} />
        )}
        {panel?.kind === "why" && (
          <div className="space-y-6">
            <p className="font-serif text-2xl leading-tight">{panel.item.title ?? panel.item.item_id}</p>
            <TracePanel entry={panel.entry} trace={panel.trace} error={panel.traceError} />
          </div>
        )}
      </Drawer>
    </Container>
  );
}

// Plain-language note: what the page shows, who the shoppers are, what each action does. Closed until asked.
function HowItWorks() {
  const b = "font-medium text-ink";
  return (
    <details className="group rounded-2xl border border-line bg-surface">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-6 py-5">
        <span>
          <span className="block font-serif text-2xl">What am I looking at?</span>
          <span className="mt-1 block text-sm text-muted">A look inside a real recommender, run for real Amazon shoppers.</span>
        </span>
        <Icon name="arrowRight" className="size-4 shrink-0 text-muted transition group-open:rotate-90" />
      </summary>
      <div className="grid gap-8 border-t border-line px-6 py-6 text-sm leading-relaxed lg:grid-cols-3">
        <div className="space-y-2">
          <p className="font-medium">Who are these shoppers?</p>
          <ul className="list-disc space-y-1.5 pl-4 text-muted">
            <li>Real people from the <b className={b}>Amazon Reviews 2023</b> dataset (McAuley Lab, UC San Diego), renamed Person 1 to Person 20.</li>
            <li>Picked at random from people with at least 5 past reviews who also reviewed something in the hidden <b className={b}>test period</b>.</li>
            <li>The model learned from every shopper in the data. These 20 are a window into it.</li>
            <li>Each category has its own 20 people: Person 1 in Video Games is not Person 1 in Electronics, so switching category starts over. <i>You</i> comes along, with a fresh history there.</li>
          </ul>
        </div>
        <div className="space-y-2">
          <p className="font-medium">How are the 20 picks made?</p>
          <ol className="list-decimal space-y-1.5 pl-4 text-muted">
            <li><b className={b}>Gather</b> (retrieval): five models each suggest up to 500 products: similar items (Item-kNN), taste patterns (BPR-MF), a neural two-tower model, what&apos;s popular, and text similarity (MiniLM).</li>
            <li><b className={b}>Clean up</b> (filtering): drop what the shopper already has, what they hid, and items with no title.</li>
            <li><b className={b}>Score</b> (ranking): a learned ranker rates every candidate (LightGBM LambdaRank for Video Games, logistic regression for Electronics).</li>
            <li><b className={b}>Mix</b> (re-ranking): MMR keeps the list varied, so it isn&apos;t twenty of one thing (Video Games only; it cost Electronics too much accuracy).</li>
            <li><b className={b}>Explain</b> (trace): “Why?” on a card shows the numbers behind it.</li>
          </ol>
        </div>
        <div className="space-y-2">
          <p className="font-medium">What do my actions do?</p>
          <ul className="list-disc space-y-1.5 pl-4 text-muted">
            <li><b className={b}>Like</b> or open a product: it joins this session&apos;s history and the next picks change. Click the heart again to undo a like.</li>
            <li><b className={b}>Hide</b> or <b className={b}>dislike</b>: gone for this session.</li>
            <li><b className={b}>Preferences</b> (left panel): change what it searches for, filters out and favours.</li>
            <li>Nothing retrains the model, and no other shopper is affected.</li>
            <li><b className={b}>Be the shopper:</b> choose <i>You</i>, pick an id, and like a few products. It starts from popular items (a cold start), then learns from you. Your ids last for this tab only; make a few to compare.{DEMO && " Needs live mode."}</li>
          </ul>
        </div>
      </div>
    </details>
  );
}

// Type preferences right here; the Preferences page has the full editor.
function QuickPrefs() {
  const { active, setActive } = useShopper();
  const [text, setText] = useState("");
  const [examples, setExamples] = useState<DemoPref[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    if (DEMO) demoPrefs().then(setExamples).catch((e) => setError(errorText(e)));
  }, []);

  async function apply(t: string) {
    const clean = t.trim();
    if (!clean || pending) return;
    setPending(true);
    setError("");
    try {
      const r = await parsePrefs(clean);
      if (r.status === "ok" && r.spec) {
        setActive({ spec: r.spec, text: clean });
        setText("");
      } else setError(r.detail || "Couldn't read that. Try saying it another way.");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setPending(false);
    }
  }

  if (active)
    return (
      <div className="space-y-3">
        <p className="text-sm italic text-muted">“{active.text}”</p>
        <ChipList spec={active.spec} onChange={DEMO ? undefined : (spec) => setActive({ spec, text: active.text })} />
        <div className="flex gap-3">
          <Link href="/preferences" className="inline-block px-1 py-1 text-xs font-medium text-accent hover:underline">Edit</Link>
          <button type="button" onClick={() => setActive(null)} className="px-1 py-1 text-xs font-medium text-muted hover:text-ink">Clear</button>
        </div>
      </div>
    );
  return (
    <div className="space-y-3">
      {DEMO ? (
        <ul className="space-y-1.5">
          {examples.map((e) => (
            <li key={e.text}>
              <button type="button" onClick={() => apply(e.text)} disabled={pending}
                className="w-full rounded-xl border border-line bg-surface px-3 py-2 text-left text-xs text-muted transition hover:border-ink/40 hover:text-ink">
                {e.text}
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <form onSubmit={(e) => (e.preventDefault(), apply(text))} className="space-y-2">
          <label htmlFor="quick-prefs" className="sr-only">What are you looking for?</label>
          <textarea id="quick-prefs" rows={3} maxLength={300} value={text} onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && (e.preventDefault(), apply(text))}
            placeholder="e.g. wireless headset under $80, not Logitech"
            className="w-full resize-none rounded-xl border border-field bg-surface p-3 text-sm leading-relaxed" />
          <Button type="submit" size="sm" variant="accent" disabled={!text.trim() || pending}>{pending ? "Reading…" : "Apply"}</Button>
        </form>
      )}
      {error && <p role="alert" className="text-xs text-bad">{error}</p>}
      <Link href="/preferences" className="inline-block py-1 text-xs font-medium text-accent hover:underline">More options</Link>
    </div>
  );
}

function OwnIdForm({ onStart }: { onStart: (id: string) => void }) {
  const [id, setId] = useState("");
  const ok = ID_RE.test(id);
  return (
    <form onSubmit={(e) => (e.preventDefault(), ok && onStart(id))}
      className="max-w-xl space-y-4 rounded-2xl border border-line bg-surface p-7">
      <p className="font-serif text-3xl">Start your own session</p>
      <p className="text-sm leading-relaxed text-muted">
        Your likes and hides stay with this id, in this tab only. Add more ids to compare them from the Shopper menu.
      </p>
      <label className="block space-y-1.5">
        <span className="text-xs font-medium text-muted">Your id</span>
        <input value={id} onChange={(e) => setId(e.target.value.trim())} placeholder="e.g. alex-games" autoComplete="off" maxLength={40}
          aria-invalid={id !== "" && !ok}
          className="h-11 w-full rounded-xl border border-field bg-bg px-4 text-sm" />
        <span className={`block text-xs ${id && !ok ? "text-bad" : "text-faint"}`}>3 to 40 letters, digits, - or _.</span>
      </label>
      <Button type="submit" variant="primary" disabled={!ok}>Start browsing <Icon name="arrowRight" /></Button>
    </form>
  );
}

// Catalogue (GET /items): popular first, or matching every search word. Liking here builds your history.
function Catalogue({ removed, cardProps, onPick }: {
  removed: Set<string>;
  cardProps: (it: Shown) => Omit<Parameters<typeof ProductCard>[0], "trace" | "onWhy">;
  onPick: (it: Shown) => void;
}) {
  const [q, setQ] = useState("");
  const [items, setItems] = useState<ItemDetails[]>([]);
  const [got, setGot] = useState(""); // the query the current items answer
  const [total, setTotal] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [focused, setFocused] = useState(false);
  const [sel, setSel] = useState(-1);
  const seq = useRef(0);
  const fetchPage = useCallback((query: string, offset: number) => {
    const n = ++seq.current;
    setLoading(true);
    browseCatalog(query, offset)
      .then((p) => {
        if (n !== seq.current) return;
        setItems((prev) => (offset ? [...prev, ...p.items] : p.items));
        setTotal(p.total);
        setGot(query);
        setError("");
      })
      .catch((e) => n === seq.current && setError(errorText(e)))
      .finally(() => n === seq.current && setLoading(false));
  }, []);
  useEffect(() => {
    const t = setTimeout(() => fetchPage(q.trim(), 0), 300); // debounce typing
    return () => clearTimeout(t);
  }, [q, fetchPage]);
  const shown = items.filter((i) => !removed.has(i.item_id));
  const typed = q.trim();
  const suggestions = focused && typed.length >= 2 && got === typed ? shown.slice(0, 6) : [];
  const pick = (it: ItemDetails) => (setFocused(false), onPick(it));
  return (
    <div className="space-y-8">
      <div className="relative max-w-xl">
        <label className="flex h-12 items-center gap-3 rounded-full border border-field bg-surface px-5 focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent">
          <Icon name="search" className="size-4 text-muted" />
          <span className="sr-only">Search the catalogue</span>
          <input type="search" value={q} maxLength={100} placeholder="Search products, e.g. controller, headset" autoComplete="off"
            role="combobox" aria-expanded={suggestions.length > 0} aria-controls="catalogue-suggestions"
            aria-activedescendant={sel >= 0 && suggestions[sel] ? `sug-${sel}` : undefined}
            onChange={(e) => (setQ(e.target.value), setSel(-1), setFocused(true))}
            onBlur={() => setFocused(false)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (sel < 0 || !suggestions[sel])) {
                e.preventDefault();
                setFocused(false); // close the suggestions: the grid below already lists every match
                return;
              }
              if (!suggestions.length) return;
              if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                e.preventDefault();
                setSel((s) => (e.key === "ArrowDown" ? Math.min(s + 1, suggestions.length - 1) : Math.max(s - 1, -1)));
              } else if (e.key === "Enter" && suggestions[sel]) {
                e.preventDefault();
                pick(suggestions[sel]);
              } else if (e.key === "Escape") setFocused(false);
            }}
            className="min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-faint" />
        </label>
        {suggestions.length > 0 && (
          <ul id="catalogue-suggestions" role="listbox" aria-label="Suggestions"
            className="absolute inset-x-0 top-full z-30 mt-2 overflow-hidden rounded-2xl border border-line bg-surface p-1.5 shadow-xl">
            {suggestions.map((it, i) => (
              <li key={it.item_id} id={`sug-${i}`} role="option" aria-selected={i === sel}
                onMouseDown={(e) => e.preventDefault()} onPointerEnter={() => setSel(i)} onClick={() => pick(it)}
                className={`flex cursor-pointer items-center justify-between gap-4 rounded-xl px-3 py-2.5 text-sm ${i === sel ? "bg-tile" : ""}`}>
                <span className="min-w-0">
                  <span className="block truncate">{it.title ?? it.item_id}</span>
                  <span className="block truncate text-xs text-muted">{it.store ?? "Unknown store"}</span>
                </span>
                {it.price != null && <span className="shrink-0 text-xs tabular-nums text-muted">{price(it.price)}</span>}
              </li>
            ))}
          </ul>
        )}
      </div>
      {error ? (
        <Notice tone="bad" title="Couldn't load the catalogue" action={<Button size="sm" onClick={() => fetchPage(typed, 0)}>Retry</Button>}>{error}</Notice>
      ) : total === 0 ? (
        <Empty title="No products match">Try fewer or different words.</Empty>
      ) : !items.length ? (
        <CardSkeletons />
      ) : (
        <>
          <p className="text-xs text-muted">{total?.toLocaleString("en-US")} products{got ? ` matching “${got}”` : ", most popular first"}</p>
          <ul className="grid grid-cols-2 gap-x-5 gap-y-10 md:grid-cols-3 xl:grid-cols-4">
            {shown.map((it) => <ProductCard key={it.item_id} {...cardProps(it)} />)}
          </ul>
          {total != null && items.length < total && (
            <div className="flex justify-center">
              <Button onClick={() => fetchPage(got, items.length)} disabled={loading}>{loading ? "Loading…" : "Show more"}</Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
