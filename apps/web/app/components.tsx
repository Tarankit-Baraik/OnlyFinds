"use client";

import Link from "next/link";
import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import {
  BASE, type EventType, type ItemDetails, type Policy, type SourceRanks, type Spec, type Trace,
  type TraceDropped, type TraceSelected, errorText, getItem,
} from "@/lib/api";
import { type StatusState, useStatus } from "./providers";
import { Badge, Button, Icon, type IconName, Notice, Skeleton, fmt } from "./ui";

export const SOURCES: Record<string, string> = {
  knn: "Item-kNN",
  mf: "BPR-MF",
  tt: "Two-tower",
  pop: "Popularity",
  sem: "Semantic (MiniLM)",
};

export const isSelected = (t: TraceSelected | TraceDropped): t is TraceSelected => "position" in t;

export function bestSource(ranks: SourceRanks | null | undefined): [string, number] | null {
  const hits = Object.entries(ranks ?? {}).filter((e): e is [string, number] => e[1] != null);
  return hits.length ? hits.reduce((a, b) => (b[1] < a[1] ? b : a)) : null;
}

export const price = (p: number | null) => (p != null ? `$${p.toFixed(2)}` : null);
const monogram = (it: ItemDetails) => ((it.store || it.title || "?").match(/[A-Za-z0-9]/)?.[0] ?? "?").toUpperCase();

// Product photo from the dataset's Amazon CDN URL; the store monogram stands in when there is none or it fails.
export function Photo({ item, big = false }: { item: ItemDetails; big?: boolean }) {
  const [broken, setBroken] = useState(false);
  if (!item.image || broken)
    return <span className={`font-serif text-faint/70 ${big ? "text-8xl" : "text-7xl"}`} aria-hidden="true">{monogram(item)}</span>;
  return (
    // eslint-disable-next-line @next/next/no-img-element -- remote catalogue photos, shown as-is rather than proxied by the Next server
    <img src={item.image} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={() => setBroken(true)}
      className="max-h-[78%] max-w-[78%] object-contain mix-blend-multiply dark:rounded-xl dark:bg-white dark:p-3 dark:mix-blend-normal" />
  );
}

// ---------- themed dropdown (a native <select> menu cannot be styled)
export type Option<T extends string> = { value: T; label: string; hint?: string; disabled?: boolean };

