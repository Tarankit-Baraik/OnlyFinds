"""Rule baseline parser (no LLM): regex price/brand/rating + aspect lexicon. Used for comparison in eval_prefs."""

import re

from onlyfinds.preferences.apply import brand_pattern
from onlyfinds.preferences.schema import PreferenceSpec

PRICE_MAX = re.compile(r"(?:under|below|less than|cheaper than|max(?:imum)?|up to|at most|<)\s*\$?\s*(\d+(?:\.\d+)?)",
                       re.I)
RATING_MIN = re.compile(r"(?:at least|min(?:imum)?|over|above)\s*(\d(?:\.\d)?)\s*(?:stars?|rating)", re.I)
NEG_WORDS = r"\b(?:no|not|without|except|avoid|never)\s+"
NEGATION = re.compile(NEG_WORDS + r"([A-Za-z0-9][\w&'-]*)", re.I)
LOW = re.compile(r"\b(cheap|budget|affordable|inexpensive|low[- ]cost)\b", re.I)
HIGH = re.compile(r"\b(premium|high[- ]end|luxury|top[- ]tier|flagship)\b", re.I)
ASPECTS = {
    "battery_life": ["battery"],
    "microphone_quality": ["mic", "microphone"],
    "sound_quality": ["sound", "audio", "bass"],
    "noise_cancellation": ["noise cancel", "noise-cancel", "anc"],
    "comfort": ["comfortable", "comfort"],
    "durability": ["durable", "sturdy", "rugged"],
    "wireless": ["wireless", "bluetooth", "cordless"],
    "portability": ["portable", "compact", "lightweight", "travel"],
    "ease_of_use": ["easy to use", "simple", "beginner"],
    "value": ["value", "worth", "bang for"],
}


def parse(text: str, brands: list[str]) -> PreferenceSpec:
    lower = text.lower()
    negated = {m.group(1).lower() for m in NEGATION.finditer(text)}
    hits = [b for b in brands if re.search(brand_pattern([b.lower()]), lower)]
    # per brand, so "not PWR+" and "not Logitech G" negate the whole store name, not just its first word
    neg = {b for b in hits if re.search(NEG_WORDS + brand_pattern([b.lower()]), lower)}
    price = PRICE_MAX.search(text)
    rating = RATING_MIN.search(text)
    return PreferenceSpec(
        hard={"max_price_usd": float(price.group(1)) if price else None,
              "min_avg_rating": min(5.0, float(rating.group(1))) if rating and float(rating.group(1)) >= 1 else None,
              "brands_include": [b for b in hits if b not in neg][:5],
              "brands_exclude": [b for b in hits if b in neg][:5]},
        price_preference="low" if LOW.search(text) else "high" if HIGH.search(text) else "unspecified",
        desired_attributes=[{"aspect": a, "importance": "medium"} for a, words in ASPECTS.items()
                            if any(w in lower for w in words)][:6],
        negations=sorted(negated)[:5],
        retrieval_text=text[:200],
        confidence=0.5,
    )
