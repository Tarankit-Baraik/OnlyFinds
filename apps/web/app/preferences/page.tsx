"use client";

import { useRouter } from "next/navigation";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { ApiError, DEMO, type DemoPref, type ParseResult, type Spec, YOU, demoPrefs, errorText, parsePrefs, personaName } from "@/lib/api";
import { ChipList } from "../components";
import { useShopper } from "../providers";
import { Badge, Button, Card, Container, Eyebrow, Icon, Notice, PageHeader } from "../ui";

const MAX_CHARS = 300; // the parser's sanitizer cap (configs: gemini.max_chars)
const SUGGESTIONS = [
  "I want affordable wireless gaming headphones, preferably black, but not Logitech.",
  "Wireless controller under $60",
  "Noise cancelling headphones, max $200, at least 4 stars",
  "Anything but Sony, a fast SSD under $120",
];

const STATUS: Record<string, [string, "ok" | "warn" | "bad" | "neutral"]> = {
  ok: ["Understood and checked", "ok"],
  disabled: ["Gemini isn't set up on the server", "warn"],
  quota_exhausted: ["Today's Gemini budget is used up", "warn"],
  upstream_error: ["Gemini ran into an error", "bad"],
  timeout: ["Gemini didn't answer in time", "bad"],
  blocked: ["Gemini declined this request", "bad"],
  schema_invalid: ["Gemini's answer didn't pass the checks", "bad"],
  invalid_input: ["That text couldn't be used", "bad"],
  rate_limited: ["Too many tries at once. Wait a minute.", "warn"],
  demo_example_only: ["Demo: pick an example sentence", "neutral"],
};

function NumberField({ label, value, min, max, step, onChange, help }: {
  label: string;
  value: number | null;
  min: number;
  max: number;
  step: number;
  onChange: (v: number | null) => void;
  help: string;
}) {
  const [text, setText] = useState(value == null ? "" : String(value));
  const [prev, setPrev] = useState(value);
  if (value !== prev) {
    // the value changed outside this field (a chip was removed or a new parse arrived)
    setPrev(value);
    if (value == null ? text !== "" : Number(text) !== value) setText(value == null ? "" : String(value));
  }
  const n = Number(text);
  const bad = text !== "" && (!Number.isFinite(n) || n < min || n > max);
  return (
    <label className="block space-y-1.5">
      <span className="text-xs font-medium text-muted">{label}</span>
      <input type="number" inputMode="decimal" min={min} max={max} step={step} value={text} disabled={DEMO}
        aria-invalid={bad} placeholder="Any"
        onChange={(e) => {
          setText(e.target.value);
          const v = Number(e.target.value);
          if (e.target.value === "") onChange(null);
          else if (Number.isFinite(v) && v >= min && v <= max) onChange(v);
        }}
        className={`h-10 w-full rounded-xl border bg-surface px-3 text-sm tabular-nums outline-none disabled:opacity-60 ${bad ? "border-bad" : "border-line focus:border-ink/40"}`} />
      <span className={`block text-xs ${bad ? "text-bad" : "text-faint"}`}>{bad ? `Must be between ${min} and ${max}.` : help}</span>
    </label>
  );
}

// Keyed on saved preferences, so the editor fills in when a reload brings them back after the first render.
export default function PreferencesPage() {
  const { active } = useShopper();
  return <PreferencesEditor key={active ? "saved" : "none"} />;
}

