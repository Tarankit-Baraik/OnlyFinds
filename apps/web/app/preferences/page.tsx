"use client";

import { useEffect, useState } from "react";
import { ItemCard } from "@/app/components";
import { DEMO, type DemoPref, demoPrefs, type Feed, getFeed, type ParseResult, parsePrefs, type Spec } from "@/lib/api";

type Hard = { max_price_usd?: number | null; min_avg_rating?: number | null; brands_include?: string[]; brands_exclude?: string[] };

function chips(spec: Spec): [string, string, () => Spec][] {
  const hard = (spec.hard ?? {}) as Hard;
  const out: [string, string, () => Spec][] = [];
  const withHard = (h: Hard) => ({ ...spec, hard: { ...hard, ...h } });
  if (hard.max_price_usd != null) out.push(["max price", `$${hard.max_price_usd}`, () => withHard({ max_price_usd: null })]);
  if (hard.min_avg_rating != null) out.push(["min rating", `${hard.min_avg_rating}`, () => withHard({ min_avg_rating: null })]);
  (hard.brands_include ?? []).forEach((b) =>
    out.push(["brand", b, () => withHard({ brands_include: (hard.brands_include ?? []).filter((x) => x !== b) })]));
  (hard.brands_exclude ?? []).forEach((b) =>
    out.push(["not brand", b, () => withHard({ brands_exclude: (hard.brands_exclude ?? []).filter((x) => x !== b) })]));
  if (spec.price_preference && spec.price_preference !== "unspecified")
    out.push(["price", String(spec.price_preference), () => ({ ...spec, price_preference: "unspecified" })]);
  ((spec.desired_attributes ?? []) as { aspect: string; importance: string }[]).forEach((a) =>
    out.push(["wants", `${a.aspect} (${a.importance})`, () => ({
      ...spec,
      desired_attributes: (spec.desired_attributes as { aspect: string }[]).filter((x) => x.aspect !== a.aspect),
    })]));
  return out;
}

export default function PreferencesPage() {
  const [text, setText] = useState("");
  const [examples, setExamples] = useState<DemoPref[]>([]);
  const [result, setResult] = useState<ParseResult | null>(null);
  const [spec, setSpec] = useState<Spec | null>(null);
  const [feed, setFeed] = useState<Feed | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (DEMO) demoPrefs().then(setExamples).catch((e) => setError(String(e)));
  }, []);

  async function parse() {
    setError("");
    setFeed(null);
    try {
      const r = await parsePrefs(text);
      setResult(r);
      setSpec(r.spec);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function apply() {
    if (!spec) return;
    try {
      setFeed(DEMO ? (examples.find((e) => e.text === text)?.feed ?? null) : await getFeed("p00", undefined, spec));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <section className="space-y-4">
      <h1 className="text-xl font-bold">Preferences</h1>
      {DEMO && (
        <label className="flex flex-col gap-1">
          Example sentences (demo has stored parses only)
          <select className="rounded border p-1" value={text} onChange={(e) => setText(e.target.value)}>
            <option value="">choose…</option>
            {examples.map((e) => (
              <option key={e.text} value={e.text}>{e.text}</option>
            ))}
          </select>
        </label>
      )}
      <label className="flex flex-col gap-1">
        What are you looking for?
        <textarea className="rounded border p-2" rows={3} maxLength={300} value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      <button type="button" className="rounded bg-blue-600 px-3 py-1 text-white" onClick={parse} disabled={!text.trim()}>
        Parse
      </button>
      {error && <p role="alert" className="text-red-600">{error}</p>}
      {result && (
        <div className="space-y-2">
          <p>
            Status: <strong>{result.status}</strong>
            {result.parser && ` (parser: ${result.parser})`}
            {result.status !== "ok" && ` · preferences unavailable: ${result.detail}`}
          </p>
          {spec && (
            <>
              <ul className="flex flex-wrap gap-2" aria-label="Parsed preferences (click to remove)">
                {chips(spec).map(([k, v, remove]) => (
                  <li key={k + v}>
                    <button type="button" className="rounded-full border px-3 py-0.5 text-sm" onClick={() => setSpec(remove())}>
                      {k}: {v} ×
                    </button>
                  </li>
                ))}
              </ul>
              {((spec.ambiguities ?? []) as string[]).length > 0 && (
                <p className="text-sm">Unclear: {(spec.ambiguities as string[]).join("; ")}</p>
              )}
              <button type="button" className="rounded border px-3 py-1" onClick={apply}>
                Show feed with these preferences
              </button>
            </>
          )}
        </div>
      )}
      {feed && (
        <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {feed.items.map((it) => (
            <ItemCard key={it.item_id} item={it} />
          ))}
        </ul>
      )}
    </section>
  );
}
