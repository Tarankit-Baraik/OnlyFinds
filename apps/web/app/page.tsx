import Link from "next/link";

export default function Home() {
  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-bold">OnlyFinds</h1>
      <p>
        A multi-stage recommender: retrieve, filter, rank, re-rank, feed and feedback, with optional natural-language
        preferences parsed by Gemini into a validated spec. Every number on these pages comes from offline evaluation
        on a chronological split of Amazon Reviews 2023.
      </p>
      <ul className="list-disc pl-6">
        <li>
          <Link className="underline" href="/feed">
            Feed
          </Link>{" "}
          for a persona, with click/hide and a per-item trace.
        </li>
        <li>
          <Link className="underline" href="/preferences">
            Preferences
          </Link>{" "}
          in plain words, applied as filters and boosts.
        </li>
        <li>
          <Link className="underline" href="/evaluation">
            Evaluation
          </Link>{" "}
          and{" "}
          <Link className="underline" href="/simulation">
            simulation
          </Link>{" "}
          results.
        </li>
      </ul>
    </section>
  );
}
