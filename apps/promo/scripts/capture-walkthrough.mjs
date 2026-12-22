// Captures the app screens for the walkthrough film and the README (1600x900 at 2.4x = 4K), plus element boxes.
//   node scripts/capture-walkthrough.mjs demo   web app on :3000 with NEXT_PUBLIC_DEMO=1 (launch config "web-demo-dev")
//   node scripts/capture-walkthrough.mjs readme same app: the four README screenshots
//   node scripts/capture-walkthrough.mjs live   web app on :3001 and the API on :8000 ("web-live-dev", "api"): You mode
import { chromium } from "playwright-core";
import { fileURLToPath } from "node:url";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

const mode = process.argv[2] ?? "demo";
const BASE = process.env.APP_URL ?? (mode === "live" ? "http://localhost:3001" : "http://localhost:3000");
const DIR = new URL("../public/walk/", import.meta.url), BOXES = new URL("../src/walk-boxes.json", import.meta.url);
mkdirSync(DIR, { recursive: true });
const boxes = existsSync(BOXES) ? JSON.parse(readFileSync(BOXES, "utf8")) : {};
const browser = await chromium.launch({ channel: "chrome" });

async function open(theme) {
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2.4, reducedMotion: "reduce" });
  page.setDefaultTimeout(12000);
  await page.addInitScript((t) => localStorage.setItem("onlyfinds.theme", t), theme);
  return page;
}
const go = async (page, path) => {
  await page.goto(BASE + path, { waitUntil: "networkidle" });
  await page.addStyleTag({ content: "nextjs-portal{display:none!important} *{caret-color:transparent!important}" });
};
async function shot(page, name, targets = {}, fullPage = false) {
  // lazy product photos: wait until every image in view has loaded
  await page.waitForFunction(() => [...document.images].filter((i) => i.getBoundingClientRect().top < innerHeight).every((i) => i.complete), null, { timeout: 20000 }).catch(() => console.log("images still loading:", name));
  await page.mouse.move(2, 2);
  await page.waitForTimeout(900);
  await page.screenshot({ path: fileURLToPath(new URL(`${name}.png`, DIR)), fullPage });
  boxes[name] = { h: fullPage ? await page.evaluate(() => document.documentElement.scrollHeight) : 900 };
  for (const [k, loc] of Object.entries(targets)) {
    const b = await loc.first().boundingBox();
    boxes[name][k] = { x: Math.round(b.x), y: Math.round(b.y + (fullPage ? await page.evaluate(() => scrollY) : 0)), w: Math.round(b.width), h: Math.round(b.height) };
  }
  console.log("saved", name, JSON.stringify(boxes[name]));
}
// smaller window, so the text stays readable at README size
async function readme() {
  mkdirSync(new URL("../public/readme/", import.meta.url), { recursive: true });
  const page = await browser.newPage({ viewport: { width: 1120, height: 900 }, deviceScaleFactor: 2.5, reducedMotion: "reduce" });
  await page.addInitScript(() => localStorage.setItem("onlyfinds.theme", "dark"));
  const crop = async (name, x, y, w) => {
    await page.waitForFunction(() => [...document.images].filter((i) => i.getBoundingClientRect().top < innerHeight).every((i) => i.complete), null, { timeout: 20000 });
    await page.mouse.move(2, 2);
    await page.waitForTimeout(900);
    await page.screenshot({ path: fileURLToPath(new URL(`../public/readme/${name}.png`, import.meta.url)), clip: { x, y, width: w, height: w / 1.6 } });
  };
  await go(page, "/discover");
  await page.locator('button[role="combobox"][aria-label^="Shopper"]').click();
  await page.getByRole("option", { name: /Person 2/ }).click();
  await page.getByRole("heading", { name: /For Person 2/ }).waitFor();
  await page.getByText("candidates found").waitFor();
  await page.setViewportSize({ width: 1280, height: 900 }); // four products a row
  const feed = await page.locator("#feed-title").boundingBox();
  await crop("feed", feed.x - 20, feed.y - 8, 1280 - feed.x + 20);
  await page.setViewportSize({ width: 1120, height: 900 });
  await page.getByRole("button", { name: /^Why was/ }).first().click();
  await page.getByRole("dialog").waitFor();
  await crop("why", 430, 0, 690);
  await go(page, "/preferences");
  await page.getByRole("button", { name: /gaming headset with a good microphone/i }).click();
  const ok = page.getByText("Understood and checked");
  await ok.waitFor();
  await page.evaluate((y) => scrollTo(0, y), (await ok.boundingBox()).y - 110);
  await crop("words", 0, 66, 1120);
  await go(page, "/simulation");
  await page.evaluate((y) => scrollTo(0, y), (await page.getByRole("heading", { name: "Hit rate per step" }).boundingBox()).y - 100);
  await crop("replay", 0, 66, 1120);
}
const h2 = (page, text) => page.getByRole("heading", { name: text });

