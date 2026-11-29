"""Preference blend sweep on W2 -> reports/{category}/pref_blend_W2.json.

The serving engine is moved to t = W2 start (features, popularity and history as of W2) and serves up to 1000 W2
queries, each paired round-robin with one sentence from tests/evaluation/pref_relevance.jsonl. Per pref_blend_w:
intent-match@20 (share of feed titles matching the sentence's keyword labels) and NDCG@20 against the user's W2
positives. Pre-set rule: max intent-match@20 whose relative NDCG@20 loss vs w = 0 (same spec, no text blend) is
<= 5%. Sentences with < 20 matching titles in the catalog are skipped. Labels are drafts until "reviewed": true.
Parses come from Gemini (shared cache) when GEMINI_API_KEY/GEMINI_MODEL are set, else from the rule baseline.
Usage: python scripts/eval_pref_blend.py [--config configs/default.yaml]
"""

import argparse
import json
import os
import re
from pathlib import Path

import numpy as np
from sqlalchemy import create_engine

from onlyfinds.api.app import bundle_path
from onlyfinds.api.engine import Engine
from onlyfinds.config import SEED, config_hash, load_config, load_env_file
from onlyfinds.data.provenance import git_commit
from onlyfinds.evaluation.metrics import ranking_metrics
from onlyfinds.evaluation.protocol import build_queries, reports_dir, subsample
from onlyfinds.features.build import context
from onlyfinds.preferences.gemini_client import PROMPT_VERSION, GeminiParser
from onlyfinds.preferences.rules import parse as rule_parse

SET = Path("tests/evaluation/pref_relevance.jsonl")
WEIGHTS = [0.0, 0.3, 0.6, 1.0, 2.0]
QUERIES = 1000
MIN_SUPPORT = 20
MAX_LOSS = 0.05
K = 20


def intent_hits(titles: list[str], words: list[str]) -> np.ndarray:
    """True where a title contains a label word at a word start ("headphone" hits "Headphones", not "earphone")."""
    rx = re.compile(r"\b(?:" + "|".join(map(re.escape, words)) + ")", re.IGNORECASE)
    return np.array([bool(rx.search(t)) for t in titles])


def pick(sweep: list[dict]) -> dict:
    """Max intent-match@20 with ndcg loss <= MAX_LOSS; ties go to the smaller weight (sweep is ascending)."""
    return max((m for m in sweep if m["ndcg_loss"] <= MAX_LOSS), key=lambda m: m["intent_match@20"])


def serve(eng: Engine, q, pairs: list[dict | None]) -> tuple[float, float]:
    """(mean intent-match@20, mean NDCG@20) over queries; pairs[i] is query i's sentence (spec None = no preference)."""
    recs, match = np.full((len(q.users), K), -1), np.zeros(len(q.users))
    for i, s in enumerate(pairs):
        items, _ = eng.recommend(q.histories[i], q.hist_ts[i], set(), K, int(q.users[i]), spec=s["spec"])
        recs[i, : len(items)] = items
        match[i] = s["hits"][items].mean() if items else 0.0
    rel = np.array([np.isin(r, p) & (r >= 0) for r, p in zip(recs, q.positives, strict=True)])
    ndcg = ranking_metrics(rel, np.array([len(p) for p in q.positives]), [K])[f"ndcg@{K}"].mean()
    return float(match.mean()), float(ndcg)


if __name__ == "__main__":
    load_env_file()  # GEMINI_API_KEY / GEMINI_MODEL may live in .env
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    eng = Engine(bundle_path(cfg), cfg)
    ds = eng.ds
    eng.t = ds.window_start(2)  # serve as of W2 start so W2 interactions are unseen future
    eng.ctx = context(ds, eng.emb, eng.sources["knn"].sim, cfg.hist_len, eng.t)
    titles = [(m or {}).get("title") or "" for m in eng.meta]
    rows = [json.loads(line) for line in SET.read_text(encoding="utf-8").splitlines()]
    live = bool(os.environ.get("GEMINI_API_KEY") and os.environ.get("GEMINI_MODEL"))
    parser = GeminiParser(cfg, create_engine(f"sqlite:///{Path('reports') / 'prefs_cache.db'}")) if live else None
    brands = sorted({s for s in eng.store_names if s})
    used, skipped = [], {}
    for r in rows:
        hits = intent_hits(titles, r["title_any"])
        if hits.sum() < MIN_SUPPORT:
            skipped[r["id"]] = f"support {int(hits.sum())} < {MIN_SUPPORT}"
            continue
        if live:
            res = parser.parse(r["text"])
            if res.status != "ok":
                skipped[r["id"]] = f"parse {res.status}"
                continue
            spec = res.spec
        else:
            spec = rule_parse(r["text"], brands)
        used.append({"id": r["id"], "spec": spec, "hits": hits})
    q = subsample(build_queries(ds, 2), QUERIES)
    pairs = [used[i % len(used)] for i in range(len(q.users))]
    match0, ndcg0 = serve(eng, q, [p | {"spec": None} for p in pairs])
    sweep = []
    for w in WEIGHTS:
        eng.cfg = cfg.model_copy(update={"pref_blend_w": w})
        m, nd = serve(eng, q, pairs)
        sweep.append({"pref_blend_w": w, "intent_match@20": m, "ndcg@20": nd})
        print(sweep[-1])
    for m in sweep:
        m["ndcg_loss"] = 1 - m["ndcg@20"] / max(sweep[0]["ndcg@20"], 1e-12)
    report = {"window": "W2", "queries": len(q.users), "labels_reviewed": all(r["reviewed"] for r in rows),
              "parser": f"gemini ({os.environ['GEMINI_MODEL']}, prompt v{PROMPT_VERSION})" if live else "rules",
              "rule": f"max intent_match@20 s.t. ndcg@20 loss vs w=0 <= {MAX_LOSS}",
              "sentences_used": [u["id"] for u in used], "skipped": skipped,
              "no_preference": {"intent_match@20": match0, "ndcg@20": ndcg0}, "sweep": sweep, "chosen": pick(sweep),
              "provenance": {"config_hash": config_hash(cfg), "bundle": eng.manifest["version"],
                             "data_manifest_hash": ds.manifest_hash, "git_commit": git_commit(), "seed": SEED}}
    out = reports_dir(cfg)
    (out / "pref_blend_W2.json").write_text(json.dumps(report, indent=2))
    print("chosen", report["chosen"], "skipped", skipped)
