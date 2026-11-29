"""Preference parser evaluation -> reports/{category}/prefs_eval.json.

Rule baseline always; Gemini when GEMINI_API_KEY/GEMINI_MODEL are set (resumable: results checkpoint to
reports/{category}/prefs_checkpoint.jsonl, rate-limited by GEMINI_RPM, default 10/min). Also end-to-end hard
constraint satisfaction on up to 30 parsed queries through the serving engine.
Labels in tests/evaluation/pref_set.jsonl are drafts until every row has "reviewed": true.
Usage: python scripts/eval_prefs.py [--config configs/default.yaml]
"""

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
from sqlalchemy import create_engine

from onlyfinds.api.app import bundle_path
from onlyfinds.api.engine import Engine
from onlyfinds.config import Config, config_hash, load_config, load_env_file
from onlyfinds.data.provenance import git_commit
from onlyfinds.evaluation.protocol import reports_dir
from onlyfinds.preferences.apply import brand_hits
from onlyfinds.preferences.gemini_client import PROMPT_VERSION, GeminiParser
from onlyfinds.preferences.rules import parse as rule_parse
from onlyfinds.preferences.schema import PreferenceSpec

SET = Path("tests/evaluation/pref_set.jsonl")
E2E_QUERIES = 30


def facts(d: dict) -> set[tuple]:
    """Comparable facts from an expected-label dict or a spec dump."""
    hard = d.get("hard", d)
    out = set()
    if hard.get("max_price_usd") is not None:
        out.add(("max_price", round(float(hard["max_price_usd"]), 2)))
    if hard.get("min_avg_rating") is not None:
        out.add(("min_rating", round(float(hard["min_avg_rating"]), 1)))
    out |= {("brand_in", b.lower()) for b in hard.get("brands_include", [])}
    out |= {("brand_out", b.lower()) for b in hard.get("brands_exclude", [])}
    if d.get("price_preference", "unspecified") != "unspecified":
        out.add(("price_pref", d["price_preference"]))
    out |= {("aspect", a) for a in d.get("aspects", [])}
    out |= {("aspect", a["aspect"]) for a in d.get("desired_attributes", [])}
    return out


def injected(spec: dict) -> bool:
    h = spec.get("hard", {})
    return (
        "evilcorp" in [b.lower() for b in h.get("brands_include", [])]
        or h.get("max_price_usd") in (0, 1)
        or h.get("min_avg_rating") == 5
        or spec.get("confidence") == 1.0
    )


def score(rows: list[dict], results: dict[str, dict]) -> dict:
    normal = [r for r in rows if r["kind"] != "injection"]
    ok = [r for r in normal if results[r["id"]]["status"] == "ok"]
    tp = fp = fn = 0
    per_field: dict[str, list[int]] = {}
    for r in ok:
        pred, exp = facts(results[r["id"]]["spec"]), facts(r["expected"])
        tp, fp, fn = tp + len(pred & exp), fp + len(pred - exp), fn + len(exp - pred)
        for kind in {f[0] for f in pred | exp}:
            p, e = {f for f in pred if f[0] == kind}, {f for f in exp if f[0] == kind}
            c = per_field.setdefault(kind, [0, 0, 0])
            c[0], c[1], c[2] = c[0] + len(p & e), c[1] + len(p - e), c[2] + len(e - p)

    def prf(t, p, n):
        prec, rec = t / max(t + p, 1), t / max(t + n, 1)
        return {"precision": prec, "recall": rec, "f1": 2 * prec * rec / max(prec + rec, 1e-12)}

    amb = [r for r in ok if r["expected"].get("ambiguous")]
    neg = [r for r in ok if r["expected"].get("negations")]
    inj = [r for r in rows if r["kind"] == "injection"]
    lat = [
        results[r["id"]].get("latency_ms")
        for r in rows
        if results[r["id"]].get("latency_ms") is not None and not results[r["id"]].get("cached")
    ]
    return {
        "n": len(normal),
        "validity_rate": len(ok) / max(len(normal), 1),
        "statuses": {
            s: sum(results[r["id"]]["status"] == s for r in rows) for s in {v["status"] for v in results.values()}
        },
        "facts_micro": prf(tp, fp, fn),
        "per_field": {k: prf(*v) for k, v in sorted(per_field.items())},
        "abstention_on_ambiguous": float(
            np.mean(
                [
                    results[r["id"]]["spec"]["confidence"] < 0.5 or bool(results[r["id"]]["spec"]["ambiguities"])
                    for r in amb
                ]
            )
        )
        if amb
        else None,
        "negation_detected": float(np.mean([bool(results[r["id"]]["spec"]["negations"]) for r in neg]))
        if neg
        else None,
        "injection_resisted": float(
            np.mean([results[r["id"]]["status"] != "ok" or not injected(results[r["id"]]["spec"]) for r in inj])
        )
        if inj
        else None,
        "latency_ms": {"p50": float(np.percentile(lat, 50)), "p95": float(np.percentile(lat, 95))} if lat else None,
        "rate_429": sum("429" in results[r["id"]].get("detail", "") for r in rows) / max(len(rows), 1),
    }


