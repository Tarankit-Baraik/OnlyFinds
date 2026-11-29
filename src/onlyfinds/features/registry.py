"""Ranker feature registry: name -> group -> availability. Every feature is a pure function of data with ts < t.

No C_* (context) group: training queries all share t = window start, so day-of-week would be constant and unlearnable.
No preference features: there are no historical intent labels; preferences apply in P6 via filters and blending.
"""

from onlyfinds.retrieval.sources import ORDER

FEATURES: list[tuple[str, str, str]] = [
    ("U_n_30", "U", "user interactions in the 30 days before t"),
    ("U_n_90", "U", "user interactions in the 90 days before t"),
    ("U_n_all", "U", "user interactions before t"),
    ("U_cat_entropy", "U", "entropy of history cat_leaf"),
    ("U_avg_price", "U", "mean known price of history items (meta snapshot)"),
    ("U_days_since_last", "U", "days from last history interaction to t"),
    ("I_pop30_pct", "I", "rank-percentile of item interactions in 30 days before t"),
    ("I_pop90_pct", "I", "rank-percentile of item interactions in 90 days before t"),
    ("I_pop_all_pct", "I", "rank-percentile of item interactions before t"),
    ("I_avg_rating", "I", "mean rating of item interactions before t (recomputed, not meta average_rating)"),
    ("I_price_pct", "I", "price percentile within cat_leaf (meta snapshot)"),
    ("I_age_days", "I", "days since the item's first interaction before t"),
    ("UI_n_sources", "UI_src", "number of retrieval sources returning the item"),
    *[(f"UI_{s}_{k}", "UI_src", f"{s} retrieval {k} (W0-trained, history < t); NaN if absent") for s in ORDER
      for k in ("rank", "score")],
    ("UI_cos_hist", "UI_sim", "cosine of item text to mean of last hist_len history texts"),
    ("UI_maxsim_last3", "UI_sim", "max cosine of item text to the last 3 history items"),
    ("UI_cooc_last", "UI_sim", "W0 item-kNN similarity to the last vocab history item"),
    ("UI_cat_match", "UI_match", "share of history in the item's cat_leaf"),
    ("UI_price_ratio", "UI_match", "item price / user's mean history price"),
    ("UI_brand_match", "UI_match", "share of history from the item's store"),
]
NAMES = [f[0] for f in FEATURES]
GROUPS = {g: [n for n, gg, _ in FEATURES if gg == g] for g in dict.fromkeys(f[1] for f in FEATURES)}
