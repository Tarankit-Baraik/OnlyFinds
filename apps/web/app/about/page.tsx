export default function AboutPage() {
  return (
    <section className="space-y-3">
      <h1 className="text-xl font-bold">About</h1>
      <p>
        OnlyFinds retrieves candidates from item-kNN, matrix factorization, a two-tower model, popularity and text
        embeddings; filters seen, hidden and constraint-violating items; ranks with LightGBM lambdarank; and re-ranks
        with MMR under category and brand caps. Clicks and hides update the session immediately.
      </p>
      <p>
        Natural-language preferences go to Gemini, which only fills a strict JSON schema. The engine applies that spec
        as filters and score boosts; the LLM never retrieves or ranks items.
      </p>
      <p className="text-sm text-neutral-500">
        Data: Amazon Reviews 2023 (McAuley Lab, UCSD). Results are offline and simulated; they do not show business
        impact.
      </p>
    </section>
  );
}
