"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { type Report, type Summary, errorText, getEvaluation } from "@/lib/api";
import { type BarRow, HBars } from "../charts";
import { SOURCES } from "../components";
import { useStatus } from "../providers";
import { label as catLabel } from "../shell";
import { Badge, Button, Card, Container, Eyebrow, Notice, PageHeader, SectionTitle, Segmented, Skeleton, Stat, fmt, fmtInt } from "../ui";

const MODEL: Record<string, string> = {
  random: "Random",
  pop: "Popularity",
  pop_cat: "Popularity × category",
  knn: "Item-kNN",
  mf: "BPR-MF",
  tt: "Two-tower",
  sem: "Semantic (MiniLM)",
  union: "Merged candidates",
  union_order: "Merged candidates",
  ranker: "Learned ranker",
  ranker_lambdarank: "LightGBM LambdaRank",
  ranker_lgbm_binary: "LightGBM binary",
  ranker_logistic: "Logistic regression",
  rerank: "Final: ranker + MMR",
  rerank_none: "Ranker, no re-rank",
  rerank_policy: "Ranker + MMR policy",
};

const GROUPS: [string, string[]][] = [
  ["Baselines", ["random", "pop", "pop_cat"]],
  ["Retrieval sources (alone)", ["knn", "mf", "tt", "sem"]],
  ["Combined retrieval", ["union", "union_order"]],
  ["Ranking", ["ranker", "ranker_logistic", "ranker_lgbm_binary", "ranker_lambdarank"]],
  ["Re-ranking", ["rerank", "rerank_none", "rerank_policy"]],
];
const groupOf = (name: string) => GROUPS.find(([, names]) => names.includes(name))?.[0] ?? "Other";
const order = (name: string) => GROUPS.flatMap(([, n]) => n).indexOf(name);

const METRICS = [
  { key: "NDCG@20", what: "Ranking quality of the top 20: a hit counts more the higher it sits (log discount), normalized by the best possible order.", why: "Users see the top of the feed first; order matters, not only membership.", dir: "Higher is better", stage: "Ranking and re-ranking; also every baseline" },
  { key: "Recall@20", what: "Share of a user's held-out items that appear anywhere in the top 20.", why: "Did the feed contain what the user went on to review at all?", dir: "Higher is better", stage: "Retrieval (at 100/300/500) and the final feed (at 20)" },
  { key: "Coverage@20", what: "Share of the catalog vocabulary recommended to at least one user in the top 20.", why: "Low coverage means everyone sees the same head items.", dir: "Higher is broader (not automatically better)", stage: "Beyond-accuracy, final feed" },
  { key: "Novelty@20", what: "Mean −log2 popularity share (W0) of recommended items: higher means less popular items.", why: "Measures how much the feed leans on bestsellers.", dir: "Higher is more novel", stage: "Beyond-accuracy, final feed" },
  { key: "ILD@20", what: "Intra-list diversity: mean pairwise embedding distance among the top 20.", why: "MMR re-ranking trades a little accuracy for a less repetitive list.", dir: "Higher is more diverse", stage: "Re-ranking" },
  { key: "Latency p50 / p95", what: "Median and 95th-percentile feed time, in-process (no HTTP, no LLM), per stage.", why: "The feed must fit an interactive budget (p95 ≤ 150 ms).", dir: "Lower is better", stage: "Serving" },
];

