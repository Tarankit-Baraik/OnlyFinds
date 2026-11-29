from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from onlyfinds.api.app import create_app


def test_health_ok():
    client = TestClient(create_app(engine=create_engine("sqlite://"), rec=None))
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "category": "Video_Games", "engine": "unavailable"}


def test_health_db_down(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/missing_dir/x.db")
    r = TestClient(create_app(engine=engine, rec=None)).get("/api/v1/health")
    assert r.status_code == 503
    assert r.json() == {"error": {"code": "db_unavailable", "message": "database unreachable"}}