function PreferencesEditor() {
  const router = useRouter();
  const { active, setActive, persona } = useShopper();
  const [text, setText] = useState(active?.text ?? "");
  const [examples, setExamples] = useState<DemoPref[]>([]);
  const [result, setResult] = useState<ParseResult | null>(active ? { status: "ok", spec: active.spec, detail: "" } : null);
  const [spec, setSpec] = useState<Spec | null>(active?.spec ?? null);
  const [parsedText, setParsedText] = useState(active?.text ?? "");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const seq = useRef(0);

  useEffect(() => {
    if (DEMO) demoPrefs().then(setExamples).catch((e) => setError(errorText(e)));
  }, []);

  async function parse(t = text) {
    const clean = t.trim();
    if (!clean || pending) return;
    const n = ++seq.current;
    setPending(true);
    setError("");
    try {
      const r = await parsePrefs(clean);
      if (n !== seq.current) return;
      setResult(r);
      setSpec(r.spec);
      setParsedText(clean);
    } catch (e) {
      if (n !== seq.current) return;
      if (e instanceof ApiError && e.code === "rate_limited") setResult({ status: "rate_limited", spec: null, detail: e.message });
      else setError(errorText(e));
    } finally {
      if (n === seq.current) setPending(false);
    }
  }

  function apply() {
    if (!spec) return;
    setActive({ spec, text: parsedText });
    router.push("/discover");
  }

  const st = result ? (STATUS[result.status] ?? [result.status, "neutral"]) : null;
  const setHard = (patch: Partial<Spec["hard"]>) => spec && setSpec({ ...spec, hard: { ...spec.hard, ...patch } });

  return (
    <Container className="pt-12 pb-12">
      <PageHeader wide eyebrow="Preferences" title={<>Say what you want,<br />in plain words.</>}>
        Gemini reads your sentence and turns it into a checked list of wishes: price limits, brands to skip, things you
        care about. The engine then uses that list to filter, search and boost. Gemini never picks the products itself.
      </PageHeader>

      <div className="grid grid-cols-1 gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <section className="space-y-6">
          {DEMO && (
            <Notice tone="accent" title="Demo: saved answers">
              Pick an example sentence below. Its Gemini reading and feed were recorded from the real API, so nothing is
              sent from here.
            </Notice>
          )}
          <form onSubmit={(e) => (e.preventDefault(), parse())} className="space-y-3">
            <label htmlFor="pref-text" className="text-sm font-medium">What are you looking for?</label>
            <textarea id="pref-text" rows={4} maxLength={MAX_CHARS} value={text} readOnly={DEMO}
              onChange={(e) => setText(e.target.value)}
              placeholder={DEMO ? "Choose an example below" : "e.g. Wireless controller under $60, not Logitech"}
              className="w-full resize-none rounded-2xl border border-line bg-surface p-4 text-base leading-relaxed outline-none focus:border-ink/30 read-only:bg-tile/60" />
            <div className="flex items-center justify-between gap-4">
              <span className="text-xs tabular-nums text-faint">{text.length}/{MAX_CHARS}</span>
              <Button type="submit" variant="accent" disabled={!text.trim() || pending}>
                {pending ? "Parsing…" : "Parse preferences"}
              </Button>
            </div>
          </form>

          <div className="space-y-3">
            <Eyebrow>{DEMO ? "Example sentences" : "Try one"}</Eyebrow>
            <ul className="flex flex-wrap gap-2">
              {(DEMO ? examples.map((e) => e.text) : SUGGESTIONS).map((s) => (
                <li key={s}>
                  <button type="button" onClick={() => (setText(s), DEMO && parse(s))}
                    className={`rounded-full border px-3.5 py-1.5 text-left text-xs transition ${s === text ? "border-ink bg-ink text-bg" : "border-line bg-surface text-muted hover:border-ink/40 hover:text-ink"}`}>
                    {s}
                  </button>
                </li>
              ))}
            </ul>
          </div>
          {error && <Notice tone="bad" title="Couldn't reach the parser" action={<Button size="sm" onClick={() => parse()}>Retry</Button>}>{error}</Notice>}
        </section>

        <section aria-live="polite">
          {!result ? (
            <Card className="flex h-full min-h-72 flex-col items-center justify-center gap-3 p-10 text-center">
              <Icon name="sparkle" className="size-6 text-faint" />
              <p className="font-serif text-2xl">Your wishes show up here</p>
              <p className="max-w-sm text-sm text-muted">
                Price limits, minimum rating, brands, what matters to you and what you&apos;re shopping for.
              </p>
            </Card>
          ) : (
            <Card className="space-y-8 p-7">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <Badge tone={st![1]}>{st![0]}</Badge>
                <span className="text-xs text-faint">
                  {result.parser ?? (DEMO ? "" : "Gemini")}
                  {result.cached && " · from cache"}
                  {result.latency_ms != null && ` · ${Math.round(result.latency_ms)} ms`}
                </span>
              </div>
              {result.status !== "ok" && (
                <p className="text-sm leading-relaxed text-muted">
                  {result.detail}
                  {result.status === "disabled" && " Recommendations still work without preferences."}
                </p>
              )}
              {spec && (
                <>
                  <div className="space-y-3">
                    <p className="text-sm font-medium">Constraints {DEMO ? "" : <span className="font-normal text-muted">(click to remove)</span>}</p>
                    <ChipList spec={spec} onChange={DEMO ? undefined : setSpec} />
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <NumberField label="Max price (USD)" value={spec.hard.max_price_usd} min={0} max={100000} step={1}
                      onChange={(v) => setHard({ max_price_usd: v })} help="Products without a price are left out." />
                    <NumberField label="Min average rating" value={spec.hard.min_avg_rating} min={1} max={5} step={0.5}
                      onChange={(v) => setHard({ min_avg_rating: v })} help="Average stars at the time, 1 to 5." />
                  </div>
                  <dl className="grid gap-x-8 gap-y-4 text-sm sm:grid-cols-2">
                    <Field k="Semantic query" v={spec.retrieval_text || "none"} />
                    <Field k="Use cases" v={spec.use_cases.join(", ") || "none"} />
                    <Field k="Negations" v={spec.negations.join(", ") || "none"} />
                    <Field k="Parser confidence" v={
                      <span className="flex items-center gap-2">
                        <span className="h-1.5 w-24 overflow-hidden rounded-full bg-tile"><span className="block h-full bg-accent" style={{ width: `${spec.confidence * 100}%` }} /></span>
                        <span className="tabular-nums">{spec.confidence.toFixed(2)}</span>
                      </span>
                    } />
                  </dl>
                  {spec.ambiguities.length > 0 && (
                    <Notice tone="warn" title="The parser flagged ambiguities">{spec.ambiguities.join(" · ")}</Notice>
                  )}
                  <div className="flex flex-col gap-3 border-t border-line pt-6 sm:flex-row sm:items-center sm:justify-between">
                    <p className="text-xs text-muted">
                      For {persona === YOU ? "your own session" : personaName(persona ?? "p00")} on Discover{DEMO ? " (demo: the saved feed for Person 1)" : ""}.
                    </p>
                    <Button variant="primary" onClick={apply} className="shrink-0 whitespace-nowrap">
                      Apply to Discover <Icon name="arrowRight" />
                    </Button>
                  </div>
                </>
              )}
            </Card>
          )}
        </section>
      </div>
    </Container>
  );
}

function Field({ k, v }: { k: string; v: ReactNode }) {
  return (
    <div className="space-y-1">
      <dt className="text-xs font-medium text-muted">{k}</dt>
      <dd>{v}</dd>
    </div>
  );
}
