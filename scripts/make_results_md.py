"""Generate RESULTS.md from reports/{category}/*.json only. No number in RESULTS.md is typed by hand.

Usage: python scripts/make_results_md.py
"""

import json
from pathlib import Path

REPORTS = Path("reports")
LADDER = ["random", "pop", "pop_cat", "knn", "mf", "tt", "sem", "union", "ranker", "rerank"]
W2_NAMES = {"union": "union_order", "ranker": "ranker_lambdarank", "rerank": "rerank_policy"}
LIMITATIONS = """## Limitations

- Offline replay only: metrics credit items users historically interacted with; unexposed items that a user might
  have liked count as misses. No logging propensities, so no counterfactual correction.
- No online test: nothing here supports claims about conversion, revenue, retention or engagement uplift.
- Electronics uses the UCSD 5-core benchmark, whose >= 5-ratings filter was computed over the full timeline; the
  population selection therefore uses future activity. Video_Games uses the raw reviews (no such filter).
- Reviews are a proxy for purchases/interest; one interaction per (user, item) (earliest kept).
- Simulation results are labelled "simulated" and replay logged W3 interactions in order.
- Preference labels were drafted by the agent; each section states whether the user reviewed them. Live Gemini
  results are reported only if that run exists.
- Latency is measured in-process on the stated hardware (no network hop, no LLM call).
"""


def load(p: Path):
    return json.loads(p.read_text()) if p.exists() else None


def ci(m: dict) -> str:
    return f"{m['mean']:.4f} [{m['ci95'][0]:.4f}, {m['ci95'][1]:.4f}]"


def ladder(cat: Path) -> list[str]:
    window = "W3" if (cat / "rerank_W3.json").exists() else "W2"
    rows = [
        f"### Model ladder ({window}{', test window, evaluated once' if window == 'W3' else ', validation'})",
        "",
        "| model | users | Recall@20 | NDCG@20 | Coverage@20 | Novelty@20 | ILD@20 |",
        "|---|---|---|---|---|---|---|",
    ]
    for name in LADDER:
        r = load(cat / f"{name if window == 'W3' else W2_NAMES.get(name, name)}_{window}.json")
        if r is None:
            continue
        b = r["beyond_accuracy"]
        ild = f"{b['ild@20']:.3f}" if "ild@20" in b else "n/a"
        rows.append(
            f"| {name} | {r['n_users']} | {ci(r['metrics']['recall@20'])} | {ci(r['metrics']['ndcg@20'])} | "
            f"{b['coverage@20']:.4f} | {b['novelty@20']:.2f} | {ild} |"
        )
    return rows + [""]


