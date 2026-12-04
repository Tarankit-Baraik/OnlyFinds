import shutil
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from onlyfinds.api.app import create_app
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
