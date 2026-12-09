import { GROUPS, articles, searchIndex } from "@/lib/kb";
import { Container } from "../ui";
import { DocsNav, DocsSearch } from "./docs-ui";

export default function DocsLayout({ children }: LayoutProps<"/docs">) {
  return (
    <Container className="pt-10 pb-12">
      <div className="grid grid-cols-1 gap-12 lg:grid-cols-[240px_minmax(0,1fr)]">
        <aside className="space-y-8 lg:sticky lg:top-24 lg:max-h-[calc(100dvh-7rem)] lg:self-start lg:overflow-y-auto lg:pb-8">
          <DocsSearch index={searchIndex()} />
          <div className="hidden lg:block">
            <DocsNav articles={articles} groups={GROUPS} />
          </div>
          <details className="rounded-2xl border border-line bg-surface p-4 lg:hidden">
            <summary className="cursor-pointer text-sm font-medium">Browse articles</summary>
            <div className="mt-4">
              <DocsNav articles={articles} groups={GROUPS} />
            </div>
          </details>
        </aside>
        <div className="min-w-0">{children}</div>
      </div>
    </Container>
  );
}
