import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { articles, getArticle } from "@/lib/kb";
import { Icon } from "../../ui";
import { MermaidBlocks, OnThisPage } from "../docs-ui";

export function generateStaticParams() {
  return articles.map((a) => ({ slug: a.slug }));
}

export async function generateMetadata({ params }: PageProps<"/docs/[slug]">): Promise<Metadata> {
  const { slug } = await params;
  const a = articles.find((x) => x.slug === slug);
  return a ? { title: a.title, description: a.summary } : {};
}

// params are read inside Suspense so navigation stays instant (Cache Components); listed slugs are prerendered
export default function ArticlePage({ params }: PageProps<"/docs/[slug]">) {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-2xl bg-tile" />}>
      <Article params={params} />
    </Suspense>
  );
}

async function Article({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const art = getArticle(slug);
  if (!art) notFound();
  const i = articles.findIndex((a) => a.slug === slug);
  const [prev, next] = [articles[i - 1], articles[i + 1]];
  return (
    <div className="grid grid-cols-1 gap-12 xl:grid-cols-[minmax(0,1fr)_200px]">
      <article className="min-w-0 max-w-3xl">
        <header className="mb-10 space-y-4 border-b border-line pb-8">
          <p className="text-xs font-medium uppercase tracking-[0.14em] text-muted">
            <Link href="/docs" className="hover:text-ink">Docs</Link> / {art.group}
          </p>
          <h1 className="font-serif text-5xl leading-[1.05] tracking-tight">{art.title}</h1>
          <p className="text-lg leading-relaxed text-muted">{art.summary}</p>
        </header>
        {/* build-time HTML from the repo's own markdown; raw HTML in the source is escaped (lib/kb.ts) */}
        <div className="prose-doc" dangerouslySetInnerHTML={{ __html: art.html }} />
        <MermaidBlocks />
        {art.related.length > 0 && (
          <section className="mt-16 space-y-4 border-t border-line pt-8">
            <h2 className="text-xs font-medium uppercase tracking-[0.14em] text-faint">Related</h2>
            <ul className="grid gap-3 sm:grid-cols-3">
              {art.related.map((s) => articles.find((a) => a.slug === s)).filter((a) => !!a).map((a) => (
                <li key={a.slug}>
                  <Link href={`/docs/${a.slug}`} className="block h-full rounded-xl border border-line bg-surface p-4 text-sm transition hover:border-ink/30">
                    <span className="font-medium">{a.title}</span>
                    <span className="mt-1 block text-xs text-muted">{a.summary}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}
        <nav aria-label="Previous and next article" className="mt-10 flex justify-between gap-4 text-sm">
          {prev ? <Link href={`/docs/${prev.slug}`} className="text-muted hover:text-ink">← {prev.title}</Link> : <span />}
          {next && <Link href={`/docs/${next.slug}`} className="inline-flex items-center gap-1 text-muted hover:text-ink">{next.title} <Icon name="arrowRight" className="size-3.5" /></Link>}
        </nav>
      </article>
      <aside className="hidden xl:block">
        <div className="sticky top-24">
          <OnThisPage toc={art.toc} />
        </div>
      </aside>
    </div>
  );
}
