"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { BASE, CATEGORIES, DEMO, setCategory } from "@/lib/api";
import { Select } from "./components";
import { setTheme, type StatusState, useStatus, useTheme } from "./providers";
import { Dot, Icon, Logo } from "./ui";

export const NAV = [
  ["/discover", "Discover"],
  ["/preferences", "Preferences"],
  ["/evaluation", "Evaluation"],
  ["/simulation", "Simulation"],
  ["/docs", "Docs"],
] as const;

export const label = (c: string | null) => (c ? c.replace("_", " ") : "");

const STATUS: Record<StatusState, { tone: "ok" | "warn" | "bad" | "neutral"; text: string; help: string }> = {
  demo: { tone: "neutral", text: "Demo", help: "Saved results. Nothing is sent anywhere." },
  checking: { tone: "neutral", text: "Connecting", help: `Connecting to ${BASE}` },
  ready: { tone: "ok", text: "Live", help: "Connected to the live engine." },
  no_engine: { tone: "warn", text: "No model", help: "The API is up, but no model is loaded." },
  db_down: { tone: "bad", text: "DB down", help: "The API is up, but its database isn't." },
  offline: { tone: "bad", text: "Offline", help: `Can't reach the API at ${BASE}.` },
};

function CategorySelect({ value }: { value: string | null }) {
  if (CATEGORIES.length < 2) return null;
  return (
    <Select label="Category" value={value ?? CATEGORIES[0]} onChange={setCategory} align="right" className="h-8 text-xs"
      options={CATEGORIES.map((c) => ({ value: c, label: label(c) }))} />
  );
}

function StatusPill() {
  const s = useStatus();
  const st = STATUS[s.state];
  if (DEMO)
    return (
      <div className="flex items-center gap-2">
        <CategorySelect value={s.category} />
        <span title={st.help} className="inline-flex h-8 items-center gap-2 whitespace-nowrap rounded-full bg-accent-soft px-3 text-xs font-medium text-accent">
          Demo<span className="hidden sm:inline"> · saved results</span>
        </span>
      </div>
    );
  return (
    <div className="flex items-center gap-2">
      <CategorySelect value={s.category} />
      <button type="button" onClick={s.retry} title={`${st.help} Click to re-check.`}
        aria-label={`API status: ${st.text}${s.category ? `, category ${label(s.category)}` : ""}. Re-check`}
        className="inline-flex h-8 items-center gap-2 whitespace-nowrap rounded-full border border-line bg-surface px-3 text-xs font-medium hover:border-ink/40">
        <Dot tone={st.tone} />
        {st.text}
        {s.category && CATEGORIES.length < 2 && <span className="hidden text-muted sm:inline">· {label(s.category)}</span>}
      </button>
    </div>
  );
}

export function SiteHeader() {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const active = (href: string) => path === href || path.startsWith(`${href}/`);
  return (
    <header className="sticky top-0 z-40 border-b border-line/70 bg-bg/85 backdrop-blur">
      <div className="wrap flex h-16 items-center gap-3 md:gap-6">
        <Link href="/" className="flex shrink-0 items-center gap-2.5 font-serif text-[1.85rem] leading-none tracking-tight" onClick={() => setOpen(false)}>
          <Logo className="size-9" />
          OnlyFinds
        </Link>
        <nav aria-label="Main" className="ml-4 hidden items-center gap-1 lg:flex">
          {NAV.map(([href, text]) => (
            <Link key={href} href={href} aria-current={active(href) ? "page" : undefined}
              className={`rounded-full px-3.5 py-1.5 text-sm transition ${active(href) ? "bg-tile text-ink" : "text-muted hover:text-ink"}`}>
              {text}
            </Link>
          ))}
        </nav>
        <div className="ml-auto flex min-w-0 items-center gap-2">
          <StatusPill />
          <button type="button" className="inline-flex size-9 items-center justify-center rounded-full border border-line lg:hidden"
            aria-expanded={open} aria-controls="mobile-nav" aria-label="Menu" onClick={() => setOpen((o) => !o)}>
            <Icon name={open ? "x" : "menu"} />
          </button>
        </div>
      </div>
      {open && (
        <nav id="mobile-nav" aria-label="Main" className="border-t border-line bg-bg px-5 py-3 lg:hidden">
          {NAV.map(([href, text]) => (
            <Link key={href} href={href} onClick={() => setOpen(false)} aria-current={active(href) ? "page" : undefined}
              className={`block rounded-xl px-3 py-3 text-base ${active(href) ? "bg-tile" : "text-muted"}`}>
              {text}
            </Link>
          ))}
        </nav>
      )}
    </header>
  );
}

export function ThemeToggle() {
  const theme = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <button type="button" onClick={() => setTheme(next)} aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`}
      className="fixed right-5 bottom-5 z-50 inline-flex size-10 items-center justify-center rounded-full border border-line bg-surface text-ink shadow-md transition hover:scale-105">
      <Icon name={theme === "dark" ? "sun" : "moon"} />
    </button>
  );
}

export function SiteFooter() {
  return (
    <footer className="border-t border-line">
      <div className="wrap grid gap-10 py-10 md:grid-cols-4">
        <div className="space-y-3 md:col-span-2">
          <p className="font-serif text-2xl">OnlyFinds</p>
          <p className="max-w-sm text-sm leading-relaxed text-muted">
            Multi-stage product recommender on Amazon Reviews 2023 (McAuley Lab, UCSD). All metrics are offline;
            no claims of business impact.
          </p>
        </div>
        <FooterCol title="Product" links={NAV.slice(0, 2)} />
        <FooterCol title="Evidence" links={NAV.slice(2)} />
      </div>
    </footer>
  );
}

function FooterCol({ title, links }: { title: string; links: readonly (readonly [string, string])[] }) {
  return (
    <div className="space-y-3">
      <p className="text-xs font-medium uppercase tracking-[0.14em] text-muted">{title}</p>
      <ul className="space-y-2 text-sm">
        {links.map(([href, text]) => (
          <li key={href}>
            <Link href={href} className="inline-block py-1 text-muted hover:text-ink">{text}</Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