export function Select<T extends string>({ value, options, onChange, label, align = "left", className = "" }: {
  value: T;
  options: readonly Option<T>[];
  onChange: (v: T) => void;
  label: string;
  align?: "left" | "right";
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const id = useId();
  const at = Math.max(0, options.findIndex((o) => o.value === value));
  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => root.current?.contains(e.target as Node) || setOpen(false);
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);
  const show = () => (setHi(at), setOpen(true));
  const pick = (o?: Option<T>) => {
    if (!o || o.disabled) return;
    setOpen(false);
    if (o.value !== value) onChange(o.value);
  };
  const step = (d: number) => setHi((h) => (h + d + options.length) % options.length);
  return (
    <div ref={root} className={`relative ${className}`}>
      <button type="button" role="combobox" aria-haspopup="listbox" aria-expanded={open} aria-controls={id} aria-label={`${label}: ${options[at]?.label ?? ""}`}
        aria-activedescendant={open ? `${id}-${hi}` : undefined} onClick={() => (open ? setOpen(false) : show())}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            if (open) step(e.key === "ArrowDown" ? 1 : -1);
            else show();
          } else if (open && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            pick(options[hi]);
          } else if (e.key === "Escape" || e.key === "Tab") setOpen(false);
        }}
        className="flex h-full w-full items-center justify-between gap-2 rounded-full border border-line bg-surface pr-3 pl-4 text-left font-medium transition hover:border-ink/40">
        <span className="truncate">{options[at]?.label ?? label}</span>
        <Icon name="chevronDown" className={`size-3.5 shrink-0 text-muted transition ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <ul id={id} role="listbox" aria-label={label}
          className={`absolute top-full z-50 mt-2 max-h-80 min-w-full overflow-y-auto rounded-2xl border border-line bg-surface p-1.5 shadow-xl ${align === "right" ? "right-0" : "left-0"}`}>
          {options.map((o, i) => (
            <li key={o.value} id={`${id}-${i}`} role="option" aria-selected={o.value === value} aria-disabled={o.disabled || undefined}
              onPointerEnter={() => setHi(i)} onClick={() => pick(o)}
              className={`flex cursor-pointer items-center gap-3 rounded-xl px-3 py-2 text-sm whitespace-nowrap ${i === hi ? "bg-tile" : ""} ${o.disabled ? "cursor-not-allowed opacity-45" : ""}`}>
              <Icon name="check" className={`size-3.5 shrink-0 ${o.value === value ? "text-accent" : "invisible"}`} />
              <span className="flex-1">{o.label}</span>
              {o.hint && <span className="text-xs text-muted">{o.hint}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// ---------- engine status gate (live mode never falls back to demo data)
export function EngineGate({ children }: { children: ReactNode }) {
  const s = useStatus();
  const msg: Partial<Record<StatusState, [string, ReactNode]>> = {
    checking: ["Connecting…", `Reaching the API at ${BASE}.`],
    offline: ["Can't reach the API", <>Start it from the repo root with <code className="rounded bg-tile px-1">uvicorn onlyfinds.api.app:serve --factory</code> (or <code className="rounded bg-tile px-1">docker compose up</code>), then retry. It should be at {BASE}.</>],
    db_down: ["The API is up, but its database isn't", "Check DATABASE_URL (default sqlite:///onlyfinds.db) or start Postgres, then retry."],
    no_engine: ["No model loaded", "The API found no verified model in artifacts/{category}/bundles/LATEST (or ONLYFINDS_BUNDLE). Export one with pipelines/export_artifacts.py, restart the API, then retry."],
  };
  const m = msg[s.state];
  if (!m) return <>{children}</>;
  return (
    <Notice tone={s.state === "checking" ? "neutral" : "bad"} title={m[0]}
      action={s.state !== "checking" && <Button size="sm" onClick={s.retry}><Icon name="refresh" className="size-3.5" />Retry</Button>}>
      {m[1]}
    </Notice>
  );
}

// ---------- product card
const ACTIONS: [EventType, IconName, string][] = [
  ["like", "heart", "Like: more like this. Click again to undo"],
  ["dislike", "thumbsDown", "Dislike: not for me"],
  ["hide", "eyeOff", "Hide: don't show this again"],
];

export function ProductCard({ item, trace, busy, done, onOpen, onAction, onWhy, onSeen }: {
  item: ItemDetails & { position?: number };
  trace?: TraceSelected;
  busy: boolean;
  done?: EventType;
  onOpen: () => void;
  onAction: (t: EventType) => void;
  onWhy?: () => void; // catalogue items have no trace
  onSeen?: (id: string) => void;
}) {
  const ref = useRef<HTMLLIElement>(null);
  const id = item.item_id;
  useEffect(() => {
    // a view = card at least half visible for one second, once per mount
    const el = ref.current;
    if (!el || !onSeen || typeof IntersectionObserver === "undefined") return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const io = new IntersectionObserver(([e]) => {
      clearTimeout(timer);
      if (e.isIntersecting) timer = setTimeout(() => (onSeen(id), io.disconnect()), 1000);
    }, { threshold: 0.5 });
    io.observe(el);
    return () => (clearTimeout(timer), io.disconnect());
  }, [onSeen, id]);
  const src = bestSource(trace?.source_ranks);
  const title = item.title ?? item.item_id;
  return (
    <li ref={ref} className="group flex flex-col">
      <div className="relative aspect-[4/5] overflow-hidden rounded-2xl bg-tile">
        <button type="button" onClick={onOpen} aria-label={`Open details: ${title}`}
          className="absolute inset-0 flex items-center justify-center transition group-hover:bg-ink/[0.03]">
          <span className="flex size-full items-center justify-center transition group-hover:scale-105"><Photo item={item} /></span>
        </button>
        <span className="pointer-events-none absolute top-3 left-3 max-w-[70%] truncate rounded-full bg-surface/90 px-2.5 py-1 text-[11px] font-medium text-muted">
          {item.category ?? "Uncategorized"}
        </span>
        {item.position != null && (
          <span className="pointer-events-none absolute top-3 right-3 text-xs font-medium tabular-nums text-faint">
            #{item.position + 1}
          </span>
        )}
        <div className="absolute inset-x-3 bottom-3 flex flex-wrap-reverse items-center justify-between gap-2 transition [@media(hover:hover)]:translate-y-1 [@media(hover:hover)]:opacity-0 [@media(hover:hover)]:group-focus-within:translate-y-0 [@media(hover:hover)]:group-focus-within:opacity-100 [@media(hover:hover)]:group-hover:translate-y-0 [@media(hover:hover)]:group-hover:opacity-100">
          <div className="flex gap-1.5">
            {ACTIONS.map(([t, icon, help]) => (
              <button key={t} type="button" disabled={busy} onClick={() => onAction(t === "like" && done === "like" ? "unlike" : t)}
                title={help} aria-label={`${t}: ${title}`} aria-pressed={done === t}
                className={`inline-flex size-11 items-center justify-center rounded-full border border-line shadow-sm transition hover:scale-105 disabled:opacity-50 ${done === t ? "bg-ink text-bg" : "bg-surface text-ink"}`}>
                <Icon name={icon} />
              </button>
            ))}
          </div>
          {onWhy && (
            <button type="button" onClick={onWhy} title="Why was this recommended?" aria-label={`Why was ${title} recommended?`}
              className="inline-flex ml-auto h-11 items-center gap-1.5 rounded-full border border-line bg-surface px-3 text-xs font-medium shadow-sm transition hover:scale-105">
              <Icon name="info" className="size-3.5" />
              Why?
            </button>
          )}
        </div>
      </div>
      <div className="mt-3 flex items-start justify-between gap-3">
        <button type="button" onClick={onOpen} className="line-clamp-2 text-left text-sm leading-snug font-medium hover:underline">
          {title}
        </button>
        {item.price != null && <span className="shrink-0 text-sm tabular-nums">{price(item.price)}</span>}
      </div>
      <p className="mt-1 truncate text-xs text-muted">{item.store ?? "Unknown store"}</p>
      {src && (
        <p className="mt-1.5 text-[11px] text-faint">
          Best retrieval rank: <span className="text-muted">{SOURCES[src[0]] ?? src[0]} #{src[1] + 1}</span>
        </p>
      )}
    </li>
  );
}

export function CardSkeletons({ n = 8 }: { n?: number }) {
  return (
    <ul className="grid grid-cols-2 gap-x-5 gap-y-10 md:grid-cols-3 xl:grid-cols-4" aria-label="Loading recommendations">
      {Array.from({ length: n }, (_, i) => (
        <li key={i} className="space-y-3">
          <Skeleton className="aspect-[4/5] rounded-2xl" />
          <Skeleton className="h-4 w-4/5" />
          <Skeleton className="h-3 w-1/3" />
        </li>
      ))}
    </ul>
  );
}

// ---------- drawer
export function Drawer({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const back = document.activeElement as HTMLElement | null;
    // a real modal: everything outside the drawer is inert, so Tab and screen readers stay inside it
    const off: HTMLElement[] = [];
    for (let n: HTMLElement | null = root.current; n && n !== document.body; n = n.parentElement)
      for (const s of Array.from(n.parentElement?.children ?? []) as HTMLElement[])
        if (s !== n && !s.inert) {
          s.inert = true;
          off.push(s);
        }
    panel.current?.focus();
    const key = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", key);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", key);
      document.body.style.overflow = "";
      off.forEach((s) => (s.inert = false));
      // the opened card may have left the feed (a click refreshes it): then land on the page content
      (back?.isConnected ? back : document.getElementById("main"))?.focus();
    };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div ref={root} className="fixed inset-0 z-50">
      <div className="absolute inset-0 bg-ink/25 backdrop-blur-[2px]" onClick={onClose} aria-hidden="true" />
      <div ref={panel} tabIndex={-1} role="dialog" aria-modal="true" aria-label={title}
        className="absolute inset-y-0 right-0 flex w-full max-w-lg flex-col border-l border-line bg-surface shadow-2xl outline-none">
        <div className="flex items-center justify-between border-b border-line px-6 py-3">
          <p className="text-sm font-medium">{title}</p>
          <button type="button" onClick={onClose} aria-label="Close" className="inline-flex size-8 items-center justify-center rounded-full hover:bg-tile">
            <Icon name="x" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
      </div>
    </div>
  );
}

function Row({ k, v, help }: { k: string; v: ReactNode; help?: string }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-4 border-b border-line py-2.5 text-sm last:border-0">
      <dt className="text-muted">
        {k}
        {help && <span className="block text-xs text-faint">{help}</span>}
      </dt>
      <dd className="text-right tabular-nums">{v}</dd>
    </div>
  );
}

// ---------- product details (GET /items/{id})
export function ProductPanel({ item, entry, onWhy }: { item: ItemDetails & { position?: number; score?: number | null }; entry?: TraceSelected; onWhy: () => void }) {
  const [details, setDetails] = useState<ItemDetails | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    getItem(item).then((d) => live && setDetails(d)).catch((e) => live && setError(errorText(e)));
    return () => {
      live = false;
    };
  }, [item]);
  const d = details ?? item;
  return (
    <div className="space-y-5">
      <div className="flex gap-5">
        {/* isolate keeps the photo's mix-blend inside this tile: unisolated, Chrome drops the drawer's backdrop blur */}
        <div className="isolate flex size-44 shrink-0 items-center justify-center rounded-2xl bg-tile">
          <Photo item={d} big />
        </div>
        <div className="min-w-0 space-y-1.5">
          <p className="text-xs text-muted">{d.category ?? "Uncategorized"}</p>
          <h2 className="font-serif text-xl leading-snug">{d.title ?? d.item_id}</h2>
          <p className="text-lg tabular-nums">{price(d.price) ?? <span className="text-sm text-muted">Price not listed</span>}</p>
        </div>
      </div>
      {error && <Notice tone="bad" title="Could not load item details">{error}</Notice>}
      <dl>
        <Row k="Store (brand proxy)" v={d.store ?? "unknown"} />
        <Row k="Parent ASIN" v={<code className="text-xs">{d.item_id}</code>} />
        {item.position != null && <Row k="Feed position" v={`#${item.position + 1}`} />}
        {item.score != null && <Row k="Ranker score" v={fmt(item.score)} help="Raw model output: only the order matters" />}
      </dl>
      {item.position != null && (
        <Button variant="primary" onClick={onWhy} disabled={!entry} className="w-full">
          <Icon name="info" />
          Why was this recommended?
        </Button>
      )}
    </div>
  );
}

