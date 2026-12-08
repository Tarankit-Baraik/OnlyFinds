"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { type Simulation, errorText, getSimulation } from "@/lib/api";
import { Columns } from "../charts";
import { useStatus } from "../providers";
import { label as catLabel } from "../shell";
import { Badge, Button, Card, Container, Empty, Notice, PageHeader, SectionTitle, Skeleton, Stat, fmt, fmtInt } from "../ui";

const STEPS = [
  ["Serve", "The engine builds a 20-item feed from what the shopper did before the test period (W3)."],
  ["Check", "It's a hit if the shopper's real next item is in that feed."],
  ["Reveal", "That real item then joins their history as a click, hit or miss."],
  ["Repeat", "Up to 5 rounds per shopper, while they have real items left."],
];

export default function SimulationPage() {
  const status = useStatus();
  const [sim, setSim] = useState<Simulation | null | undefined>(undefined);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    if (status.state === "checking") return;
    let live = true;
    getSimulation()
      .then((s) => live && (setSim(s), setError("")))
      .catch((e) => live && setError(errorText(e)));
    return () => {
      live = false;
    };
  }, [status.state, reload]);

  return (
    <Container className="pt-12 pb-12">
      <PageHeader eyebrow={`Simulation${status.category ? ` · ${catLabel(status.category)}` : ""}`} title="Replaying real shopping trips"
        aside={<Badge tone="warn">Offline · recorded replay</Badge>}>
        Sampled shoppers step through what they really did in the test period, and the engine updates their session
        after each step. It replays history rather than running live, so it only gives credit for items people
        actually picked.
      </PageHeader>

      <section aria-labelledby="how" className="mb-14">
        <SectionTitle id="how" title="How the replay works" />
        <ol className="grid gap-5 md:grid-cols-4">
          {STEPS.map(([t, d], i) => (
            <li key={t}>
              <Card className="h-full space-y-3 p-6">
                <span className="inline-flex size-8 items-center justify-center rounded-full bg-accent-soft text-sm font-medium text-accent">{i + 1}</span>
                <p className="font-serif text-2xl">{t}</p>
                <p className="text-sm leading-relaxed text-muted">{d}</p>
              </Card>
            </li>
          ))}
        </ol>
      </section>

      {error && (
        <Notice tone="bad" title="Couldn't load the replay report" action={<Button size="sm" onClick={() => setReload((r) => r + 1)}>Retry</Button>}>
          {error}
        </Notice>
      )}
      {sim === undefined && !error && <Skeleton className="h-72" />}
      {sim === null && <Empty title="No simulation report">Run <code>python -m onlyfinds.evaluation.simulator</code> to create reports/&#123;category&#125;/simulation.json.</Empty>}

      {sim && (
        <div className="space-y-14">
          <section aria-labelledby="steps">
            <SectionTitle id="steps" title="Hit rate per step">
              Of the shoppers still in the replay at each step, the share whose next real item was in the {sim.K}-item
              feed. Later steps have few shoppers, so those numbers jump around.
            </SectionTitle>
            <Card className="px-6 pt-10 pb-20 sm:px-10">
              <Columns label="Hit rate per replay step"
                cols={sim.hit_rate_per_step.map((v, i) => ({
                  key: String(i),
                  label: `Step ${i + 1}`,
                  sub: `${fmtInt(sim.users_per_step[i])} shoppers`,
                  value: v,
                  tip: <>Step {i + 1}: {v == null ? "no data" : `${(v * 100).toFixed(1)}% hit rate`}<br />{fmtInt(sim.users_per_step[i])} shoppers replayed</>,
                }))} />
            </Card>
          </section>

          <section aria-labelledby="session">
            <SectionTitle id="session" title="Session-level results" />
            <Card className="grid gap-10 p-8 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="Shoppers replayed" value={fmtInt(sim.users)} note={`Feed size K = ${sim.K}`} />
              <Stat label="Overall hit rate" value={sim.hit_rate_overall != null ? `${(sim.hit_rate_overall * 100).toFixed(1)}%` : "n/a"} note="Across every step" />
              <Stat label="Catalogue coverage" value={fmt(sim.catalog_coverage, 3)} note="Share of the catalogue shown at least once" />
              <Stat label="Variety per feed · ILD" value={fmt(sim.mean_ild, 3)} note="Average intra-list diversity" />
              <Stat label="Repeats between steps" value={fmt(sim.repetition_between_steps, 3)} note="Share of a feed already shown one step earlier" />
              <Stat label="Hits that were discoveries" value={fmt(sim.discovery_rate_of_hits, 3)} note="Hits from a category new to the shopper" />
              <Stat label="Hits from the long tail" value={fmt(sim.tail_share_of_hits, 3)} note="Hits outside the bestsellers (the head with 2/3 of W0 activity)" />
            </Card>
          </section>

          <section className="grid items-start gap-6 lg:grid-cols-2">
            <Notice title="What this replay can't show">
              <ul className="mt-2 list-disc space-y-2.5 pl-4">
                <li>Items the shopper never saw count as misses, even ones they might have liked.</li>
                <li>Nobody logged what shoppers were shown, so this can&apos;t be corrected.</li>
                <li>Per-stage numbers: <Link className="text-accent underline" href="/evaluation">Evaluation</Link>.</li>
                <li>Try it yourself: <Link className="text-accent underline" href="/discover">Discover</Link>.</li>
              </ul>
            </Notice>
            {sim.provenance && (
              <Card className="space-y-3 p-6 text-sm">
                <p className="font-medium">Provenance</p>
                <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-muted">
                  {Object.entries(sim.provenance).map(([k, v]) => (
                    <div key={k} className="contents"><dt>{k.replace("_", " ")}</dt><dd className="truncate font-mono text-xs leading-5">{String(v)}</dd></div>
                  ))}
                </dl>
                <p className="text-xs text-faint">{sim.label}</p>
              </Card>
            )}
          </section>
        </div>
      )}
    </Container>
  );
}
