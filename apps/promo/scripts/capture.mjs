// Captures real OnlyFinds screens (demo mode) for the promo.
// Needs the web app running: `npm --prefix apps/web run dev` with NEXT_PUBLIC_DEMO=1 on :3000.
// Uses the installed Chrome, so no browser download.
import { chromium } from "playwright-core";
import { fileURLToPath } from "node:url";
import { writeFileSync } from "node:fs";

const BASE = process.env.APP_URL ?? "http://localhost:3000";
const OUT = new URL("../public/shots/", import.meta.url);

const browser = await chromium.launch({ channel: "chrome" });

// viewport shots at 2x for push-ins; full-page shots at 1.25x to keep the files sane
const newPage = async (theme, scale) => {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: scale });
  await page.addInitScript((t) => localStorage.setItem("onlyfinds.theme", t), theme);
  return page;
};

const shoot = (page) => ({
  open: (path) => page.goto(BASE + path, { waitUntil: "networkidle" }),
  shot: async (name, opts = {}) => {
    await page.waitForLoadState("networkidle");
    await page.addStyleTag({ content: "nextjs-portal{display:none!important}" }); // hide the Next dev badge
    await page.waitForTimeout(800); // let entry transitions, charts and images settle
    await page.screenshot({ path: fileURLToPath(new URL(`${name}.png`, OUT)), ...opts });
    console.log("saved", name);
  },
});

// element boxes (CSS px, document coords) so the film can lift real UI pieces out in 3D
const boxes = {};
const measure = (page, name, fn) => page.evaluate(fn).then((b) => { boxes[name] = b; });

const dark = await newPage("dark", 2);
const { open, shot } = shoot(dark);

await open("/");
await shot("home");
await measure(dark, "home", () => [...document.querySelectorAll("li")]
  .filter((li) => /The aim|The idea|The data/.test(li.textContent) && li.getBoundingClientRect().height < 200)
  .map((li) => { const b = li.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; }));

await open("/discover");
await dark.getByText("candidates found").waitFor();
await shot("discover");
await measure(dark, "discover", () => {
  const r = (el) => { const b = el.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; };
  return {
    cards: [...document.querySelectorAll("li")].filter((li) => li.querySelector('button[aria-label^="Open details"]') && li.getBoundingClientRect().top < 1080).map(r),
    shopper: r(document.querySelector('button[role="combobox"][aria-label^="Shopper"]')),
    toggle: r(document.querySelector('button[aria-label^="Switch to"]')),
  };
});
await dark.getByRole("button", { name: /^Why was/ }).first().click();
await dark.getByText("Why this pick?").waitFor();
await shot("trace");
await measure(dark, "trace", () => {
  let el = [...document.querySelectorAll("*")].find((e) => e.textContent === "Why this pick?");
  while (el && el.getBoundingClientRect().height < 1000) el = el.parentElement; // the full-height side panel
  const b = el.getBoundingClientRect();
  return { drawer: { x: b.x, y: b.y, w: b.width, h: b.height } };
});

await open("/evaluation");
await shot("evaluation");

await open("/simulation");
await shot("simulation");

await open("/docs");
await shot("docs");
await measure(dark, "docs", () => [...document.querySelectorAll("main a, a")]
  .filter((a) => a.getAttribute("href")?.startsWith("/docs/") && a.getBoundingClientRect().height > 60 && a.getBoundingClientRect().top < 1080)
  .map((a) => { const b = a.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; }));

await open("/preferences");
await dark.getByRole("button", { name: /gaming headset with a good microphone/i }).click();
await dark.getByRole("button", { name: "Parse preferences" }).click();
await dark.getByRole("button", { name: /Apply to Discover/i }).waitFor();
await shot("preferences");
await measure(dark, "preferences", () => {
  const r = (el) => { const b = el.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; };
  let panel = [...document.querySelectorAll("*")].find((e) => e.textContent === "Understood and checked");
  while (panel && panel.getBoundingClientRect().height < 300) panel = panel.parentElement;
  const apply = [...document.querySelectorAll("button")].find((b) => b.textContent.includes("Apply to Discover"));
  return { textarea: r(document.querySelector("#pref-text")), panel: r(panel), apply: r(apply) };
});

await dark.getByRole("button", { name: /Apply to Discover/i }).click();
await dark.waitForURL("**/discover**");
await dark.getByText("your preferences are on").waitFor();
await shot("discover-prefs");
await measure(dark, "discoverPrefs", () => [...document.querySelectorAll("li")]
  .filter((li) => li.querySelector('button[aria-label^="Open details"]') && li.getBoundingClientRect().top < 1080)
  .map((li) => { const b = li.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; }));

const light = await newPage("light", 2);
const L = shoot(light);
await L.open("/discover");
await light.getByText("candidates found").waitFor();
await L.shot("discover-light");
await measure(light, "discoverLight", () => [...document.querySelectorAll("li")]
  .filter((li) => li.querySelector('button[aria-label^="Open details"]') && li.getBoundingClientRect().top < 1080)
  .map((li) => { const b = li.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; }));

const tall = await newPage("dark", 1.25);
const T = shoot(tall);
for (const [path, name] of [["/", "home-full"], ["/evaluation", "evaluation-full"], ["/simulation", "simulation-full"], ["/docs/architecture", "docs-article-full"]]) {
  await T.open(path);
  await T.shot(name, { fullPage: true });
  // headings and charts in document coords, for scroll targets
  await measure(tall, name, () => ({
    height: document.documentElement.scrollHeight,
    headings: [...document.querySelectorAll("h1, h2")].map((h) => ({ text: h.textContent.trim(), y: h.getBoundingClientRect().y + scrollY })),
    charts: [...document.querySelectorAll("svg")].filter((v) => v.getBoundingClientRect().height > 150)
      .map((v) => { const b = v.getBoundingClientRect(); return { x: b.x, y: b.y + scrollY, w: b.width, h: b.height }; }),
  }));
}

writeFileSync(new URL("../src/boxes.json", import.meta.url), JSON.stringify(boxes, null, 1));
await browser.close();
