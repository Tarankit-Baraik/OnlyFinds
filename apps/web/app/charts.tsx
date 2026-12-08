"use client";

// Small HTML charts (no chart library): one measure per chart, values labelled at the bar tip, hover/focus tooltip,
// and every chart has a table or text twin on its page.
import { type ReactNode, useState } from "react";

export type BarRow = {
  key: string;
  label: string;
  value: number;
  ci?: [number, number] | null;
  highlight?: boolean;
  tip?: ReactNode;
  tag?: ReactNode;
};

export function HBars({ rows, digits = 4, max, label }: { rows: BarRow[]; digits?: number; max?: number; label: string }) {
  const [hover, setHover] = useState<string | null>(null);
  const top = max ?? Math.max(...rows.map((r) => Math.max(r.value, r.ci?.[1] ?? 0)), 1e-9);
  const pct = (v: number) => `${Math.min(100, (v / top) * 100)}%`;
  return (
    <ul role="list" aria-label={label} className="space-y-1">
      {rows.map((r) => (
        <li key={r.key} tabIndex={0} onMouseEnter={() => setHover(r.key)} onMouseLeave={() => setHover(null)}
          onFocus={() => setHover(r.key)} onBlur={() => setHover(null)}
          aria-label={`${r.label}: ${r.value.toFixed(digits)}${r.ci ? `, 95% CI ${r.ci[0].toFixed(digits)} to ${r.ci[1].toFixed(digits)}` : ""}`}
          className="group relative grid grid-cols-[minmax(0,11rem)_minmax(0,1fr)] items-center gap-4 rounded-lg px-2 py-1.5 outline-none hover:bg-tile/60 focus-visible:bg-tile/60 sm:grid-cols-[minmax(0,14rem)_minmax(0,1fr)]">
          <span className={`flex items-center gap-2 truncate text-sm ${r.highlight ? "font-medium text-ink" : "text-muted"}`}>
            <span className="truncate">{r.label}</span>
            {r.tag}
          </span>
          <span className="relative mr-14 flex h-6 items-center">
            <span className={`h-3.5 rounded-r-[4px] ${r.highlight ? "bg-accent" : "bg-chart-muted"}`} style={{ width: pct(r.value) }} />
            {r.ci && (
              <span className="absolute top-1/2 h-2.5 -translate-y-1/2 border-x border-ink/60" style={{ left: pct(r.ci[0]), width: `calc(${pct(r.ci[1])} - ${pct(r.ci[0])})` }}>
                <span className="absolute top-1/2 h-px w-full bg-ink/60" />
              </span>
            )}
            {/* label sits past the bar or the whisker, whichever ends later */}
            <span className="absolute text-xs tabular-nums text-muted" style={{ left: `calc(${pct(Math.max(r.value, r.ci?.[1] ?? 0))} + 8px)` }}>
              {r.value.toFixed(digits)}
            </span>
          </span>
          {hover === r.key && r.tip && (
            <span role="tooltip" className="pointer-events-none absolute top-full left-1/3 z-10 mt-1 w-64 rounded-xl border border-line bg-surface p-3 text-xs leading-relaxed shadow-lg">
              {r.tip}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

export function Columns({ cols, label, digits = 3 }: {
  cols: { key: string; label: string; sub?: string; value: number | null; tip?: ReactNode }[];
  label: string;
  digits?: number;
}) {
  const [hover, setHover] = useState<string | null>(null);
  const top = Math.max(...cols.map((c) => c.value ?? 0), 1e-9);
  return (
    <div role="list" aria-label={label} className="flex h-72 items-end gap-3 border-b border-line sm:gap-6">
      {cols.map((c) => (
        <div key={c.key} role="listitem" tabIndex={0} onMouseEnter={() => setHover(c.key)} onMouseLeave={() => setHover(null)}
          onFocus={() => setHover(c.key)} onBlur={() => setHover(null)}
          aria-label={`${c.label}: ${c.value == null ? "no data" : c.value.toFixed(digits)}${c.sub ? `, ${c.sub}` : ""}`}
          className="relative flex h-full flex-1 flex-col items-center justify-end gap-2 outline-none">
          <span className="text-xs tabular-nums text-muted">{c.value == null ? "n/a" : c.value.toFixed(digits)}</span>
          <span className={`w-full max-w-12 rounded-t-[4px] transition ${hover === c.key ? "bg-accent" : "bg-accent/75"}`}
            style={{ height: `${((c.value ?? 0) / top) * 80}%` }} />
          {hover === c.key && c.tip && (
            <span role="tooltip" className="pointer-events-none absolute bottom-full z-10 mb-2 w-52 rounded-xl border border-line bg-surface p-3 text-xs leading-relaxed shadow-lg">
              {c.tip}
            </span>
          )}
          <span className="absolute -bottom-12 w-full text-center text-xs leading-tight">
            <span className="block font-medium">{c.label}</span>
            {c.sub && <span className="block text-faint">{c.sub}</span>}
          </span>
        </div>
      ))}
    </div>
  );
}
