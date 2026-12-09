"""Static demo data -> apps/web/public/demo/{category}/*.json, produced through the real API so shapes match live mode.

5 personas (feeds + traces), example preference sentences with stored parses and feeds, report summaries.
Parses come from Gemini when GEMINI_API_KEY/GEMINI_MODEL are set, else from the rule baseline (labelled).
Usage: python scripts/export_demo.py [--config configs/default.yaml]
"""

import argparse
import json
import os
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from onlyfinds.api.app import bundle_path, create_app, evaluation_summary
from onlyfinds.api.engine import Engine
from onlyfinds.config import load_config, load_env_file
from onlyfinds.evaluation.protocol import reports_dir
from onlyfinds.preferences.gemini_client import GeminiParser
from onlyfinds.preferences.rules import parse as rule_parse

OUT = Path("apps/web/public/demo")
N_PERSONAS = 5
EXAMPLES = {  # texts already in the parse cache where possible (pref_set.jsonl), so a re-export costs few Gemini calls
    "Video_Games": [
        "Wireless controller under $60",
        "A gaming headset with a good microphone, budget friendly",
        "Racing wheel with pedals for PlayStation",
        "Nintendo Switch games for kids",
        "Premium mechanical keyboard",
        "Portable charger for travel, at least 4 stars",
        "Comfortable headphones for long sessions",
        "Anything but Sony, a fast SSD under $120",
        "Cheap accessories for Xbox",
        "Durable carrying case",
        "Something nice for my brother",
        "A webcam for streaming that is easy to use",
    ],
    "Electronics": [
        "Wireless earbuds under $50 with long battery life",
        "Noise cancelling headphones, max $200, at least 4 stars",
        "Bluetooth speaker with great sound, budget friendly",
        "Portable SSD up to $120",
        "USB-C charger under $30 rated at least 4.5 stars",
        "Best value 4K monitor",
        "Rugged smartwatch with long battery",
        "Compact power bank below $40",
        "Anything but Apple, a tablet for drawing",
        "Logitech or Razer keyboard",
        "Easy to use webcam for my grandparents",
        "a gift for my brother",
    ],
}


def write(out: Path, name: str, data) -> None:
    (out / name).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    load_env_file()  # GEMINI_API_KEY / GEMINI_MODEL may live in .env
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, default=Path("configs/default.yaml"))
    cfg = load_config(ap.parse_args().config)
    eng = Engine(bundle_path(cfg), cfg)
    # parser shares the eval cache and daily call counter (an in-memory DB is per-thread under TestClient)
    parser = GeminiParser(cfg, create_engine(f"sqlite:///{Path('reports') / 'prefs_cache.db'}"))
    client = TestClient(create_app(cfg, create_engine("sqlite://"), rec=eng, parser=parser))
    out = OUT / cfg.category
    out.mkdir(parents=True, exist_ok=True)
    personas = client.get("/api/v1/personas").json()[:N_PERSONAS]
    write(out, "personas.json", personas)
    for p in personas:
        feed = client.get("/api/v1/feed", params={"user_id": p["user_id"], "k": 20}).json()
        feed["trace"] = client.get(f"/api/v1/feed/{feed['request_id']}/trace").json()
        write(out, f"feed_{p['user_id']}.json", feed)
    live = bool(os.environ.get("GEMINI_API_KEY") and os.environ.get("GEMINI_MODEL"))
    brands = sorted({s for s in eng.store_names if s})
    prefs = []
    for text in EXAMPLES[cfg.category]:
        if live:
            r = parser.parse(text)  # direct call: an offline export must not hit the per-IP rate limit
            parse = {"status": r.status, "spec": r.spec.model_dump(mode="json") if r.spec else None,
                     "detail": r.detail, "parser": f"gemini ({os.environ['GEMINI_MODEL']})"}
        else:
            parse = {"status": "ok", "spec": rule_parse(text, brands).model_dump(mode="json"), "detail": "",
                     "parser": "rule baseline (Gemini not configured)"}
        feed = client.post("/api/v1/feed", json={"user_id": personas[0]["user_id"], "k": 12,
                                                  "spec": parse["spec"]}).json() if parse["spec"] else None
        prefs.append({"text": text, "parse": parse, "feed": feed})
    write(out, "prefs.json", prefs)
    summary = evaluation_summary(reports_dir(cfg))
    write(out, "evaluation.json", {"category": cfg.category} | {k: v for k, v in summary.items() if k != "simulation"})
    write(out, "simulation.json", summary["simulation"])
    print(f"demo data for {cfg.category} -> {out} ({len(personas)} personas, {len(prefs)} preference examples)")
