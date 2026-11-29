"""Apply a validated PreferenceSpec inside the engine: hard filters, soft boosts and a preference text vector.

The LLM never retrieves or ranks; it only produces the spec. Missing price with an active price constraint means
the item is excluded (counted in the trace).
"""

from dataclasses import dataclass, field

import numpy as np

from onlyfinds.config import Config
from onlyfinds.data.load import Dataset
from onlyfinds.preferences.schema import PreferenceSpec

INTENT_MIN_COS = 0.5  # below this an intent maps to no category and stays free text only
SOFT_BOOST = 0.1


@dataclass
class Applied:
    allowed: np.ndarray  # bool per catalog item: passes every hard constraint
    excluded: dict[str, int]  # constraint -> items it removed (unknown price counted separately)
    boost: np.ndarray  # soft boost per catalog item (category intent, price band)
    text_vec: np.ndarray | None  # normalized embedding of retrieval_text + desired attributes
    intent_cats: list[str] = field(default_factory=list)


def brand_hits(store_names: np.ndarray, brands: list[str]) -> np.ndarray:
    """True where the store name contains any brand, case-insensitive ("sony" hits "Sony Computer Entertainment").

    shortcut: no alias table, so "Sony" misses stores named "PlayStation"; add aliases if users rely on parent brands.
    """
    lower = np.char.lower(np.asarray(store_names, dtype=str))
    hit = np.zeros(len(lower), bool)
    for b in brands:
        hit |= np.char.find(lower, b.lower()) >= 0
    return hit


def spec_text(spec: PreferenceSpec) -> str:
    attrs = ", ".join(a.aspect.value.replace("_", " ") for a in spec.desired_attributes
                      if a.importance != "low")
    return ". ".join(t for t in (spec.retrieval_text, attrs, ", ".join(spec.use_cases)) if t)


def apply_spec(spec: PreferenceSpec, ds: Dataset, avg_rating: np.ndarray, store_names: np.ndarray, encode,
               cat_vecs: np.ndarray | None, cfg: Config) -> Applied:
    """encode(list[str]) -> normalized vectors, or None when no encoder is bundled (text features then skip)."""
    n = len(ds.item_ids)
    allowed, excluded = np.ones(n, bool), {}

    def restrict(name: str, ok: np.ndarray) -> None:
        nonlocal allowed
        excluded[name] = int((allowed & ~ok).sum())
        allowed &= ok

    h = spec.hard
    if h.max_price_usd is not None:
        known = np.isfinite(ds.item_price)
        excluded["unknown_price"] = int((allowed & ~known).sum())
        restrict("max_price_usd", known & (np.nan_to_num(ds.item_price, nan=np.inf) <= h.max_price_usd))
    if h.min_avg_rating is not None:
        restrict("min_avg_rating", np.nan_to_num(avg_rating, nan=0.0) >= h.min_avg_rating)
    if h.brands_include:
        restrict("brands_include", brand_hits(store_names, h.brands_include))
    if h.brands_exclude:
        restrict("brands_exclude", ~brand_hits(store_names, h.brands_exclude))

    boost = np.zeros(n)
    if spec.price_preference != "unspecified":
        lo, hi = getattr(cfg.price_band, spec.price_preference)
        pct = ds.item_price_pct
        boost += SOFT_BOOST * (np.isfinite(pct) & (np.nan_to_num(pct, nan=-1) >= lo) & (pct <= hi))
    text_vec, cats = None, []
    if encode is not None:
        if spec.intent_categories and cat_vecs is not None and len(ds.cat_names):
            sims = encode(spec.intent_categories) @ cat_vecs.T
            best = sims.argmax(1)
            codes = {int(b) for b, s in zip(best, sims.max(1), strict=True) if s >= INTENT_MIN_COS}
            cats = [ds.cat_names[c] for c in sorted(codes)]
            boost += SOFT_BOOST * np.isin(ds.item_cat, list(codes))
        if text := spec_text(spec):
            text_vec = encode([text])[0]
    return Applied(allowed, excluded, boost, text_vec, cats)
