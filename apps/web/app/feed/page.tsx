"use client";

import { useEffect, useRef, useState } from "react";
import { ItemCard, TraceDrawer } from "@/app/components";
import { DEMO, type Feed, getFeed, getPersonas, getTrace, type Persona, sendEvent, type Trace, type TraceItem } from "@/lib/api";

export default function FeedPage() {
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [persona, setPersona] = useState("");
  const [feed, setFeed] = useState<Feed | null>(null);
  const [trace, setTrace] = useState<Trace | null>(null);
  const [open, setOpen] = useState<TraceItem | null>(null);
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [error, setError] = useState("");
  const session = useRef("");
  // created on first use, never at render; randomUUID exists only in secure contexts (https, localhost)
  const sid = () =>
    (session.current ||= `web-${crypto.randomUUID?.() ?? Math.random().toString(36).slice(2) + Date.now().toString(36)}`);

  useEffect(() => {
    getPersonas()
      .then((p) => {
        setPersonas(p);
        if (p.length) {
          setPersona(p[0].user_id);
          load(p[0].user_id);
        }
      })
      .catch((e) => setError(String(e.message ?? e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- load personas once on mount
  }, []);

  async function load(p = persona) {
    if (!p) return;
    setError("");
    try {
      const f = await getFeed(p, sid());
      setFeed(f);
      setTrace(await getTrace(f));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function act(type: "click" | "hide", itemId: string) {
    await sendEvent(sid(), type, itemId);
    if (DEMO) {
      setHidden((h) => new Set(h).add(itemId)); // demo: no live session, so just drop it locally
      return;
    }
    await load();
  }

  const items = (feed?.items ?? []).filter((i) => !hidden.has(i.item_id));
  return (
    <section className="space-y-4">
      <h1 className="text-xl font-bold">Feed</h1>
      <label className="flex items-center gap-2">
        Persona
        <select className="rounded border p-1" value={persona} onChange={(e) => {
            setPersona(e.target.value);
            load(e.target.value);
          }}>
          {personas.map((p) => (
            <option key={p.user_id} value={p.user_id}>
              {p.user_id} ({p.history_len} past items)
            </option>
          ))}
        </select>
      </label>
      {error && <p role="alert" className="text-red-600">{error}</p>}
      {feed && (
        <p className="text-sm text-neutral-500">
          Preferences: {feed.preferences_status === "ok" ? "applied" : "none (use the Preferences page)"} · stages (ms):{" "}
          {Object.entries(feed.stage_ms).map(([k, v]) => `${k} ${v}`).join(", ")}
          {DEMO && " · demo: clicks and hides are not sent to a server"}
        </p>
      )}
      <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {items.map((it) => (
          <ItemCard
            key={it.item_id}
            item={it}
            onClick={() => act("click", it.item_id)}
            onHide={() => act("hide", it.item_id)}
            onTrace={() => setOpen(trace?.items.find((t) => t.item === it.item_id) ?? null)}
          />
        ))}
      </ul>
      <TraceDrawer entry={open} onClose={() => setOpen(null)} />
    </section>
  );
}
