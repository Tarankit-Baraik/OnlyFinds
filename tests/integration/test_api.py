import shutil
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from onlyfinds.api.app import PARSE_LIMIT, create_app, multi_app, serve_all
from onlyfinds.api.engine import Engine


@pytest.fixture(scope="module")
def engine(toy_bundle, toy_cfg):
    return Engine(toy_bundle, toy_cfg)


@pytest.fixture
def db(tmp_path):
    return create_engine(f"sqlite:///{tmp_path / 'api.db'}")


@pytest.fixture
def client(engine, toy_cfg, db):
    return TestClient(create_app(toy_cfg, db, rec=engine))


def ids(feed):
    return [it["item_id"] for it in feed["items"]]


def test_feed_trace_and_personas(client, engine):
    personas = client.get("/api/v1/personas").json()
    assert personas and personas[0]["user_id"] == "p00"
    r = client.get("/api/v1/feed", params={"user_id": "p00", "k": 10}).json()
    assert len(r["items"]) == 10 and r["preferences_status"] == "none"
    seen = {engine.ds.item_ids[i] for i in engine.history(engine.personas["p00"])[0]}
    assert not seen & set(ids(r))
    trace = client.get(f"/api/v1/feed/{r['request_id']}/trace").json()
    assert set(trace["stage_ms"]) == {"retrieve", "features", "rank", "rerank"} and trace["items"]
    assert client.get(f"/api/v1/items/{ids(r)[0]}").json()["item_id"] == ids(r)[0]
    assert client.get("/api/v1/models").json()["feature_version"]


def test_click_changes_next_feed_and_hide_removes_immediately(client):
    body = {"session_id": "s1", "user_id": "p01", "k": 10}
    first = ids(client.post("/api/v1/feed", json=body).json())
    assert client.post("/api/v1/events", json={"session_id": "s1", "type": "click", "item_id": first[0]}).json()["ok"]
    second = ids(client.post("/api/v1/feed", json=body).json())
    assert first[0] not in second and second != first
    client.post("/api/v1/events", json={"session_id": "s1", "type": "hide", "item_id": second[0]})
    third = ids(client.post("/api/v1/feed", json=body).json())
    assert second[0] not in third


def test_session_survives_restart(engine, toy_cfg, db):
    c1 = TestClient(create_app(toy_cfg, db, rec=engine))
    item = ids(c1.get("/api/v1/feed", params={"user_id": "p02"}).json())[0]
    c1.post("/api/v1/feed", json={"session_id": "s2", "user_id": "p02"})
    c1.post("/api/v1/events", json={"session_id": "s2", "type": "hide", "item_id": item})
    c2 = TestClient(create_app(toy_cfg, db, rec=engine))  # fresh in-memory cache, same DB
    assert item not in ids(c2.post("/api/v1/feed", json={"session_id": "s2"}).json())


