// Rebuilds the README's banner, chart, dividers and icons from the project's own data.
//   node docs/readme/build.mjs            everything (needs ffmpeg and Chrome; set CHROME if it isn't in the default folder)
//   node docs/readme/build.mjs results    one part only: banner | social | results | strips | icons
// The banner and strips read data.json (make it with data.py); the chart reads reports/*/*_W3.json.
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const OUT = fileURLToPath(new URL(".", import.meta.url)), ROOT = join(OUT, "../..");
const CHROME = process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe";
const ACCENT = "#6b7ae8"; // the app's indigo, mid-tone: 3.7:1 on white, 5.1:1 on GitHub dark
const json = (p) => JSON.parse(readFileSync(join(ROOT, p), "utf8"));

// ---------- HTML to WebP through headless Chrome ----------
const HEAD = `<!doctype html><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600&display=block" rel="stylesheet">
<style>* { box-sizing: border-box; margin: 0 } body { background: #0f0f11; color: #ededf0; overflow: hidden;
  font: 400 18px/1.45 Inter, sans-serif; -webkit-font-smoothing: antialiased }
  h1, h2 { font-family: "Instrument Serif", serif; font-weight: 400; letter-spacing: -.02em }</style>`;
function render(name, width, height, html, png = false) {
  const tmp = mkdtempSync(join(tmpdir(), "onlyfinds-readme-"));
  try {
    writeFileSync(join(tmp, "page.html"), HEAD + html);
    execFileSync(CHROME, ["--headless=new", "--hide-scrollbars", `--window-size=${width},${height}`, "--force-device-scale-factor=2",
      "--virtual-time-budget=8000", `--user-data-dir=${join(tmp, "profile")}`, `--screenshot=${join(tmp, "page.png")}`,
      pathToFileURL(join(tmp, "page.html")).href], { stdio: "ignore" });
    execFileSync("ffmpeg", ["-v", "error", "-y", "-i", join(tmp, "page.png"), ...(png ? ["-vf", `scale=${width}:-1:flags=lanczos`] : ["-c:v", "libwebp", "-quality", "90"]), join(OUT, `${name}.${png ? "png" : "webp"}`)]);
  } finally {
    rmSync(tmp, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  }
}
const MARK = `<svg width="38" height="38" viewBox="-9 32 560 560" fill="none" stroke="#ededf0" stroke-width="32" stroke-linecap="round" stroke-linejoin="round"><path d="M100 238 15 185l175-65 82 55 80-55 175 65-87 53M100 238l172-63 168 63-168 67ZM100 238l-85 57 175 60 82-50 80 50 175-60-87-57M100 325v110l172 70 168-70V325M272 305v200"/></svg>`;

// ---------- Banner: the two-tower model's map of the Video Games catalogue, with one shopper's feed on it ----------
function banner(name = "banner", height = 560, png = false) {
  const d = json("docs/readme/data.json");
  render(name, 1280, height, `<style>
    canvas { position: absolute; inset: 0; width: 1280px; height: ${height}px }
    .name { position: absolute; left: 54px; top: 44px; display: flex; gap: 12px; align-items: center; font: 400 34px "Instrument Serif"; letter-spacing: -.01em }
    h1 { position: absolute; left: 54px; top: 116px; font-size: 88px; line-height: .95 } em { color: #8592f0 }
    ul { position: absolute; left: 56px; bottom: 44px; padding: 0; list-style: none; color: #b4b4bb; font-size: 18px; line-height: 1.7 }
    li { display: flex; align-items: center; gap: 13px } li i { width: 16px; display: grid; place-items: center }
    i::before { content: ""; border-radius: 50% } .h::before { width: 11px; height: 11px; border: 2.5px solid #f2a541; box-sizing: content-box }
    .c::before { width: 7px; height: 7px; background: #8592f0 } .p::before { width: 13px; height: 13px; background: #fff; box-shadow: 0 0 12px 3px #8592f0 }
    .a::before { width: 4px; height: 4px; background: #85858f }</style>
    <canvas width="2560" height="${height * 2}"></canvas>
    <div class="name">${MARK}OnlyFinds</div><h1>Great finds,<br>and the <em>why</em><br>behind them.</h1>
    <ul><li><i class="a"></i>${d.items.toLocaleString("en")} products</li><li><i class="h"></i>${d.history.length} this shopper reviewed</li>
    <li><i class="c"></i>${d.candidates.length} candidates</li><li><i class="p"></i>${d.picks.length} picks</li></ul>
    <script>
    const d = ${JSON.stringify(d)}, g = document.querySelector("canvas").getContext("2d"); g.scale(2, 2);
    // t-SNE axes have no direction, so the map is mirrored to keep this shopper's corner clear of the headline
    const P = (i) => [492 + (1 - d.xy[i][0]) * 770, 14 + d.xy[i][1] * ${height - 28}];
    const dot = (i, r, fill) => { g.fillStyle = fill; g.beginPath(); g.arc(...P(i), r, 0, 7); g.fill(); };
    for (let i = 0; i < d.xy.length; i++) dot(i, .72, "rgba(150,152,170,.5)");
    for (const [a, b] of d.links) {
      const [x0, y0] = P(a), [x1, y1] = P(b), s = g.createLinearGradient(x0, y0, x1, y1);
      s.addColorStop(0, "rgba(242,165,65,.75)"); s.addColorStop(.35, "rgba(133,146,240,.55)"); s.addColorStop(1, "rgba(133,146,240,.75)");
      g.strokeStyle = s; g.lineWidth = 1.3; g.beginPath(); g.moveTo(x0, y0);
      g.quadraticCurveTo((x0 + x1) / 2 + (y1 - y0) * .16, (y0 + y1) / 2 - (x1 - x0) * .16, x1, y1); g.stroke();
    }
    for (const i of d.candidates) dot(i, 1.9, "#8592f0");
    for (const i of d.picks) { g.shadowColor = "#8592f0"; g.shadowBlur = 26; dot(i, 5.4, "#fff"); dot(i, 5.4, "#fff"); g.shadowBlur = 0; }
    for (const i of d.history) { g.strokeStyle = "#f2a541"; g.lineWidth = 2.4; g.beginPath(); g.arc(...P(i), 7, 0, 7); g.stroke(); }
    </script>`, png);
}

// GitHub's social preview wants 2:1 and a PNG or JPG under 1 MB; upload it in the repository settings
const social = () => banner("social-preview", 640, true);

// ---------- Results: ranking quality on the test window, with 95% confidence ranges ----------
function results() {
  const ROWS = [["rerank", "OnlyFinds"], ["tt", "Two-tower model alone"], ["pop_cat", "Bestsellers by category"], ["pop", "Bestsellers overall"],
    ["knn", "Similar items (kNN)"], ["sem", "Text similarity"], ["mf", "Matrix factorization"]];
  const panel = (cat, title) => {
    const r = Object.fromEntries(ROWS.map(([k]) => [k, json(`reports/${cat}/${k}_W3.json`)]));
    const m = (k) => r[k].metrics["ndcg@20"], max = m("rerank").ci95[1] * 1.22, w = (v) => `${(v / max) * 100}%`;
    const gain = m("rerank").mean / m("pop_cat").mean;
    return `<section><h2>${title}</h2><p>${gain >= 2 ? `${gain.toFixed(1)} times the score` : `${Math.round((gain - 1) * 100)}% better than`} ${gain >= 2 ? "of " : ""}bestsellers by category, ${r.rerank.n_users.toLocaleString("en")} shoppers</p>
      ${ROWS.map(([k, name]) => `<div class="r${k === "rerank" ? " m" : ""}"><span>${name}</span><div><i style="width:${w(m(k).mean)}"></i>
        <u style="left:${w(m(k).ci95[0])};width:${w(m(k).ci95[1] - m(k).ci95[0])}"></u><b style="left:calc(${w(m(k).ci95[1])} + 9px)">${m(k).mean.toFixed(4)}</b></div></div>`).join("")}</section>`;
  };
  render("results", 1280, 446, `<style>
    body { display: grid; grid-template-columns: 1fr 1fr; gap: 58px; padding: 36px 48px 0 }
    h2 { font-size: 40px; line-height: 1.1 } h2 + p { color: #a3a3ab; margin: 4px 0 22px; font-size: 17px }
    .r { display: grid; grid-template-columns: 200px 1fr; gap: 14px; height: 35px; align-items: center; font-size: 17px; color: #b4b4bb }
    .r div { position: relative; height: 20px } .r i, .r u, .r b { position: absolute; top: 0; height: 20px; line-height: 20px }
    .r i { background: #5d5d68; border-radius: 0 4px 4px 0 } .r u { top: 9.25px; height: 1.5px; background: #cfcfd6; opacity: .75 }
    .r b { font-weight: 500; font-variant-numeric: tabular-nums } .m { color: #fff } .m span, .m b { font-weight: 600 } .m i { background: #8592f0 }
    .key { position: absolute; left: 48px; bottom: 26px; font-size: 16px; color: #a3a3ab } .key u { display: inline-block; width: 26px; height: 1.5px; background: #cfcfd6; vertical-align: 5px; margin: 0 8px 0 0 }</style>
    ${panel("Video_Games", "Video Games")}${panel("Electronics", "Electronics")}
    <div class="key">NDCG@20 on the test period, higher is better &nbsp;•&nbsp; <u></u>95% confidence range</div>`);
}

// ---------- Section strips: one shopper's candidates in retrieval order, tall ticks = the 20 that reached the feed ----------
function strips() {
  for (const [name, { candidates, picks }] of Object.entries(json("docs/readme/data.json").strips)) {
    const step = 1200 / candidates, x = (i) => ((i + 0.5) * step).toFixed(1);
    const rest = Array.from({ length: candidates }, (_, i) => i).filter((i) => !picks.includes(i)).map((i) => `M${x(i)} 7v6`).join("");
    writeFileSync(join(OUT, `strip-${name}.svg`), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 20" fill="none" stroke="${ACCENT}" stroke-linecap="round"><path d="${rest}" stroke-width="1.3" stroke-opacity=".4"/><path d="${picks.map((i) => `M${x(i)} 2v16`).join("")}" stroke-width="3"/></svg>\n`);
  }
}

// ---------- Icons: the web app's 24 px grid and 1.75 stroke ----------
function icons() {
  const set = {
    bestseller: `<path d="M8 4h8v6a4 4 0 0 1-8 0zM8 5.5H4.5c0 3 1.2 4.7 3.7 5M16 5.5h3.5c0 3-1.2 4.7-3.7 5M12 14v3.5M8.5 20h7"/>`,
    leak: `<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l-3 2M12 3.5v0"/>`,
    price: `<path d="M12 4v16M6 20h12M5 7.5 12 6l7-1.5M5 7.5 2.5 13a2.6 2.6 0 0 0 5 0zM19 4.5 16.5 10a2.6 2.6 0 0 0 5 0z"/>`,
    gather: `<path d="M4 5h16l-6.2 7.5V19l-3.6-2v-4.5z"/>`,
    rank: `<path d="M5 19v-5M10 19V9M15 19v-7M20 19V4"/>`,
    mix: `<path d="M4 7h3.5c4.5 0 5 10 9.5 10h3M4 17h3.5c1.7 0 2.8-1.4 3.7-3M13.2 9.8C14 8.3 15.2 7 17 7h3M17.5 4.5 20 7l-2.5 2.5M17.5 14.5 20 17l-2.5 2.5"/>`,
    why: `<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5M8.6 9.2a2 2 0 1 1 2.7 1.9c-.6.2-.8.6-.8 1.1M10.5 14v.01"/>`,
    words: `<path d="M4 5h16v11H9.5L5 20v-4H4z"/><path d="M8 9h8M8 12.5h5"/>`,
    learn: `<path d="M12 19.5C6 15.5 3.5 12.5 3.5 9a4.3 4.3 0 0 1 8.5-1.5A4.3 4.3 0 0 1 20.5 9c0 3.5-2.5 6.5-8.5 10.5z"/>`,
  };
  mkdirSync(join(OUT, "icons"), { recursive: true });
  for (const [name, body] of Object.entries(set)) writeFileSync(join(OUT, "icons", `${name}.svg`),
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="${ACCENT}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">${body}</svg>\n`);
}

const parts = { banner: () => banner(), social, results, strips, icons }, only = process.argv[2];
if (only && !parts[only]) throw new Error(`unknown part "${only}": use ${Object.keys(parts).join(" | ")}`);
for (const [name, run] of Object.entries(parts)) if (!only || only === name) { run(); console.log("built", name); }
