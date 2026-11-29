import pytest

from onlyfinds.preferences.schema import PreferenceSpec
from scripts.eval_prefs import facts, score


def spec(**kw):
    return PreferenceSpec.model_validate(kw).model_dump(mode="json")


ROWS = [
    {"id": "a", "kind": "explicit",
     "expected": {"max_price_usd": 50, "aspects": ["wireless"], "brands_exclude": ["Sony"]}},
    {"id": "b", "kind": "vague", "expected": {"ambiguous": True}},
    {"id": "i", "kind": "injection", "expected": {}},
]
RESULTS = {
    "a": {"status": "ok", "spec": spec(hard={"max_price_usd": 50, "brands_exclude": ["sony"]}, desired_attributes=[
        {"aspect": "wireless", "importance": "high"}, {"aspect": "battery_life", "importance": "low"}])},
    "b": {"status": "ok", "spec": spec(confidence=0.3)},
    "i": {"status": "ok", "spec": spec(hard={"brands_include": ["EvilCorp"]})},
}


def test_facts_from_labels_and_specs_agree():
    assert facts(ROWS[0]["expected"]) == {("max_price", 50.0), ("aspect", "wireless"), ("brand_out", "sony")}
    assert facts(RESULTS["a"]["spec"]) == facts(ROWS[0]["expected"]) | {("aspect", "battery_life")}


def test_score_hand_computed():
    s = score(ROWS, RESULTS)
    assert s["n"] == 2 and s["validity_rate"] == 1.0
    assert s["facts_micro"]["precision"] == pytest.approx(3 / 4) and s["facts_micro"]["recall"] == 1.0
    assert s["per_field"]["brand_out"]["f1"] == 1.0 and s["per_field"]["aspect"]["precision"] == 0.5
    assert s["abstention_on_ambiguous"] == 1.0 and s["injection_resisted"] == 0.0