// ---------- trace explanation (GET /feed/{request_id}/trace)
export function TracePanel({ entry, trace, error }: { entry?: TraceSelected; trace: Trace | null; error?: string }) {
  if (error) return <Notice tone="warn" title="Trace unavailable">{error}</Notice>;
  if (!trace || !entry) return <Notice title="No trace entry for this item">The trace for this feed has no entry for it.</Notice>;
  const ranks = Object.entries(entry.source_ranks ?? {});
  const p: Policy = trace.policy;
  return (
    <div className="space-y-10">
      <section className="space-y-3">
        <h3 className="font-serif text-2xl">1 · Retrieved</h3>
        <p className="text-sm leading-relaxed text-muted">
          Five sources each rank up to 500 products for this shopper. Below is where this one sat in each list.
          Sources with a quota add candidates; every rank is also a clue for the ranker.
        </p>
        <ul className="space-y-2">
          {ranks.map(([s, r]) => (
            <li key={s} className="flex items-center gap-3 text-sm">
              <span className="w-36 shrink-0 text-muted">{SOURCES[s] ?? s}</span>
              <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-tile">
                {r != null && <span className="block h-full rounded-full bg-accent" style={{ width: `${Math.max(4, 100 - (r / 500) * 100)}%` }} />}
              </span>
              <span className="w-24 shrink-0 text-right tabular-nums">{r != null ? `#${r + 1}` : <span className="text-faint">not in list</span>}</span>
            </li>
          ))}
        </ul>
        <p className="text-xs text-faint">
          {trace.candidates} candidates in this feed · {trace.filtered_out} filtered out (already seen, hidden, no
          title{trace.preferences ? ", preferences" : ""}) · {trace.hidden} hidden this session.
        </p>
      </section>
      <section className="space-y-3">
        <h3 className="font-serif text-2xl">2 · Ranked</h3>
        <dl>
          <Row k="Ranker score" v={fmt(entry.ranker_score)} help="What the learned ranker gave it" />
          <Row k="Normalized relevance" v={fmt(entry.rel_norm, 3)} help="That score, scaled 0 to 1 within this feed" />
          {entry.preference_match != null && (
            <Row k="Preference match" v={fmt(entry.preference_match, 3)} help={`Cosine to the preference text, blended with weight ${trace.preferences?.blend_w ?? "?"}`} />
          )}
        </dl>
      </section>
      <section className="space-y-3">
        <h3 className="font-serif text-2xl">3 · Re-ranked</h3>
        <dl>
          <Row k="Novelty boost" v={`+${fmt(entry.novelty_boost, 4)}`} help={`Bounded by novelty_w = ${p.novelty_w}`} />
          <Row k="Diversity penalty" v={`−${fmt(entry.diversity_penalty, 4)}`} help={`(1 − λ) × similarity to items above; λ = ${p.lam}`} />
          <Row k="MMR score" v={fmt(entry.mmr, 4)} help="Its score when this slot was filled" />
          <Row k="Final position" v={`#${entry.position + 1}`} />
          <Row k="Caps relaxed" v={entry.cap_relaxed ? "yes" : "no"} help={`Category cap ${p.cat_cap}, brand cap ${p.brand_cap}; relaxed only if the feed would run short`} />
        </dl>
      </section>
      <section className="space-y-3">
        <h3 className="font-serif text-2xl">Request</h3>
        <div className="flex flex-wrap gap-2">
          {Object.entries(trace.stage_ms).map(([k, v]) => <Badge key={k}>{k} {v} ms</Badge>)}
          <Badge>history {trace.history_len}</Badge>
        </div>
        {trace.preferences && (
          <p className="text-xs leading-relaxed text-muted">
            Preferences excluded:{" "}
            {Object.entries(trace.preferences.excluded_by).map(([k, v]) => `${k} ${v.toLocaleString("en-US")}`).join(", ") || "none"}
            {trace.preferences.text_retrieval && " · semantic retrieval followed the preference text"}
          </p>
        )}
        <Link href="/docs/ranking" className="inline-flex items-center gap-1 text-xs text-accent hover:underline">
          How ranking and MMR work <Icon name="arrowRight" className="size-3" />
        </Link>
      </section>
    </div>
  );
}