if (mode === "readme") await readme();
else if (mode === "demo") {
  // four independent page groups, captured side by side
  const discover = async () => {
  const p = await open("dark");
  await go(p, "/");
  await shot(p, "home", { title: p.locator("h1"), cta: p.getByRole("link", { name: "Try it" }), steps: h2(p, "Five steps"), result: h2(p, "What it achieved") }, true);

  await go(p, "/discover");
  await p.getByText("candidates found").waitFor();
  const shopper = p.locator('button[role="combobox"][aria-label^="Shopper"]');
  await shot(p, "p1", { shopper });
  await shopper.click();
  const second = p.getByRole("option", { name: /Person 2/ });
  await shot(p, "menu", { shopper, second });
  await second.click();
  await p.getByRole("heading", { name: /For Person 2/ }).waitFor();
  await p.getByText("candidates found").waitFor();
  const card = p.locator("#feed-list > li"), whyBtn = p.getByRole("button", { name: /^Why was/ });
  await shot(p, "p2", { card, why: whyBtn, stats: p.getByText("candidates found"), like: p.getByRole("button", { name: /^like: /i }) });
  await whyBtn.first().click();
  const drawer = p.getByRole("dialog");
  await drawer.waitFor();
  await shot(p, "why", { drawer });
  await drawer.evaluate((d) => { const s = [d, ...d.querySelectorAll("*")].find((e) => e.scrollHeight > e.clientHeight + 20 && /auto|scroll/.test(getComputedStyle(e).overflowY)); if (s) s.scrollTop = s.scrollHeight; });
  await shot(p, "why2", { drawer });

  };
  const prefs = async () => {
  const p = await open("dark");
  await go(p, "/preferences");
  await p.evaluate(() => scrollTo(0, 150)); // keeps the Apply button in view
  await shot(p, "prefs0", { box: p.locator("#pref-text") });
  await p.getByRole("button", { name: /gaming headset with a good microphone/i }).click();
  const parse = p.getByRole("button", { name: "Parse preferences" });
  await shot(p, "prefs1", { box: p.locator("#pref-text"), parse });
  await parse.click();
  const apply = p.getByRole("button", { name: /Apply to Discover/i });
  await apply.waitFor();
  await shot(p, "prefs2", { box: p.locator("#pref-text"), apply, panel: p.getByText("Understood and checked") });
  await apply.click();
  await p.waitForURL("**/discover**");
  await p.getByText("your preferences are on").waitFor();
  await p.addStyleTag({ content: "nextjs-portal{display:none!important}" });
  await shot(p, "adapted", { card: p.locator("#feed-list > li") });

  };
  const reports = async () => {
  const p = await open("dark");
  await go(p, "/evaluation");
  await shot(p, "evaluation", { system: h2(p, "The final system"), models: h2(p, "Model comparison"), retrieval: h2(p, "Retrieval recall"), latency: h2(p, "Serving latency"), protocol: h2(p, "Protocol") }, true);
  await go(p, "/simulation");
  await shot(p, "simulation", { how: h2(p, "How the replay works"), hits: h2(p, "Hit rate per step"), session: h2(p, "Session-level results") }, true);
  await go(p, "/docs");
  await shot(p, "docs");
  await go(p, "/docs/architecture");
  await shot(p, "article", { diagram: p.locator("article svg, main svg").first() });
  };
  const light = async () => {
  const l = await open("light");
  await go(l, "/discover");
  await l.getByText("candidates found").waitFor();
  await shot(l, "p1-light");
  };
  await Promise.all([discover(), prefs(), reports(), light()]);
} else {
  const p = await open("dark");
  await go(p, "/discover");
  await p.locator('button[role="combobox"][aria-label^="Shopper"]').click();
  await p.getByRole("option", { name: /^You/ }).click();
  await p.getByPlaceholder("e.g. alex-games").fill("zelda-fan");
  const start = p.getByRole("button", { name: /Start browsing/ });
  await shot(p, "you0", { start });
  await start.click();
  const search = p.getByPlaceholder(/Search products/);
  await search.fill("zelda");
  await p.waitForTimeout(1500);
  await search.press("Enter");
  const likes = p.getByRole("button", { name: /^like: /i });
  await likes.first().waitFor();
  await shot(p, "you1", { search, like1: likes.nth(0), like2: likes.nth(1), like3: likes.nth(2) });
  for (let i = 0; i < 3; i++) { await likes.nth(i).click(); await p.waitForTimeout(1500); }
  await p.waitForTimeout(4500); // toasts leave
  await shot(p, "you2", { picks: p.getByText("Your picks", { exact: true }) });
  await p.getByText("Your picks", { exact: true }).click();
  await p.getByText("candidates found").waitFor();
  await shot(p, "you3", { card: p.locator("#feed-list > li") });
}
writeFileSync(BOXES, JSON.stringify(boxes, null, 1) + "\n");
await browser.close();
