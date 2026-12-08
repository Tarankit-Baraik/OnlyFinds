import type { Metadata } from "next";
import Link from "next/link";
import { GROUPS, articles } from "@/lib/kb";
import { Icon, PageHeader } from "../ui";

export const metadata: Metadata = { title: "Knowledge base" };

export default function DocsIndex() {
  return (
    <div>
      <PageHeader eyebrow="Knowledge base" title="How OnlyFinds works" />
      <div className="space-y-14">
        {GROUPS.map((g) => (
          <section key={g} aria-labelledby={`g-${g}`} className="space-y-5">
            <h2 id={`g-${g}`} className="text-xs font-medium uppercase tracking-[0.14em] text-faint">{g}</h2>
            <ul className="grid gap-4 sm:grid-cols-2">
              {articles.filter((a) => a.group === g).map((a) => (
                <li key={a.slug}>
                  <Link href={`/docs/${a.slug}`} className="group flex h-full flex-col gap-3 rounded-2xl border border-line bg-surface p-6 transition hover:border-ink/30 hover:shadow-sm">
                    <span className="flex items-center justify-between">
                      <span className="font-serif text-2xl leading-tight">{a.title}</span>
                      {a.letter && <span className="text-xs text-faint">{a.letter}</span>}
                    </span>
                    <span className="text-sm leading-relaxed text-muted">{a.summary}</span>
                    <span className="mt-auto inline-flex items-center gap-1 pt-2 text-xs font-medium text-accent">
                      Read <Icon name="arrowRight" className="size-3 transition group-hover:translate-x-0.5" />
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
