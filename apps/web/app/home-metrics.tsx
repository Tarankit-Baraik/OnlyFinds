"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { type Summary, errorText, getEvaluation } from "@/lib/api";
import { useStatus } from "./providers";
import { label } from "./shell";
import { Icon, Skeleton, Stat, fmt, fmtInt } from "./ui";

// Headline results from the same evaluation summary the Evaluation page uses (demo fixture or live API).
export function HomeMetrics() {
  const status = useStatus();
  const [data, setData] = useState<Summary | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (status.state === "checking") return;
    getEvaluation().then(setData).catch((e) => setError(errorText(e)));
  }, [status.state]);
  const find = (n: string) => data?.reports.find((r) => r.window === "W3" && r.name === n);
  const final = find("rerank"), pop = find("pop"), rnd = find("random");
  const p95 = data?.latency?.concurrency["1"]?.total?.p95;
  if (error) return <p className="text-sm text-muted">Results unavailable: {error} <Link href="/evaluation" className="text-accent underline">Open Evaluation</Link></p>;
  if (!final) return <Skeleton className="h-28" />;
  return (
    <div className="space-y-6">
      <ul className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4 lg:gap-0 lg:divide-x lg:divide-line">
        {[
          <Stat key="n" label="How well it ranks · NDCG@20" value={fmt(final.ndcg20)} note={`Bestsellers alone: ${fmt(pop?.ndcg20)}. Random: ${fmt(rnd?.ndcg20)}.`} />,
          <Stat key="r" label="Next review in the top 20 · Recall@20" value={`${((final.recall20) * 100).toFixed(1)}%`}
            note={`Bestsellers alone: ${pop ? (pop.recall20 * 100).toFixed(1) : "n/a"}%`} />,
          <Stat key="c" label="Catalogue it shows · Coverage@20" value={final.coverage20 != null ? `${(final.coverage20 * 100).toFixed(1)}%` : "n/a"}
            note={`Bestsellers alone: ${pop?.coverage20 != null ? (pop.coverage20 * 100).toFixed(2) : "n/a"}%`} />,
          <Stat key="t" label="Time to build a feed · p95" value={p95 != null ? `${p95} ms` : "n/a"} note={data?.latency ? `Target: under ${data.latency.budget_feed_p95_ms} ms` : undefined} />,
        ].map((s) => <li key={s.key} className="lg:px-8 lg:first:pl-0 lg:last:pr-0">{s}</li>)}
      </ul>
      <p className="flex flex-wrap items-center justify-between gap-4 border-t border-line pt-5 text-xs text-muted">
        <span>
          {label(data?.category ?? status.category)} · tested once on a later period it never saw, {fmtInt(final.n_users)} real
          shoppers · lab results, not sales figures
        </span>
        <Link href="/evaluation" className="inline-flex items-center gap-1 font-medium text-accent hover:underline">
          All results <Icon name="arrowRight" className="size-3" />
        </Link>
      </p>
    </div>
  );
}
