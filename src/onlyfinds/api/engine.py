"""Serving engine: candidates -> filter -> rank -> re-rank -> trace, from a verified artifact bundle.

Feeds are served as of the bundle snapshot t = W3 start; known-user history is everything before t.
"""

import time
from pathlib import Path

import duckdb
import numpy as np
import yaml

from onlyfinds.bundle import verify
from onlyfinds.config import SEED, Config
from onlyfinds.data.load import load
from onlyfinds.evaluation.protocol import Queries
from onlyfinds.features.build import build_matrix, context
from onlyfinds.preferences.apply import apply_spec
from onlyfinds.preferences.schema import PreferenceSpec
from onlyfinds.ranking.ranker import Ranker
from onlyfinds.reranking.mmr import Policy, novelty, rerank, unit
from onlyfinds.retrieval.merge import merge
from onlyfinds.retrieval.semantic import load_or_embed
from onlyfinds.retrieval.sources import ORDER, load_sources

N_PERSONAS = 20
PREF_SEM_QUOTA = 100  # candidates retrieved by preference text when a spec carries text


class Engine:
    def __init__(self, bundle: Path, cfg: Config):
        self.manifest = verify(bundle, cfg)  # tampered or mismatched bundle aborts startup
        self.cfg, self.bundle = cfg, bundle
        self.ds = ds = load(bundle / "processed")
        self.emb = load_or_embed(ds, bundle / "retrieval")
        self.sources = load_sources(cfg, ds, bundle / "retrieval", emb=self.emb)
        self.ranker = Ranker.load(bundle / "ranker.pkl")
        p = yaml.safe_load((bundle / "policy.yaml").read_text())
        self.policy = Policy(p["lambda"], p["cat_cap"], p["brand_cap"], p["novelty_w"], p["dup_cos"])
        self.t = ds.window_start(3)
        self.ctx = context(ds, self.emb, self.sources["knn"].sim, cfg.hist_len, self.t)
        self.novelty = novelty(ds)
        meta = dict(duckdb.execute("SELECT parent_asin, {'title': title, 'cat': cat_leaf, 'store': store, "
                                   "'price': price} FROM read_parquet(?)",
                                   [str(bundle / "processed" / "items.parquet")]).fetchall())
        self.meta = [meta.get(a, {}) for a in ds.item_ids]
        self.has_title = np.array([bool((m or {}).get("title")) for m in self.meta])
        self.store_names = np.array([(m or {}).get("store") or "" for m in self.meta], dtype=object)
        self._encode, self._cat_vecs = "unloaded", None
        self.index = {a: i for i, a in enumerate(ds.item_ids)}
        self.personas = self._personas()

    @property
    def encode(self):
        """Bundled MiniLM text encoder (texts -> normalized vectors), or None if the bundle has none."""
        if self._encode == "unloaded":
            path = self.bundle / "encoder"
            self._encode = None
            if path.exists():
                from sentence_transformers import SentenceTransformer

                model = SentenceTransformer(str(path), device="cpu")
                self._encode = lambda texts: model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        return self._encode

    @encode.setter
    def encode(self, fn) -> None:
        self._encode, self._cat_vecs = fn, None

    def _personas(self) -> dict[str, int]:
        """Anonymized W3 warm users (>= 5 interactions before t, active in W3) -> user code."""
        ds = self.ds
        row_user = ds.row_user()
        hist = np.bincount(row_user[ds.inter_ts < self.t], minlength=len(ds.user_ids))
        active = np.bincount(row_user[ds.inter_win == 3], minlength=len(ds.user_ids)) > 0
        pool = np.flatnonzero((hist >= 5) & active)
        pick = np.sort(np.random.default_rng(SEED).choice(pool, min(N_PERSONAS, len(pool)), replace=False))
        return {f"p{j:02d}": int(u) for j, u in enumerate(pick)}

    def history(self, user_code: int) -> tuple[np.ndarray, np.ndarray]:
        ds = self.ds
        lo, hi = ds.user_start[user_code], ds.user_start[user_code + 1]
        m = ds.inter_ts[lo:hi] < self.t
        return ds.inter_item[lo:hi][m], ds.inter_ts[lo:hi][m]

    def item(self, idx: int) -> dict:
        m = self.meta[idx] or {}
        return {"item_id": self.ds.item_ids[idx], "title": m.get("title"), "category": m.get("cat"),
                "store": m.get("store"), "price": m.get("price")}

    def recommend(self, hist: np.ndarray, hist_ts: np.ndarray, hidden: set[int], k: int,
                  user_code: int = -1, spec: PreferenceSpec | None = None) -> tuple[list[int], dict]:
        """Top-k catalog indices for one user plus a trace with per-stage timings and per-item adjustments."""
        ms, t0 = {}, time.perf_counter()

        def lap(stage):
            nonlocal t0
            ms[stage] = round((time.perf_counter() - t0) * 1000, 2)
            t0 = time.perf_counter()

        q = Queries(3, self.t, np.array([user_code]), [hist], [hist_ts], [np.empty(0, np.int32)])
        pref, quotas = None, self.cfg.quotas.model_dump()
        if spec is not None:
            enc = self.encode
            if enc is not None and self._cat_vecs is None and self.ds.cat_names:
                self._cat_vecs = enc(self.ds.cat_names)
            pref = apply_spec(spec, self.ds, self.ctx.items["I_avg_rating"], self.store_names, enc, self._cat_vecs,
                              self.cfg)
            lap("preferences")  # first call also loads the bundled encoder
        results = {s: self.sources[s].retrieve(q, self.cfg.N_candidates) for s in ORDER}
        if pref is not None and pref.text_vec is not None:  # semantic source follows the preference text
            results["sem"] = self.sources["sem"].retrieve_text(pref.text_vec, q, self.cfg.N_candidates)
            quotas["sem"] = max(quotas["sem"], PREF_SEM_QUOTA)
        cand = merge(results, quotas, self.cfg.N_candidates)
        lap("retrieve")
        x, _, ri = build_matrix(q, cand, self.ctx)
        lap("features")
        keep = self.has_title[ri] & ~np.isin(ri, list(hidden))  # seen items are already excluded by retrieval
        if pref is not None:
            keep &= pref.allowed[ri]
        scores = self.ranker.predict(x[keep]) if keep.any() else np.empty(0)
        items = ri[keep]
        match = np.zeros(len(items))
        if pref is not None and len(items):
            match = self.emb[items] @ pref.text_vec if pref.text_vec is not None else match
            scores = unit(scores) + self.cfg.pref_blend_w * match + pref.boost[items]
        lap("rank")
        sel, adjustments = rerank(items, scores, self.emb, self.ds.item_cat, self.ds.item_store, self.novelty, k,
                                  self.policy) if len(items) else (np.empty(0, int), [])
        lap("rerank")
        valid = cand.idx[0] >= 0
        src_rank = {int(i): {s: (None if np.isnan(r) else int(r)) for s, r in zip(ORDER, row, strict=True)}
                    for i, row in zip(cand.idx[0][valid], cand.rank[0][valid], strict=True)}
        for a in adjustments:
            a["source_ranks"] = src_rank.get(a["item"])
            a["item"] = self.ds.item_ids[a["item"]]
        pref_match = {self.ds.item_ids[i]: float(m) for i, m in zip(items, match, strict=True)}
        for a in adjustments:
            if pref is not None and "position" in a:
                a["preference_match"] = pref_match.get(a["item"])
        trace = {"candidates": int(valid.sum()), "filtered_out": int((~keep).sum()), "hidden": len(hidden),
                 "history_len": len(hist), "stage_ms": ms, "policy": self.policy.__dict__, "items": adjustments,
                 "preferences": None if pref is None else {
                     "excluded_by": pref.excluded, "intent_categories": pref.intent_cats,
                     "text_retrieval": pref.text_vec is not None, "blend_w": self.cfg.pref_blend_w}}
        return [int(i) for i in sel], trace
