"""Writes docs/readme/data.json: what the README banner and dividers draw, taken from the Video Games model bundle.

    python docs/readme/data.py        (needs artifacts/Video_Games/bundles; then run build.mjs)

banner: a 2-D t-SNE map of the two-tower item vectors, with one demo shopper's history, candidates and final picks,
and a link from each pick to the closest product in that history.
strips: for each demo shopper, where the final picks sat in the retrieval order.
"""

import json
from pathlib import Path

import numpy as np
from sklearn.manifold import TSNE

from onlyfinds.api.engine import Engine
from onlyfinds.config import SEED, load_config
from onlyfinds.evaluation.protocol import Queries
from onlyfinds.ranking.pipeline import candidates

ROOT = Path(__file__).resolve().parents[2]
SHOPPERS = ["p00", "p01", "p02", "p03", "p04"]  # the five shoppers in the web demo
BANNER = "p01"

cfg = load_config(ROOT / "configs/default.yaml")
bundles = ROOT / "artifacts/Video_Games/bundles"
engine = Engine(bundles / (bundles / "LATEST").read_text().strip(), cfg)
out = {"items": engine.ds.n_vocab, "shopper": BANNER, "strips": {}}

for p in SHOPPERS:
    user = engine.personas[p]
    hist, ts = engine.history(user)
    picks, trace = engine.recommend(hist, ts, set(), cfg.K_feed, user)
    demo = json.loads((ROOT / f"apps/web/public/demo/Video_Games/feed_{p}.json").read_text(encoding="utf8"))
    assert [engine.ds.item_ids[i] for i in picks] == [x["item_id"] for x in demo["items"]], f"{p} differs from the demo"
    q = Queries(3, engine.t, np.array([user]), [hist], [ts], [np.empty(0, np.int32)])
    order = [int(i) for i in candidates(engine.sources, q, cfg).idx[0] if i >= 0]
    assert len(order) == trace["candidates"]
    out["strips"][p] = {"candidates": len(order), "picks": sorted(order.index(i) for i in picks)}
    if p == BANNER:
        out |= {"history": [int(i) for i in hist if i < engine.ds.n_vocab], "candidates": order, "picks": picks}

vecs = engine.sources["tt"].item_vecs
near = np.array(out["history"])[(vecs[out["picks"]] @ vecs[out["history"]].T).argmax(1)]  # closest past item per pick
out["links"] = [[int(a), int(b)] for a, b in zip(near, out["picks"], strict=True)]
xy = TSNE(init="pca", perplexity=30, max_iter=600, random_state=SEED, n_jobs=8).fit_transform(vecs)
xy = (xy - xy.min(0)) / (xy.max(0) - xy.min(0))
out["xy"] = [[round(float(x), 4), round(float(y), 4)] for x, y in xy]
(Path(__file__).parent / "data.json").write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf8")
print({k: v for k, v in out.items() if k not in ("xy", "candidates")})
