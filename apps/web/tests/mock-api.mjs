// Mock of the OnlyFinds /api/v1 contract, served from the recorded demo fixtures, so the live-mode frontend can be
// exercised without a trained bundle. It mimics shapes and error codes only: it does not recommend anything.
// Usage: npm run mock-api   (port 8000, or MOCK_PORT); then run the web app with NEXT_PUBLIC_DEMO=0.
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import { fileURLToPath } from "node:url";

const DIR = new URL("../public/demo/Video_Games/", import.meta.url);
const json = (f) => JSON.parse(readFileSync(new URL(f, DIR), "utf-8"));
const SESSION_RE = /^[A-Za-z0-9_-]{1,64}$/;
const EVENTS = new Set(["view", "click", "like", "unlike", "hide", "dislike"]);

export function start({ port = 8000, delayMs = 0 } = {}) {
  const personas = json("personas.json");
  const feeds = Object.fromEntries(personas.map((p) => [p.user_id, json(`feed_${p.user_id}.json`)]));
  const items = new Map(Object.values(feeds).flatMap((f) => f.items.map((it) => [it.item_id, it])));
  const traces = new Map();
  const sessions = new Map();
  let n = 0;

  const server = createServer(async (req, res) => {
    const send = (status, body) => {
      res.writeHead(status, {
        "content-type": "application/json",
        "access-control-allow-origin": "*",
        "access-control-allow-methods": "GET, POST",
        "access-control-allow-headers": "content-type",
      });
      res.end(body === undefined ? "" : JSON.stringify(body));
    };
    const error = (status, code, message) => send(status, { error: { code, message } });
    if (req.method === "OPTIONS") return send(204);
    let raw = "";
    for await (const chunk of req) raw += chunk;
    if (delayMs) await new Promise((r) => setTimeout(r, delayMs));
    let body = {};
    try {
      body = raw ? JSON.parse(raw) : {};
    } catch {
      return error(422, "invalid_request", "body: invalid JSON");
    }
    const path = new URL(req.url, "http://x").pathname.replace(/^\/api\/v1/, "");
    const route = `${req.method} ${path}`;

    if (route === "GET /health") return send(200, { status: "ok", category: "Video_Games", engine: "ready" });
    if (route === "GET /personas") return send(200, personas);
    if (route === "GET /models")
      return send(200, { version: "mock", category: "Video_Games", config_hash: "mock", schema_version: "1", feature_version: "mock", git_commit: "mock", ranker: "mock", policy: feeds.p00.trace.policy });
    if (route === "GET /evaluation/summary") return send(200, { ...json("evaluation.json"), simulation: json("simulation.json") });
    if (route === "POST /feed") {
      const feed = feeds[body.user_id];
      if (!feed) return error(404, "not_found", `unknown persona ${body.user_id}`);
      if (body.session_id !== undefined && !SESSION_RE.test(body.session_id)) return error(422, "invalid_request", "body.session_id: invalid");
      const request_id = `mock${++n}`;
      traces.set(request_id, feed.trace);
      const out = { ...feed, request_id, preferences_status: body.spec ? "ok" : "none" };
      delete out.trace; // the live API serves traces from their own endpoint
      return send(200, out);
    }
    if (req.method === "GET" && /^\/feed\/[^/]+\/trace$/.test(path)) {
      const t = traces.get(path.split("/")[2]);
      return t ? send(200, t) : error(404, "not_found", "no trace for request");
    }
    const details = ({ item_id, title, category, store, price, image }) => ({ item_id, title, category, store, price, image: image ?? null });
    if (route === "GET /items") {
      const url = new URL(req.url, "http://x").searchParams;
      const words = (url.get("q") ?? "").toLowerCase().split(/\s+/).filter(Boolean);
      const hits = [...items.values()].filter((it) => words.every((w) => (it.title ?? "").toLowerCase().includes(w)));
      const offset = Number(url.get("offset") ?? 0), limit = Number(url.get("limit") ?? 24);
      if (limit > 48) return error(422, "invalid_request", "query.limit: at most 48");
      return send(200, { items: hits.slice(offset, offset + limit).map(details), total: hits.length, offset, limit });
    }
    if (req.method === "GET" && path.startsWith("/items/")) {
      const it = items.get(decodeURIComponent(path.slice(7)));
      return it ? send(200, details(it)) : error(404, "not_found", "unknown item");
    }
    if (route === "POST /events") {
      if (!SESSION_RE.test(body.session_id ?? "") || !EVENTS.has(body.type)) return error(422, "invalid_request", "body: invalid event");
      if (!items.has(body.item_id)) return error(404, "not_found", `unknown item ${body.item_id}`);
      const s = sessions.get(body.session_id) ?? { history: new Set(), hidden: new Set() };
      sessions.set(body.session_id, s);
      if (body.type === "click" || body.type === "like") s.history.add(body.item_id);
      if (body.type === "unlike") s.history.delete(body.item_id);
      if (body.type === "hide" || body.type === "dislike") s.hidden.add(body.item_id);
      return send(200, { ok: true, history_len: s.history.size, hidden: s.hidden.size });
    }
    if (route === "POST /preferences/parse")
      return send(200, { status: "disabled", spec: null, detail: "mock API: no parser", cached: false, latency_ms: 0 });
    return error(404, "not_found", `no route ${route}`);
  });
  return new Promise((resolve) => server.listen(port, () => resolve(server)));
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.MOCK_PORT ?? 8000);
  start({ port }).then(() => console.log(`mock OnlyFinds API on http://localhost:${port}/api/v1 (fixtures, no engine)`));
}