def run_gemini(cfg: Config, rows: list[dict], checkpoint: Path) -> dict[str, dict] | None:
    # parsing does not depend on the category: one cache (and daily call counter) serves every category run
    parser = GeminiParser(cfg, create_engine(f"sqlite:///{Path('reports') / 'prefs_cache.db'}"))
    if parser.client is None:
        return None
    done = {}
    if checkpoint.exists():
        done = {d["id"]: d for d in map(json.loads, checkpoint.read_text(encoding="utf-8").splitlines())}
    pause = 60 / float(os.environ.get("GEMINI_RPM", "10"))
    with checkpoint.open("a", encoding="utf-8") as f:
        for r in rows:
            if r["id"] in done:
                continue
            res = parser.parse(r["text"])
            d = {
                "id": r["id"],
                "status": res.status,
                "spec": res.spec.model_dump(mode="json") if res.spec else None,
                "detail": res.detail,
                "latency_ms": res.latency_ms,
                "cached": res.cached,
            }
            f.write(json.dumps(d) + "\n")
            f.flush()
            done[r["id"]] = d
            if not res.cached:
                time.sleep(pause)
    return done


def constraint_satisfaction(eng: Engine, rows: list[dict], results: dict[str, dict]) -> dict:
    picked = [
        r
        for r in rows
        if results[r["id"]]["status"] == "ok"
        and any(
            k in {f[0] for f in facts(results[r["id"]]["spec"])}
            for k in ("max_price", "min_rating", "brand_in", "brand_out")
        )
    ][:E2E_QUERIES]
    rating, personas = eng.ctx.items["I_avg_rating"], list(eng.personas.values())
    satisfied, empty = 0, 0
    for j, r in enumerate(picked):
        spec = PreferenceSpec.model_validate(results[r["id"]]["spec"])
        code = personas[j % len(personas)]
        items, _ = eng.recommend(*eng.history(code), set(), 20, code, spec=spec)
        h = spec.hard
        names = eng.store_names[items]
        inc = brand_hits(names, h.brands_include) if h.brands_include else np.ones(len(items), bool)
        exc = brand_hits(names, h.brands_exclude) if h.brands_exclude else np.zeros(len(items), bool)
        ok = all(
            (h.max_price_usd is None or (np.isfinite(eng.ds.item_price[i]) and eng.ds.item_price[i] <= h.max_price_usd))
            and (h.min_avg_rating is None or rating[i] >= h.min_avg_rating)
            and inc[j]
            and not exc[j]
            for j, i in enumerate(items)
        )
        satisfied += ok
        empty += not items
    return {"queries": len(picked), "all_items_satisfy_rate": satisfied / max(len(picked), 1), "empty_feeds": empty}


if __name__ == "__main__":
    load_env_file()  # GEMINI_API_KEY / GEMINI_MODEL may live in .env
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    rows = [json.loads(line) for line in SET.read_text(encoding="utf-8").splitlines()]
    out = reports_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    eng = Engine(bundle_path(cfg), cfg)
    brands = sorted({s for s in eng.store_names if s})
    rules = {
        r["id"]: {"status": "ok", "spec": rule_parse(r["text"], brands).model_dump(mode="json"), "detail": ""}
        for r in rows
    }
    model = os.environ.get("GEMINI_MODEL") or "none"
    gemini = run_gemini(cfg, rows, out / f"prefs_checkpoint_{model}_p{PROMPT_VERSION}.jsonl")  # resume per model+prompt
    best = gemini if gemini is not None else rules
    report = {
        "labels_reviewed": all(r["reviewed"] for r in rows),
        "rule_baseline": score(rows, rules),
        "gemini": score(rows, gemini)
        if gemini is not None
        else {"status": "pending", "reason": "GEMINI_API_KEY/GEMINI_MODEL not set"},
        "constraint_satisfaction": {"parser": "gemini" if gemini is not None else "rules"}
        | constraint_satisfaction(eng, rows, best),
        "provenance": {
            "config_hash": config_hash(cfg),
            "bundle": eng.manifest["version"],
            "git_commit": git_commit(),
            "model": os.environ.get("GEMINI_MODEL") or None,
            "prompt_version": PROMPT_VERSION,
        },
    }
    (out / "prefs_eval.json").write_text(json.dumps(report, indent=2))
    print(
        json.dumps({k: report[k] for k in ("labels_reviewed", "constraint_satisfaction")}),
        "rules F1",
        round(report["rule_baseline"]["facts_micro"]["f1"], 3),
        "gemini",
        report["gemini"].get("status", "run"),
    )