export default function EvaluationPage() {
  const status = useStatus();
  const [data, setData] = useState<Summary | null>(null);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const [win, setWin] = useState<"W3" | "W2">("W3");
  const [metric, setMetric] = useState<"ndcg20" | "recall20">("ndcg20");
  const [n, setN] = useState<"100" | "300" | "500">("300");

  useEffect(() => {
    if (status.state === "checking") return;
    let live = true;
    getEvaluation()
      .then((d) => live && (setData(d), setError("")))
      .catch((e) => live && setError(errorText(e)));
    return () => {
      live = false;
    };
  }, [status.state, reload]);

  const rows = (data?.reports ?? []).filter((r) => r.window === win).sort((a, b) => order(a.name) - order(b.name));
  const w3 = (name: string) => data?.reports.find((r) => r.window === "W3" && r.name === name);
  const final = w3("rerank"), pop = w3("pop"), ranker = w3("ranker");
  const rerankOff = final && ranker && final.ndcg20 === ranker.ndcg20 && final.recall20 === ranker.recall20;
  const lat = data?.latency;
  const run = data?.test_runs?.[0];
  const category = data?.category ?? status.category;

  const bar = (r: Report): BarRow => ({
    key: r.name,
    label: MODEL[r.name] ?? r.name,
    value: r[metric],
    ci: r[`${metric}_ci`] ?? null,
    highlight: r.name === "rerank" || (win === "W2" && r.name === "rerank_policy"),
    tip: (
      <>
        <b className="font-medium">{MODEL[r.name] ?? r.name}</b> ({r.name}, {r.window})<br />
        NDCG@20 {fmt(r.ndcg20)} {r.ndcg20_ci && `[${fmt(r.ndcg20_ci[0])}, ${fmt(r.ndcg20_ci[1])}]`}<br />
        Recall@20 {fmt(r.recall20)} {r.recall20_ci && `[${fmt(r.recall20_ci[0])}, ${fmt(r.recall20_ci[1])}]`}<br />
        {fmtInt(r.n_users)} users
      </>
    ),
  });

  return (
    <Container className="pt-12 pb-12">
      <PageHeader eyebrow={`Evaluation${category ? ` · ${catLabel(category)}` : ""}`} title="How well does it work?">
        Models learn from the past and are scored on what shoppers reviewed later, ranked against the whole catalogue.
        These are lab results, not sales figures.
      </PageHeader>

      {error && (
        <Notice tone="bad" title="Could not load evaluation results" action={<Button size="sm" onClick={() => setReload((r) => r + 1)}>Retry</Button>}>
          {error}
        </Notice>
      )}
      {!data && !error && <Skeleton className="h-64" />}

      {data && (
        <div className="space-y-14">
          {final && (
            <section aria-labelledby="headline">
              <div className="mb-8 flex flex-wrap items-center gap-3">
                <h2 id="headline" className="font-serif text-3xl">The final system, on the test period</h2>
                <Badge tone="accent">W3 · tested once</Badge>
                <Badge>{fmtInt(final.n_users)} users</Badge>
              </div>
              <Card className="grid gap-8 p-8 sm:grid-cols-2 lg:grid-cols-5">
                <Stat label="NDCG@20" value={fmt(final.ndcg20)} note={<>95% CI {final.ndcg20_ci ? `${fmt(final.ndcg20_ci[0])}–${fmt(final.ndcg20_ci[1])}` : "n/a"}<br />Popularity: {fmt(pop?.ndcg20)}</>} />
                <Stat label="Recall@20" value={fmt(final.recall20)} note={<>95% CI {final.recall20_ci ? `${fmt(final.recall20_ci[0])}–${fmt(final.recall20_ci[1])}` : "n/a"}<br />Popularity: {fmt(pop?.recall20)}</>} />
                <Stat label="Coverage@20" value={fmt(final.coverage20, 3)} note={<>Share of catalog shown<br />Popularity: {fmt(pop?.coverage20, 4)}</>} />
                <Stat label="ILD@20" value={fmt(final.ild20, 3)} note={<>Intra-list diversity<br />Popularity: {fmt(pop?.ild20, 3)}</>} />
                <Stat label="Feed p95 latency" value={lat ? `${lat.concurrency["1"]?.total?.p95 ?? "n/a"} ms` : "n/a"}
                  note={lat ? <>1 request at a time, in-process<br />Budget {lat.budget_feed_p95_ms} ms</> : "No latency report"} />
              </Card>
              {rerankOff && (
                <p className="mt-4 text-sm text-muted">
                  Here the final system is the ranker alone: no mixing policy stayed within the 5% accuracy rule set before
                  testing (NDCG@20 on W2), so re-ranking is off. See <Link className="text-accent underline" href="/docs/ranking">Ranking and re-ranking</Link>.
                </p>
              )}
            </section>
          )}

          <section aria-labelledby="ladder">
            <div className="mb-12 flex justify-center">
              <Segmented size="lg" label="Window" value={win} onChange={setWin} options={[["W3", "W3 · final test"], ["W2", "W2 · validation"]]} />
            </div>
            <div className="mb-8 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
              <SectionTitle id="ladder" title="Model comparison">
                Each bar is one model, scored on {win === "W3" ? "the test period (run once)" : "the validation period, used to pick models"}.
                Whiskers show the 95% confidence range. Hover a bar for details.
              </SectionTitle>
              <Segmented label="Metric" value={metric} onChange={setMetric} options={[["ndcg20", "NDCG@20"], ["recall20", "Recall@20"]]} />
            </div>
            <Card className="space-y-8 p-6 sm:p-8">
              {GROUPS.concat([["Other", []]]).map(([g]) => {
                const gr = rows.filter((r) => groupOf(r.name) === g);
                if (!gr.length) return null;
                const top = Math.max(...rows.map((r) => Math.max(r[metric], r[`${metric}_ci`]?.[1] ?? 0)));
                return (
                  <div key={g} className="space-y-2">
                    <Eyebrow>{g}</Eyebrow>
                    <HBars rows={gr.map(bar)} max={top} label={`${g}: ${metric === "ndcg20" ? "NDCG@20" : "Recall@20"}`} />
                  </div>
                );
              })}
            </Card>
            <details className="mt-6 rounded-2xl border border-line bg-surface p-6 open:pb-8">
              <summary className="cursor-pointer text-sm font-medium">Table view · all metrics ({win})</summary>
              <div className="mt-6 overflow-x-auto">
                <table className="w-full min-w-[720px] text-sm">
                  <thead className="text-left text-xs text-muted">
                    <tr className="border-b border-line">
                      {["Model", "Stage", "Users", "NDCG@20 [95% CI]", "Recall@20 [95% CI]", "Coverage@20", "Novelty@20", "ILD@20"].map((h) => (
                        <th key={h} className="py-2 pr-4 font-medium">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="tabular-nums">
                    {rows.map((r) => (
                      <tr key={r.name} className="border-b border-line last:border-0">
                        <td className="py-2.5 pr-4 font-medium">{MODEL[r.name] ?? r.name} <span className="text-xs text-faint">{r.name}</span></td>
                        <td className="pr-4 text-muted">{groupOf(r.name)}</td>
                        <td className="pr-4">{fmtInt(r.n_users)}</td>
                        <td className="pr-4">{fmt(r.ndcg20)} {r.ndcg20_ci && <span className="text-faint">[{fmt(r.ndcg20_ci[0])}, {fmt(r.ndcg20_ci[1])}]</span>}</td>
                        <td className="pr-4">{fmt(r.recall20)} {r.recall20_ci && <span className="text-faint">[{fmt(r.recall20_ci[0])}, {fmt(r.recall20_ci[1])}]</span>}</td>
                        <td className="pr-4">{fmt(r.coverage20)}</td>
                        <td className="pr-4">{fmt(r.novelty20, 2)}</td>
                        <td>{fmt(r.ild20, 3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </section>

          {data.retrieval && (
            <section aria-labelledby="retrieval">
              <div className="mb-8 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
                <SectionTitle id="retrieval" title="Retrieval recall (W2)">
                  How often each source finds the shopper&apos;s later items in its top N, before ranking ({fmtInt(data.retrieval.n_users)} users).
                  Sources that can&apos;t beat popularity at Recall@300 add no candidates (quota 0), but the ranker still uses their ranks.
                </SectionTitle>
                <Segmented label="Candidates per source" value={n} onChange={setN} options={[["100", "Top 100"], ["300", "Top 300"], ["500", "Top 500"]]} />
              </div>
              <Card className="p-6 sm:p-8">
                <HBars label={`Recall@${n} by retrieval source`} digits={3}
                  rows={Object.entries(data.retrieval.recall).map(([s, m]) => {
                    const q = data.retrieval!.quotas[s];
                    return {
                      key: s,
                      label: s === "union" ? "Merged (with quotas)" : (SOURCES[s] ?? s),
                      value: m[`recall@${n}`] ?? 0,
                      highlight: s === "union",
                      tag: q != null ? <Badge tone={q > 0 ? "accent" : "neutral"}>quota {q}</Badge> : undefined,
                      tip: <>Recall@100 {fmt(m["recall@100"], 3)} · @300 {fmt(m["recall@300"], 3)} · @500 {fmt(m["recall@500"], 3)}</>,
                    };
                  })} />
                <p className="mt-6 text-xs text-muted">
                  The merged list holds {data.retrieval.N_candidates} candidates per shopper, taken in turn from each source with a quota, without duplicates.
                </p>
              </Card>
            </section>
          )}

          {lat && (
            <section aria-labelledby="latency">
              <SectionTitle id="latency" title="Serving latency">
                {lat.requests} feed requests ({lat.scope}). Target: p95 under {lat.budget_feed_p95_ms} ms.
                {lat.hardware?.cpu && ` Measured on ${lat.hardware.logical_cpus} logical CPUs, ${lat.hardware.ram_gb} GB RAM.`}
              </SectionTitle>
              <div className="grid gap-6 lg:grid-cols-2">
                {Object.entries(lat.concurrency).map(([c, stages]) => (
                  <Card key={c} className="p-6 sm:p-8">
                    <div className="mb-5 flex items-center justify-between">
                      <p className="text-sm font-medium">Concurrency {c}</p>
                      <Badge tone={lat.within_budget[c] ? "ok" : "bad"}>{lat.within_budget[c] ? "within budget" : "over budget"}</Badge>
                    </div>
                    <table className="w-full text-sm tabular-nums">
                      <thead className="text-left text-xs text-muted">
                        <tr className="border-b border-line"><th className="py-2 font-medium">Stage</th><th className="font-medium">p50 ms</th><th className="font-medium">p95 ms</th><th className="font-medium">p99 ms</th></tr>
                      </thead>
                      <tbody>
                        {Object.entries(stages).map(([s, p]) => (
                          <tr key={s} className={`border-b border-line last:border-0 ${s === "total" ? "font-medium" : ""}`}>
                            <td className="py-2 capitalize">{s}</td><td>{p.p50}</td><td>{p.p95}</td><td>{p.p99}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </Card>
                ))}
              </div>
            </section>
          )}

          <section aria-labelledby="glossary">
            <SectionTitle id="glossary" title="What the metrics mean" />
            <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
              {METRICS.map((m) => (
                <Card key={m.key} className="space-y-3 p-6">
                  <p className="font-serif text-2xl">{m.key}</p>
                  <p className="text-sm leading-relaxed">{m.what}</p>
                  <p className="text-sm leading-relaxed text-muted">{m.why}</p>
                  <div className="flex flex-wrap gap-2 pt-1">
                    <Badge tone="accent">{m.dir}</Badge>
                    <Badge>{m.stage}</Badge>
                  </div>
                </Card>
              ))}
            </div>
          </section>

          <section aria-labelledby="protocol">
            <SectionTitle id="protocol" title="Protocol">
              Reviews are split by date at the 60%, 75% and 87.5% marks. Every feature uses only data from before the moment
              it predicts. <Link className="text-accent underline" href="/docs/evaluation-protocol">Full protocol</Link>.
            </SectionTitle>
            <div className="flex overflow-hidden rounded-2xl border border-line text-xs">
              {[["W0", "Train retrieval", 60], ["W1", "Ranker labels", 15], ["W2", "Validation · tuning", 12.5], ["W3", "Test · once", 12.5]].map(([w, t, p]) => (
                <div key={w} style={{ width: `${p}%` }} className={`space-y-1 border-r border-line p-4 last:border-0 ${w === "W3" ? "bg-accent-soft" : w === "W2" ? "bg-tile" : "bg-surface"}`}>
                  <p className="font-medium">{w}</p>
                  <p className="text-muted">{t}</p>
                </div>
              ))}
            </div>
            {run && (
              <p className="mt-4 text-sm text-muted">
                Test run recorded on {run.utc.slice(0, 10)} (config <code className="rounded bg-tile px-1">{run.config_hash}</code>)
                {run.forced ? ", a forced re-run that was logged" : ""}. The code refuses a second test run with the same config.
              </p>
            )}
          </section>
        </div>
      )}
    </Container>
  );
}