def section(cat: Path) -> list[str]:
    out = [f"## {cat.name}", ""] + ladder(cat)
    if r := load(cat / "retrieval_W2.json"):
        out += ["### Retrieval (W2)", "", "| source | Recall@100 | Recall@300 | Recall@500 |", "|---|---|---|---|"]
        out += [
            f"| {s} | {m['recall@100']['mean']:.4f} | {m['recall@300']['mean']:.4f} | {m['recall@500']['mean']:.4f} |"
            for s, m in r["recall"].items()
        ]
        g = r["gate"]
        out += [
            "",
            f"Quotas {r['quotas']}. Union Recall@500 {g['union_recall@500']:.4f} vs best single "
            f"{g['best_single_recall@500']:.4f}. Beats pop@300: {g['beats_pop_recall@300']}.",
            "",
        ]
    if r := load(cat / "ranker_W2.json"):
        out += ["### Ranker (W2, NDCG@20)", ""] + [f"- {k}: {ci(v)}" for k, v in r["ndcg@20"].items()]
        out += [
            f"- train: {r['train']['queries']} W1 queries, {r['train']['rows']} rows; best: {r['best']}",
            "- ablations (validation queries): "
            + ", ".join(f"{k} {v['mean']:.4f}" for k, v in r["ablations_ndcg@20_val"].items()),
            "- top gain features: " + ", ".join(list(r["gain_importance"])[:5]),
            "",
        ]
    if r := load(cat / "rerank_W2.json"):
        c = r["chosen"]
        out += [
            "### Re-ranking (W2)",
            "",
            f"Rule: {r['rule']}. No re-rank NDCG@20 {r['no_rerank']['ndcg@20']:.4f}, "
            f"ILD@20 {r['no_rerank']['ild@20']:.3f}.",
        ]
        out += [
            f"Chosen lambda={c['lambda']}, cat_cap={c['cat_cap']}: NDCG@20 {c['ndcg@20']:.4f} "
            f"(loss {c['ndcg_loss']:.3f}), ILD@20 {c['ild@20']:.3f}, distinct categories@20 "
            f"{c['distinct_cats@20']:.2f}."
            if c
            else "No policy met the rule; re-ranking disabled.",
            "",
        ]
    if r := load(cat / "latency.json"):
        out += [
            "### Latency (feed, in-process)",
            "",
            "| concurrency | p50 ms | p95 ms | p99 ms | within budget |",
            "|---|---|---|---|---|",
        ]
        out += [
            f"| {c} | {v['total']['p50']} | {v['total']['p95']} | {v['total']['p99']} | {r['within_budget'][c]} |"
            for c, v in r["concurrency"].items()
        ]
        h = r["hardware"]
        out += [
            "",
            f"Budget p95 <= {r['budget_feed_p95_ms']} ms. Hardware: {h['cpu']}, {h['logical_cpus']} logical "
            f"CPUs, {h['ram_gb']} GB RAM, {h['os']}.",
            "",
        ]
    if r := load(cat / "prefs_eval.json"):
        b, cs = r["rule_baseline"], r["constraint_satisfaction"]
        out += [
            "### Preference parsing",
            "",
            f"Labels reviewed: {r['labels_reviewed']}.",
            f"- rule baseline: validity {b['validity_rate']:.2f}, fact F1 {b['facts_micro']['f1']:.3f}, "
            f"injection resisted {b['injection_resisted']}",
            f"- Gemini: {r['gemini'].get('status', 'run')}"
            + (
                f" (fact F1 {r['gemini']['facts_micro']['f1']:.3f}, validity {r['gemini']['validity_rate']:.2f})"
                if "facts_micro" in r["gemini"]
                else ""
            ),
            f"- hard-constraint satisfaction ({cs['parser']} specs, {cs['queries']} queries): "
            f"{cs['all_items_satisfy_rate']:.2f}; empty feeds {cs['empty_feeds']}",
            "",
        ]
    if r := load(cat / "pref_blend_W2.json"):
        n = r["no_preference"]
        out += [
            f"### Preference blend weight (W2, {r['queries']} queries, {r['parser']} specs, labels reviewed: "
            f"{r['labels_reviewed']})",
            "",
            f"Rule: {r['rule']}. No preference: intent-match@20 {n['intent_match@20']:.3f}, "
            f"NDCG@20 {n['ndcg@20']:.4f}.",
            "",
            "| pref_blend_w | intent-match@20 | NDCG@20 | NDCG loss |",
            "|---|---|---|---|",
        ]
        out += [
            f"| {m['pref_blend_w']} | {m['intent_match@20']:.3f} | {m['ndcg@20']:.4f} | {m['ndcg_loss']:.3f} |"
            for m in r["sweep"]
        ]
        out += ["", f"Chosen: pref_blend_w {r['chosen']['pref_blend_w']}.", ""]
    if r := load(cat / "simulation.json"):
        out += [
            "### Simulation (simulated replay)",
            "",
            f"{r['users']} users, K={r['K']}: hit rate per step "
            f"{[round(x, 4) for x in r['hit_rate_per_step'] if x is not None]}, "
            f"coverage {r['catalog_coverage']:.4f}, mean ILD {r['mean_ild']:.3f}, repetition between steps "
            f"{r['repetition_between_steps']:.3f}, tail share of hits {r['tail_share_of_hits']}.",
            "",
        ]
    return out


if __name__ == "__main__":
    cats = sorted(p for p in REPORTS.iterdir() if p.is_dir())
    body = [
        "# OnlyFinds results",
        "",
        "Generated by `scripts/make_results_md.py` from `reports/*/*.json`. "
        "Bootstrap 95% CIs over users. Temporal split W0 (train) | W1 (ranker labels) | W2 (validation) | "
        "W3 (test).",
        "",
    ]
    for cat in cats:
        body += section(cat)
    Path("RESULTS.md").write_text("\n".join(body + [LIMITATIONS]), encoding="utf-8")
    print("RESULTS.md written for", [c.name for c in cats])
