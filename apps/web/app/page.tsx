import { HomeMetrics } from "./home-metrics";
import { ButtonLink, Card, Container, Eyebrow, Icon } from "./ui";

const IDEAS = [
  ["The aim", "Build the whole recommender, not one model: from raw reviews to a feed you can click."],
  ["The idea", "Every pick comes with a reason, and every score is earned on data the model never saw."],
  ["The data", "Real, anonymous shoppers from Amazon Reviews 2023: Video Games and Electronics."],
];

const STEPS = [
  ["Gather", "retrieval", "Five models suggest up to 500 products each."],
  ["Clean up", "filtering", "Drop owned, hidden and broken items."],
  ["Score", "ranking", "A trained ranker scores each one."],
  ["Mix", "re-ranking", "Keep the 20 picks varied."],
  ["Explain", "trace", "Each pick shows why."],
];

export default function Home() {
  return (
    <>
      <Container className="grid grid-cols-1 items-center gap-12 py-14 lg:min-h-[calc(100svh-4rem)] lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] lg:py-10">
        <div className="space-y-7">
          <Eyebrow>A recommendation engine you can look inside</Eyebrow>
          <h1 className="font-serif text-6xl leading-[0.98] tracking-tight md:text-7xl">
            Great finds, and the <em className="text-accent">why</em> behind them.
          </h1>
          <p className="max-w-xl text-lg leading-relaxed text-muted">
            It has studied millions of real Amazon reviews. Pick a shopper, or be one, and it hands you 20 products
            they&apos;ll probably love, each with the reason it made the list.
          </p>
          <div className="flex flex-wrap gap-3">
            <ButtonLink href="/discover" variant="primary">Try it <Icon name="arrowRight" /></ButtonLink>
            <ButtonLink href="/docs/overview">How it works</ButtonLink>
          </div>
        </div>
        <ul className="space-y-4">
          {IDEAS.map(([t, d]) => (
            <li key={t}>
              <Card className="space-y-1.5 p-6">
                <p className="text-xs font-medium uppercase tracking-[0.14em] text-faint">{t}</p>
                <p className="leading-relaxed">{d}</p>
              </Card>
            </li>
          ))}
        </ul>
      </Container>

      <section className="border-t border-line bg-surface">
        <Container className="space-y-14 py-14">
          <div className="space-y-6">
            <h2 className="font-serif text-4xl tracking-tight">Five steps, every time someone asks</h2>
            <ol className="grid gap-8 sm:grid-cols-2 lg:grid-cols-5 lg:gap-0 lg:divide-x lg:divide-line">
              {STEPS.map(([t, term, d], i) => (
                <li key={t} className="space-y-2 lg:px-6 lg:first:pl-0 lg:last:pr-0">
                  <p className="text-xs tabular-nums text-faint">{String(i + 1).padStart(2, "0")} · {term}</p>
                  <p className="font-medium">{t}</p>
                  <p className="text-sm leading-relaxed text-muted">{d}</p>
                </li>
              ))}
            </ol>
          </div>

          <div className="space-y-6">
            <h2 className="font-serif text-4xl tracking-tight">What it achieved</h2>
            <HomeMetrics />
          </div>
        </Container>
      </section>
    </>
  );
}
