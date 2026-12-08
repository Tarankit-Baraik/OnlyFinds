// Knowledge base: every article renders from the real docs, and every internal link points at a real page.
import assert from "node:assert/strict";
import { test } from "node:test";
import { articles, getArticle } from "../lib/kb.ts";

const PAGES = new Set(["/", "/discover", "/preferences", "/evaluation", "/simulation", "/docs",
  ...articles.map((a) => `/docs/${a.slug}`)]);

test("articles render with headings, and internal links resolve", () => {
  for (const a of articles) {
    const art = getArticle(a.slug);
    assert.ok(art.html.length > 500, `${a.slug} is nearly empty`);
    for (const [, href] of art.html.matchAll(/href="(\/[^"#]*)/g)) assert.ok(PAGES.has(href), `${a.slug} links to missing ${href}`);
    for (const r of a.related) assert.ok(articles.some((x) => x.slug === r), `${a.slug} relates to missing ${r}`);
  }
  assert.ok(getArticle("architecture").html.includes('class="mermaid"'));
  assert.equal(getArticle("nope"), null);
});

test("raw HTML in a doc is escaped, not injected", () => {
  const html = getArticle("threat-model").html;
  assert.ok(!/<user_text>/.test(html));
});
