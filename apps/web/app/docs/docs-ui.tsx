"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import type { ArticleMeta, SearchEntry, Toc } from "@/lib/kb";
import { useTheme } from "../providers";
import { Icon } from "../ui";

export function DocsNav({ articles, groups }: { articles: ArticleMeta[]; groups: string[] }) {
  const path = usePathname();
  const home = path === "/docs";
  return (
    <nav aria-label="Knowledge base" className="space-y-7">
      <Link href="/docs" aria-current={home ? "page" : undefined}
        className={`flex items-center gap-2.5 rounded-lg px-3 py-1.5 text-sm transition ${home ? "bg-accent-soft font-medium text-accent" : "text-muted hover:bg-tile hover:text-ink"}`}>
        Start here
      </Link>
      {groups.map((g) => (
        <div key={g} className="space-y-2">
          <p className="px-3 text-xs font-medium uppercase tracking-[0.14em] text-muted">{g}</p>
          <ul className="space-y-0.5">
            {articles.filter((a) => a.group === g).map((a) => {
              const on = path === `/docs/${a.slug}`;
              return (
                <li key={a.slug}>
                  <Link href={`/docs/${a.slug}`} aria-current={on ? "page" : undefined}
                    className={`flex items-baseline gap-2.5 rounded-lg px-3 py-1.5 text-sm transition ${on ? "bg-accent-soft font-medium text-accent" : "text-muted hover:bg-tile hover:text-ink"}`}>
                    {a.letter && <span className="w-3 shrink-0 text-[11px] text-faint">{a.letter}</span>}
                    {a.title}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function snippet(text: string, q: string) {
  const i = text.toLowerCase().indexOf(q.toLowerCase());
  if (i < 0) return null;
  const start = Math.max(0, i - 50);
  return { before: (start ? "…" : "") + text.slice(start, i), hit: text.slice(i, i + q.length), after: text.slice(i + q.length, i + q.length + 90) + "…" };
}

export function DocsSearch({ index, large = false }: { index: SearchEntry[]; large?: boolean }) {
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const router = useRouter();
  const results = useMemo(() => {
    const t = q.trim().toLowerCase();
    if (t.length < 2) return [];
    return index
      .map((e) => ({ e, score: (e.title.toLowerCase().includes(t) ? 3 : 0) + (e.summary.toLowerCase().includes(t) ? 2 : 0) + (e.text.toLowerCase().includes(t) ? 1 : 0) }))
      .filter((r) => r.score > 0)
      .sort((a, b) => b.score - a.score)
      .slice(0, 8);
  }, [q, index]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
      if ((e.key === "k" && (e.metaKey || e.ctrlKey)) || (e.key === "/" && !typing)) {
        e.preventDefault();
        input.current?.focus();
      }
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, []);

  const go = (slug: string) => {
    setQ("");
    router.push(`/docs/${slug}`);
  };

  return (
    <div className="relative">
      <label className={`flex items-center gap-2.5 rounded-full border border-field bg-surface px-4 focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent ${large ? "h-14" : "h-10"}`}>
        <Icon name="search" className="size-4 text-muted" />
        <span className="sr-only">Search the knowledge base</span>
        <input ref={input} type="search" value={q} placeholder="Search docs" autoComplete="off"
          role="combobox" aria-expanded={results.length > 0} aria-controls="kb-results"
          aria-activedescendant={results.length ? `kb-r-${sel}` : undefined}
          onChange={(e) => (setQ(e.target.value), setSel(0))}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              setSel((s) => (e.key === "ArrowDown" ? Math.min(s + 1, results.length - 1) : Math.max(s - 1, 0)));
            }
            if (e.key === "Enter" && results[sel]) go(results[sel].e.slug);
            if (e.key === "Escape") setQ("");
          }}
          className={`min-w-0 flex-1 bg-transparent outline-none placeholder:text-faint ${large ? "text-base" : "text-sm"}`} />
      </label>
      {q.trim().length >= 2 && (
        <ul id="kb-results" role="listbox" className="absolute inset-x-0 top-full z-30 mt-2 max-h-[60vh] overflow-y-auto rounded-2xl border border-line bg-surface p-2 shadow-xl">
          {results.length === 0 && <li className="px-4 py-6 text-center text-sm text-muted">No article mentions “{q.trim()}”.</li>}
          {results.map(({ e }, i) => {
            const s = snippet(e.text, q.trim());
            return (
              <li key={e.slug} id={`kb-r-${i}`} role="option" aria-selected={i === sel}>
                <button type="button" onMouseEnter={() => setSel(i)} onClick={() => go(e.slug)}
                  className={`block w-full rounded-xl px-4 py-3 text-left ${i === sel ? "bg-tile" : ""}`}>
                  <span className="block text-sm font-medium">{e.title} <span className="font-normal text-faint">· {e.group}</span></span>
                  <span className="mt-1 block text-xs leading-relaxed text-muted">
                    {s ? <>{s.before}<mark className="rounded bg-accent-soft px-0.5 text-accent">{s.hit}</mark>{s.after}</> : e.summary}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

export function OnThisPage({ toc }: { toc: Toc }) {
  const [active, setActive] = useState(toc[0]?.id);
  useEffect(() => {
    const els = toc.map((t) => document.getElementById(t.id)).filter((e): e is HTMLElement => !!e);
    const io = new IntersectionObserver((entries) => {
      const top = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
      if (top) setActive(top.target.id);
    }, { rootMargin: "-80px 0px -70% 0px" });
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, [toc]);
  if (!toc.length) return null;
  return (
    <nav aria-label="On this page" className="space-y-3">
      <p className="text-xs font-medium uppercase tracking-[0.14em] text-muted">On this page</p>
      <ul className="space-y-1 border-l border-line">
        {toc.map((t) => (
          <li key={t.id}>
            <a href={`#${t.id}`} className={`-ml-px block border-l py-1 text-[13px] leading-snug transition ${t.depth === 3 ? "pl-6" : "pl-4"} ${active === t.id ? "border-accent text-ink" : "border-transparent text-muted hover:text-ink"}`}>
              {t.text}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

// Renders ```mermaid blocks (emitted as <pre class="mermaid" data-src>) once the article mounts; re-renders on theme change.
export function MermaidBlocks() {
  const theme = useTheme();
  useEffect(() => {
    const blocks = [...document.querySelectorAll<HTMLElement>("pre.mermaid[data-src]")];
    if (!blocks.length) return;
    let cancelled = false;
    import("mermaid").then(async ({ default: mermaid }) => {
      mermaid.initialize({
        startOnLoad: false, theme: theme === "dark" ? "dark" : "neutral", securityLevel: "strict", fontFamily: getComputedStyle(document.body).fontFamily,
        flowchart: { useMaxWidth: false }, sequence: { useMaxWidth: false }, // natural size; wide diagrams scroll
      });
      for (const [i, el] of blocks.entries()) {
        try {
          const { svg } = await mermaid.render(`mmd-${i}-${theme}`, el.dataset.src!);
          if (!cancelled) {
            el.innerHTML = svg; // mermaid output for repo-authored diagram source, sanitized under securityLevel "strict"
            el.setAttribute("role", "img");
          }
        } catch {
          if (!cancelled) el.textContent = el.dataset.src!; // show the source if a diagram fails to parse
        }
      }
    });
    return () => {
      cancelled = true;
    };
  }, [theme]);
  return null;
}
