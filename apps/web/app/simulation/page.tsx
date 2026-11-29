"use client";

import { useEffect, useState } from "react";
import { Bars } from "@/app/components";
import { getSimulation, type Simulation } from "@/lib/api";

export default function SimulationPage() {
  const [sim, setSim] = useState<Simulation | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    getSimulation()
      .then(setSim)
      .catch((e) => setError(String(e.message ?? e)));
  }, []);
  return (
    <section className="space-y-4">
      <h1 className="text-xl font-bold">
        Simulation <span className="rounded bg-amber-200 px-2 text-sm text-amber-900">simulated</span>
      </h1>
      <p className="text-sm">
        Replay of logged test-window interactions: each step serves a feed, counts a hit if the user&apos;s next real
        item is in it, then reveals that item as a click. Replay credits only interactions that actually happened.
      </p>
      {error && <p role="alert" className="text-red-600">{error}</p>}
      {sim && (
        <>
          <Bars
            rows={sim.hit_rate_per_step.map((v, i) => [`step ${i + 1} (${sim.users_per_step[i]} users)`, v ?? 0])}
            fmt={(v) => v.toFixed(3)}
          />
          <ul className="list-disc pl-6 text-sm">
            <li>{sim.users} users, feed size {sim.K}</li>
            <li>catalog coverage {sim.catalog_coverage.toFixed(4)}</li>
            <li>mean intra-list diversity {sim.mean_ild.toFixed(3)}</li>
            <li>repetition between steps {sim.repetition_between_steps?.toFixed(3) ?? "n/a"}</li>
            <li>new-category share of hits {sim.discovery_rate_of_hits?.toFixed(3) ?? "n/a"}</li>
            <li>long-tail share of hits {sim.tail_share_of_hits?.toFixed(3) ?? "n/a"}</li>
          </ul>
        </>
      )}
    </section>
  );
}