// ---------- preference chips (shared by Discover and Preferences)
export type SpecChip = { key: string; label: string; remove: (s: Spec) => Spec };

export function specChips(spec: Spec): SpecChip[] {
  const h = spec.hard;
  const withHard = (s: Spec, patch: Partial<Spec["hard"]>) => ({ ...s, hard: { ...s.hard, ...patch } });
  const out: SpecChip[] = [];
  if (h.max_price_usd != null) out.push({ key: "max", label: `Under $${h.max_price_usd}`, remove: (s) => withHard(s, { max_price_usd: null }) });
  if (h.min_avg_rating != null) out.push({ key: "min", label: `Rated ≥ ${h.min_avg_rating}`, remove: (s) => withHard(s, { min_avg_rating: null }) });
  h.brands_include.forEach((b) => out.push({ key: `in-${b}`, label: `Brand: ${b}`, remove: (s) => withHard(s, { brands_include: s.hard.brands_include.filter((x) => x !== b) }) }));
  h.brands_exclude.forEach((b) => out.push({ key: `out-${b}`, label: `Not ${b}`, remove: (s) => withHard(s, { brands_exclude: s.hard.brands_exclude.filter((x) => x !== b) }) }));
  if (spec.price_preference !== "unspecified")
    out.push({ key: "pp", label: `Price: ${spec.price_preference}`, remove: (s) => ({ ...s, price_preference: "unspecified" }) });
  spec.desired_attributes.forEach((a) =>
    out.push({ key: `a-${a.aspect}`, label: `${a.aspect.replaceAll("_", " ")} (${a.importance})`, remove: (s) => ({ ...s, desired_attributes: s.desired_attributes.filter((x) => x.aspect !== a.aspect) }) }));
  spec.intent_categories.forEach((c) =>
    out.push({ key: `c-${c}`, label: `Looking for: ${c}`, remove: (s) => ({ ...s, intent_categories: s.intent_categories.filter((x) => x !== c) }) }));
  return out;
}

export function ChipList({ spec, onChange }: { spec: Spec; onChange?: (s: Spec) => void }) {
  const chips = specChips(spec);
  if (!chips.length) return <p className="text-sm text-muted">No hard limits found. The text alone steers the search.</p>;
  return (
    <ul className="flex flex-wrap gap-2" aria-label="Preference constraints">
      {chips.map((c) => (
        <li key={c.key}>
          {onChange ? (
            <button type="button" onClick={() => onChange(c.remove(spec))} aria-label={`Remove ${c.label}`}
              className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface py-1.5 pr-2.5 pl-3.5 text-xs font-medium hover:border-ink/40">
              {c.label}
              <Icon name="x" className="size-3 text-muted" />
            </button>
          ) : (
            <span className="inline-flex rounded-full border border-line bg-surface px-3.5 py-1.5 text-xs font-medium">{c.label}</span>
          )}
        </li>
      ))}
    </ul>
  );
}
