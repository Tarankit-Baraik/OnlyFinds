"use client";

import { useSyncExternalStore } from "react";
import { CATEGORIES, demoCategory, type Item, setDemoCategory, type TraceItem } from "@/lib/api";

export function CategorySwitch() {
  // server render uses the default; the client reads the stored choice (no hydration mismatch)
  const cat = useSyncExternalStore(() => () => {}, demoCategory, () => CATEGORIES[0]);
  return (
    <label className="flex items-center gap-1 text-sm">
      Category
      <select
        className="rounded border border-neutral-300 bg-transparent px-1 py-0.5 dark:border-neutral-700"
        value={cat}
        onChange={(e) => setDemoCategory(e.target.value)}
      >
        {CATEGORIES.map((c) => (
          <option key={c} value={c}>
            {c.replace("_", " ")}
          </option>
        ))}
      </select>
    </label>
  );
}

export function ItemCard({ item, onClick, onHide, onTrace }: {
  item: Item;
  onClick?: () => void;
  onHide?: () => void;
  onTrace?: () => void;
}) {
  return (
    <li className="flex flex-col gap-1 rounded border border-neutral-300 p-3 dark:border-neutral-700">
      <span className="text-xs text-neutral-500">#{item.position + 1} · {item.category ?? "uncategorized"}</span>
      <span className="font-medium">{item.title ?? item.item_id}</span>
      <span className="text-sm">
        {item.store ?? "unknown store"} · {item.price != null ? `$${item.price.toFixed(2)}` : "price unknown"}
      </span>
      <div className="mt-auto flex gap-2 pt-2 text-sm">
        {onClick && (
          <button type="button" className="rounded bg-blue-600 px-2 py-1 text-white" onClick={onClick}>
            Click
          </button>
        )}
        {onHide && (
          <button type="button" className="rounded border px-2 py-1" onClick={onHide}>
            Hide
          </button>
        )}
        {onTrace && (
          <button type="button" className="rounded border px-2 py-1" onClick={onTrace}>
            Why?
          </button>
        )}
      </div>
    </li>
  );
}

export function TraceDrawer({ entry, onClose }: { entry: TraceItem | null; onClose: () => void }) {
  if (!entry) return null;
  return (
    <aside
      role="dialog"
      aria-label="Recommendation trace"
      className="fixed inset-y-0 right-0 w-full max-w-md overflow-auto border-l bg-white p-4 shadow-xl dark:bg-neutral-900"
    >
      <div className="mb-2 flex items-center justify-between">
        <h2 className="font-bold">Trace for {entry.item}</h2>
        <button type="button" className="rounded border px-2" onClick={onClose}>
          Close
        </button>
      </div>
      <dl className="grid grid-cols-2 gap-1 text-sm">
        {Object.entries(entry).map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-neutral-500">{k}</dt>
            <dd className="break-all">{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd>
          </div>
        ))}
      </dl>
    </aside>
  );
}

export function Bars({ rows, max, fmt = (v) => v.toFixed(4) }: {
  rows: [string, number][];
  max?: number;
  fmt?: (v: number) => string;
}) {
  const top = max ?? Math.max(...rows.map(([, v]) => v), 1e-9);
  const h = 22;
  return (
    <svg role="img" aria-label="bar chart" width="100%" height={rows.length * h + 4} viewBox={`0 0 600 ${rows.length * h + 4}`}>
      {rows.map(([label, v], i) => (
        <g key={label} transform={`translate(0 ${i * h})`}>
          <text x="0" y="15" fontSize="12" fill="currentColor">{label}</text>
          <rect x="140" y="4" width={(380 * v) / top} height="14" className="fill-blue-600" />
          <text x={146 + (380 * v) / top} y="15" fontSize="12" fill="currentColor">{fmt(v)}</text>
        </g>
      ))}
    </svg>
  );
}
