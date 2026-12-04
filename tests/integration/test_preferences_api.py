import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from onlyfinds.api.app import PARSE_LIMIT, create_app
from onlyfinds.api.engine import Engine
from onlyfinds.preferences.apply import brand_hits
from onlyfinds.preferences.schema import PreferenceSpec
from tests.conftest import fake_embed

SPECS = [
    {"hard": {"max_price_usd": 60}},
    {"hard": {"brands_exclude": ["Store00", "Store01", "Store02"]}},
    {"hard": {"brands_include": ["Store03", "Store04"]}},
    {"hard": {"min_avg_rating": 4.0}},
    {"hard": {"max_price_usd": 150, "min_avg_rating": 3.5}, "price_preference": "low",
     "retrieval_text": "toy item cat2", "intent_categories": ["Cat2 Sub1"]},
]


@pytest.fixture(scope="module")
def engine(toy_bundle, toy_cfg):
    eng = Engine(toy_bundle, toy_cfg)
    eng.encode = fake_embed  # no bundled encoder in the toy bundle
    return eng


@pytest.fixture
def client(engine, toy_cfg, tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return TestClient(create_app(toy_cfg, create_engine(f"sqlite:///{tmp_path / 'a.db'}"), rec=engine))


@pytest.mark.parametrize("raw", SPECS)
def test_hard_constraints_always_satisfied(engine, raw):
    spec = PreferenceSpec.model_validate(raw)
    rating = engine.ctx.items["I_avg_rating"]
    for code in list(engine.personas.values())[:8]:
        h, ts = engine.history(code)
        items, trace = engine.recommend(h, ts, set(), 20, code, spec=spec)
        hard = spec.hard
        names = engine.store_names[items]
        assert not hard.brands_include or brand_hits(names, hard.brands_include).all()
        assert not brand_hits(names, hard.brands_exclude).any()
        for i in items:
            price = engine.ds.item_price[i]
            assert hard.max_price_usd is None or (np.isfinite(price) and price <= hard.max_price_usd)
            assert hard.min_avg_rating is None or rating[i] >= hard.min_avg_rating
        assert trace["preferences"]["excluded_by"] is not None


def test_text_spec_uses_semantic_retrieval_and_traces_matches(engine):
    spec = PreferenceSpec.model_validate(SPECS[-1])
    code = engine.personas["p00"]
    items, trace = engine.recommend(*engine.history(code), set(), 10, code, spec=spec)
    assert items and trace["preferences"]["text_retrieval"]
    assert all("preference_match" in a for a in trace["items"] if "position" in a)


def test_feed_with_spec_parse_disabled_and_errors(client):
    r = client.post("/api/v1/feed", json={"user_id": "p00", "k": 5, "spec": SPECS[0]}).json()
    assert r["preferences_status"] == "ok" and all(it["price"] <= 60 for it in r["items"])
    bad = client.post("/api/v1/feed", json={"user_id": "p00", "spec": {"hard": {"max_price_usd": -1}}})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_request"
    extra = client.post("/api/v1/feed", json={"user_id": "p00", "spec": {"is_admin": True}})
    assert extra.status_code == 422
    assert client.post("/api/v1/preferences/parse", json={"text": "cheap earbuds"}).json()["status"] == "disabled"


def test_parse_rate_limited(client):
    codes = [client.post("/api/v1/preferences/parse", json={"text": "x"}).status_code for _ in range(PARSE_LIMIT + 2)]
    assert codes[:PARSE_LIMIT] == [200] * PARSE_LIMIT and codes[-1] == 429


def test_brand_hits_whole_words_case_insensitive_with_aliases():
    names = np.array(["Sony Computer Entertainment", "PlayStation", "SONY", "Nintendo", "Bosenay", "ID@Xbox", "FOXBOX"],
                     dtype=object)
    assert brand_hits(names, ["sony"]).tolist() == [True, True, True, False, False, False, False]
    assert brand_hits(names, ["bose"]).tolist() == [False] * 7
    assert brand_hits(names, ["Microsoft"]).tolist() == [False] * 5 + [True, False]
    assert brand_hits(names, []).tolist() == brand_hits(names, [" ", ""]).tolist() == [False] * 7
    assert brand_hits(np.array(["PWR+", "PWR+ Pro", "Mount-It!", "PWRX"], dtype=object),
                      ["pwr+", "Mount-It!"]).tolist() == [True, True, True, False]