def test_error_bodies(client):
    r = client.get("/api/v1/feed", params={"user_id": "nobody"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = client.get("/api/v1/feed", params={"user_id": "p00", "k": 1000})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"
    r = client.post("/api/v1/events", json={"session_id": "bad id!", "type": "click", "item_id": "x"})
    assert r.status_code == 422
    r = client.post("/api/v1/events", json={"session_id": "s3", "type": "click", "item_id": "NOPE"})
    assert r.status_code == 404
    r = client.post("/api/v1/feed", content="x" * 20_000, headers={"content-type": "application/json"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"


def test_startup_fails_on_tampered_bundle(toy_bundle, toy_cfg, tmp_path):
    bad = tmp_path / "bad"
    shutil.copytree(toy_bundle, bad)
    with open(bad / "policy.yaml", "a") as f:
        f.write("# tampered\n")
    with pytest.raises(RuntimeError, match="policy.yaml: sha256 mismatch"):
        Engine(bad, toy_cfg)


def test_no_bundle_gives_503(toy_cfg, db):
    c = TestClient(create_app(toy_cfg, db, rec=None))
    assert c.get("/api/v1/health").json()["engine"] == "unavailable"
    r = c.get("/api/v1/feed", params={"user_id": "p00"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "unavailable"


def test_simulator_on_toy(engine, toy_cfg):
    from onlyfinds.evaluation.simulator import simulate

    r = simulate(engine, toy_cfg, n_users=20, max_steps=3)
    assert r["users"] == 20 and len(r["hit_rate_per_step"]) == 3 and 0 <= r["hit_rate_overall"] <= 1
    assert r["label"].startswith("simulated")


def test_bad_persona_is_not_bound_and_chunked_post_rejected(client):
    assert client.post("/api/v1/feed", json={"session_id": "s9", "user_id": "typo"}).status_code == 404
    assert client.post("/api/v1/feed", json={"session_id": "s9", "user_id": "p00"}).status_code == 200
    r = client.post("/api/v1/feed", content=iter([b'{"user_id": "p00"}']), headers={"content-type": "application/json"})
    assert r.status_code == 411 and r.json()["error"]["code"] == "length_required"


def test_session_cache_evicts_and_rebuilds_from_db(engine, toy_cfg, db, monkeypatch):
    import onlyfinds.api.app as app_module

    monkeypatch.setattr(app_module, "SESSION_CACHE", 1)
    c = TestClient(create_app(toy_cfg, db, rec=engine))
    item = ids(c.get("/api/v1/feed", params={"user_id": "p03"}).json())[0]
    c.post("/api/v1/feed", json={"session_id": "a1", "user_id": "p03"})
    c.post("/api/v1/events", json={"session_id": "a1", "type": "hide", "item_id": item})
    c.post("/api/v1/feed", json={"session_id": "b1", "user_id": "p04"})  # evicts a1 from the cache
    assert item not in ids(c.post("/api/v1/feed", json={"session_id": "a1"}).json())


def test_concurrent_session_binding_keeps_first_persona(engine, toy_cfg, db, monkeypatch):
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session

    import onlyfinds.api.app as app_module
    from onlyfinds.db import SessionRow

    def commit(self):  # another request binds the same new session between our read and our write
        if any(isinstance(o, SessionRow) for o in self.new):
            with Session(db) as other:
                other.add(SessionRow(session_id="r1", persona_id="p01", created_at=datetime.now(UTC)))
                other.commit()
            raise IntegrityError("INSERT INTO sessions", {}, Exception("duplicate key"))
        return Session.commit(self)

    c = TestClient(create_app(toy_cfg, db, rec=engine))
    monkeypatch.setattr(app_module, "Session", type("RacingSession", (Session,), {"commit": commit}))
    r = c.post("/api/v1/feed", json={"session_id": "r1", "user_id": "p00"})
    assert r.status_code == 200 and r.json()["user_id"] == "p01"


def test_binding_never_overwrites_a_persona_already_in_the_db(engine, toy_cfg, db):
    from sqlalchemy.orm import Session

    from onlyfinds.db import SessionRow

    c = TestClient(create_app(toy_cfg, db, rec=engine))
    item = ids(c.get("/api/v1/feed", params={"user_id": "p00"}).json())[0]
    c.post("/api/v1/events", json={"session_id": "w1", "type": "hide", "item_id": item})  # cached, no persona yet
    with Session(db) as other:  # a concurrent request binds w1 to p01 in the DB
        other.add(SessionRow(session_id="w1", persona_id="p01", created_at=datetime.now(UTC)))
        other.commit()
    assert c.post("/api/v1/feed", json={"session_id": "w1", "user_id": "p00"}).json()["user_id"] == "p01"
    with Session(db) as s:
        assert s.get(SessionRow, "w1").persona_id == "p01"


def test_catalogue_browse_images_and_anonymous_session(engine, toy_cfg, db):
    first = engine.ds.item_ids[0]
    client = TestClient(create_app(toy_cfg, db, rec=engine, images={first: "https://img.example/x.jpg"}))
    page = client.get("/api/v1/items", params={"limit": 5}).json()
    assert len(page["items"]) == 5 and page["total"] <= engine.ds.n_vocab
    assert all(it["title"] and "image" in it for it in page["items"])
    word = page["items"][0]["title"].split()[0]
    hits = client.get("/api/v1/items", params={"q": word.upper(), "limit": 48}).json()["items"]
    assert hits and all(word.lower() in it["title"].lower() for it in hits)
    assert client.get("/api/v1/items", params={"limit": 49}).status_code == 422
    assert client.get(f"/api/v1/items/{first}").json()["image"] == "https://img.example/x.jpg"
    # a session without a persona starts cold, then follows its own likes
    cold = ids(client.post("/api/v1/feed", json={"session_id": "me-1", "k": 10}).json())
    assert len(cold) == 10
    client.post("/api/v1/events", json={"session_id": "me-1", "type": "like", "item_id": cold[0]})
    warm = client.post("/api/v1/feed", json={"session_id": "me-1", "k": 10}).json()
    assert warm["user_id"] is None and cold[0] not in ids(warm)
    # unlike takes it back out of the history, also after a restart (rebuilt from stored events)
    r = client.post("/api/v1/events", json={"session_id": "me-1", "type": "unlike", "item_id": cold[0]}).json()
    assert r["history_len"] == 0
    fresh = TestClient(create_app(toy_cfg, db, rec=engine, images={}))
    assert fresh.post("/api/v1/events", json={"session_id": "me-1", "type": "view", "item_id": cold[0]}).json()[
        "history_len"] == 0


def test_multi_app_mounts_each_category(toy_cfg, db):
    other = toy_cfg.model_copy(update={"category": "Other"})
    app = TestClient(multi_app([toy_cfg, other], engine=db, rec=None))
    assert app.get(f"/{toy_cfg.category}/api/v1/health").json()["category"] == toy_cfg.category
    assert app.get("/Other/api/v1/health").json() == {"status": "ok", "category": "Other", "engine": "unavailable"}
    # one parse rate limit per client across categories, not one per category
    for _ in range(PARSE_LIMIT):
        assert app.post(f"/{toy_cfg.category}/api/v1/preferences/parse", json={"text": "x"}).status_code == 200
    assert app.post("/Other/api/v1/preferences/parse", json={"text": "x"}).status_code == 429


def test_serve_all_refuses_single_bundle_override(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no .env here: the test never loads real keys
    monkeypatch.setenv("ONLYFINDS_BUNDLE", "some/bundle")
    with pytest.raises(SystemExit, match="ONLYFINDS_BUNDLE"):
        serve_all()
