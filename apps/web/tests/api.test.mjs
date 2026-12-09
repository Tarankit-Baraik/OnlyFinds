// Data-layer tests: lib/api.ts against the mock API (live mode) and against static files (demo mode).
// Run: npm test  (node --test; Node 24 strips the TypeScript types of lib/api.ts on import)
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, describe, test } from "node:test";
import { start } from "./mock-api.mjs";

const PORT = 18_765;
const load = async (env, tag) => {
  Object.assign(process.env, env);
  return import(`../lib/api.ts?${tag}`); // a fresh module instance per mode (DEMO and BASE are read at import)
};

describe("live mode", () => {
  let server, api;
  before(async () => {
    server = await start({ port: PORT });
    api = await load({ NEXT_PUBLIC_DEMO: "0", NEXT_PUBLIC_API_BASE_URL: `http://localhost:${PORT}` }, "live");
  });
  after(() => server.close());

  test("health, personas, feed, trace and item details", async () => {
    assert.equal(api.DEMO, false);
    assert.deepEqual(await api.getHealth(), { status: "ok", category: "Video_Games", engine: "ready" });
    const personas = await api.getPersonas();
    assert.ok(personas.length > 0 && personas[0].user_id);
    const sid = api.newSessionId();
    assert.match(sid, /^web-[A-Za-z0-9-]+$/);
    const feed = await api.getFeed(personas[0].user_id, sid);
    assert.equal(feed.items.length, 20);
    assert.equal(feed.trace, undefined);
    const trace = await api.getTrace(feed);
    assert.ok(trace.items.some((t) => t.item === feed.items[0].item_id));
    const item = await api.getItem(feed.items[0]);
    assert.deepEqual(Object.keys(item).sort(), ["category", "image", "item_id", "price", "store", "title"]);
    assert.match(item.image, /^https:\/\/m\.media-amazon\.com\//);
  });

  test("catalogue browse and a session of your own", async () => {
    const page = await api.browseCatalog("");
    assert.equal(page.items.length, 24);
    const word = page.items[0].title.split(" ")[0].toLowerCase();
    const hits = await api.browseCatalog(word);
    assert.ok(hits.total > 0 && hits.items.every((i) => i.title.toLowerCase().includes(word)));
    const sent = [];
    const real = globalThis.fetch;
    globalThis.fetch = (url, init) => (sent.push(JSON.parse(init.body)), real(url, init));
    try {
      await api.getFeed(api.YOU, "alex-games").catch(() => {}); // the mock has no anonymous feed; only the body matters
    } finally {
      globalThis.fetch = real;
    }
    assert.deepEqual(sent[0], { session_id: "alex-games", k: 20 }); // no user_id: the session's own history
  });

  test("events return session counts", async () => {
    const feed = await api.getFeed("p00", "s-test");
    const [a, b] = feed.items;
    assert.deepEqual(await api.sendEvent("s-test", "like", a.item_id), { ok: true, history_len: 1, hidden: 0 });
    assert.deepEqual(await api.sendEvent("s-test", "dislike", b.item_id), { ok: true, history_len: 1, hidden: 1 });
    assert.deepEqual(await api.sendEvent("s-test", "unlike", a.item_id), { ok: true, history_len: 0, hidden: 1 });
  });

  test("persona ids read as people", () => {
    assert.equal(api.personaName("p00"), "Person 1");
    assert.equal(api.personaName("p19"), "Person 20");
    assert.equal(api.personaName(api.YOU), "You");
  });

  test("your own ids: listed once, private to the tab, valid API session ids", async () => {
    const fresh = api.parseOwn(null);
    assert.deepEqual([fresh.ids, fresh.cur], [[], null]);
    assert.notEqual(api.newOwn().tab, fresh.tab); // another tab, another prefix
    assert.equal(api.parseOwn("alex-games").ids.length, 0); // the old single-id format starts fresh
    let o = api.pickOwn(fresh, "alex");
    o = api.pickOwn(api.pickOwn(o, "sam"), "alex");
    assert.deepEqual([o.ids, o.cur], [["alex", "sam"], "alex"]);
    assert.deepEqual(api.parseOwn(JSON.stringify(o)), o); // survives a reload
    const sid = api.ownSessionId(o, "x".repeat(40)); // the longest id the form accepts
    assert.match(sid, /^[A-Za-z0-9_-]{1,64}$/); // the API's SESSION_RE
    assert.ok(sid.startsWith(`${o.tab}-`));
    const r = await api.sendEvent(api.ownSessionId(o, "alex"), "like", (await api.browseCatalog("")).items[0].item_id);
    assert.equal(r.ok, true);
  });

  test("API errors become ApiError with status and code", async () => {
    await assert.rejects(api.getFeed("p99", "s1"), (e) => e instanceof api.ApiError && e.status === 404 && e.code === "not_found");
    await assert.rejects(api.sendEvent("bad id!", "like", "x"), (e) => e.status === 422 && e.code === "invalid_request");
    const parsed = await api.parsePrefs("cheap earbuds");
    assert.equal(parsed.status, "disabled");
    assert.equal(parsed.spec, null);
  });

  test("network failure and timeout are reported, not thrown raw", async () => {
    const down = await load({ NEXT_PUBLIC_API_BASE_URL: "http://localhost:9" }, "down");
    await assert.rejects(down.getPersonas(), (e) => e instanceof down.ApiError && e.status === 0 && e.code === "network");
    const slow = await start({ port: PORT + 1, delayMs: 6_000 });
    const lagging = await load({ NEXT_PUBLIC_API_BASE_URL: `http://localhost:${PORT + 1}` }, "slow");
    try {
      await assert.rejects(lagging.getHealth(), (e) => e.code === "timeout"); // health times out after 5 s
    } finally {
      slow.closeAllConnections();
      slow.close();
    }
  });
});

test("several live categories use /{category}/api/v1 for the chosen one", async () => {
  const urls = [];
  const real = globalThis.fetch;
  globalThis.fetch = async (url) => (urls.push(String(url)), new Response("[]", { status: 200 }));
  globalThis.localStorage = { getItem: () => "Electronics", setItem: () => {} };
  try {
    const multi = await load({ NEXT_PUBLIC_DEMO: "0", NEXT_PUBLIC_API_BASE_URL: "http://api", NEXT_PUBLIC_LIVE_CATEGORIES: "Video_Games, Electronics" }, "multi");
    assert.deepEqual(multi.CATEGORIES, ["Video_Games", "Electronics"]);
    await multi.getPersonas();
    assert.deepEqual(urls, ["http://api/Electronics/api/v1/personas"]);
  } finally {
    globalThis.fetch = real;
    delete globalThis.localStorage;
    delete process.env.NEXT_PUBLIC_LIVE_CATEGORIES;
  }
});

describe("demo mode", () => {
  let api;
  const requested = [];
  before(async () => {
    globalThis.fetch = async (url) => {
      requested.push(String(url));
      const file = new URL(`../public${url}`, import.meta.url);
      try {
        return new Response(readFileSync(file), { status: 200 });
      } catch {
        return new Response("", { status: 404 });
      }
    };
    api = await load({ NEXT_PUBLIC_DEMO: "1", NEXT_PUBLIC_API_BASE_URL: "http://localhost:8000" }, "demo");
  });

  for (const category of ["Video_Games", "Electronics"])
  test(`every call reads static demo files and never the API (${category})`, async () => {
    globalThis.localStorage = { getItem: () => category, setItem: () => {} };
    requested.length = 0;
    assert.equal(api.DEMO, true);
    assert.equal(await api.getHealth(), null);
    assert.equal(await api.getModels(), null);
    const personas = await api.getPersonas();
    const feed = await api.getFeed(personas[0].user_id, "s");
    assert.equal((await api.getTrace(feed)).items.length > 0, true);
    assert.deepEqual(await api.sendEvent("s", "like", feed.items[0].item_id), { ok: true });
    const [example] = await api.demoPrefs();
    const parsed = await api.parsePrefs(example.text);
    assert.equal(parsed.status, "ok");
    assert.equal((await api.getFeed("p00", "s", parsed.spec, example.text)).items.length, example.feed.items.length);
    assert.equal((await api.parsePrefs("not an example")).status, "demo_example_only");
    assert.ok((await api.getEvaluation()).reports.length > 0);
    assert.ok((await api.getSimulation()).users > 0);
    assert.ok(requested.length > 0 && requested.every((u) => u.startsWith(`/demo/${category}/`)), requested.join("\n"));
  });
});
