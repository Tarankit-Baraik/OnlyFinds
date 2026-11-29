"use client";

import { useEffect, useState } from "react";
import { Bars } from "@/app/components";
import { getEvaluation, type Report } from "@/lib/api";

export default function EvaluationPage() {
  const [reports, setReports] = useState<Report[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    getEvaluation()
      .then((r) => setReports(r.reports))
      .catch((e) => setError(String(e.message ?? e)));
  }, []);
  const windows = [...new Set(reports.map((r) => r.window))];
  return (
    <section className="space-y-6">
      <h1 className="text-xl font-bold">Offline evaluation</h1>
      <p className="text-sm">
        Chronological holdout; full ranking over the catalog minus history; warm users only. W2 is validation, W3 is
        the test window (evaluated once). Offline metrics only: no uplift claims.
      </p>
      {error && <p role="alert" className="text-red-600">{error}</p>}
      {windows.map((w) => {
        const rows = reports.filter((r) => r.window === w);
        return (
          <div key={w} className="space-y-2">
            <h2 className="font-semibold">{w}: NDCG@20</h2>
            <Bars rows={rows.map((r) => [r.name, r.ndcg20])} />
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left">
                  <th>model</th>
                  <th>users</th>
                  <th>NDCG@20</th>
                  <th>Recall@20</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.name}>
                    <td>{r.name}</td>
                    <td>{r.n_users}</td>
                    <td>{r.ndcg20.toFixed(4)}</td>
                    <td>{r.recall20.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      })}
    </section>
  );
}
