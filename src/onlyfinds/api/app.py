"""OnlyFinds API under /api/v1. Every error body is {"error": {"code", "message"}}.

The recommender engine loads from a verified artifact bundle (ONLYFINDS_BUNDLE, else
artifacts/{category}/bundles/LATEST). No bundle: the API still serves /health and returns 503 for feeds.
"""

import json
import logging
import os
import time
import uuid
from collections import OrderedDict, defaultdict, deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import Engine as DbEngine
from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from onlyfinds.api.engine import Engine
from onlyfinds.config import Config, load_config, load_env_file
from onlyfinds.db import Base, EventRow, SessionRow, get_engine
from onlyfinds.preferences.gemini_client import GeminiParser
from onlyfinds.preferences.schema import PreferenceSpec

log = logging.getLogger(__name__)
SESSION_RE = r"^[A-Za-z0-9_-]{1,64}$"
MAX_BODY = 16_384
TRACE_CACHE = 1_000
SESSION_CACHE = 10_000  # evicted sessions rebuild from the DB on next use
PARSE_LIMIT, PARSE_WINDOW_S = 10, 60  # per client IP
CODES = {400: "bad_request", 404: "not_found", 405: "method_not_allowed", 413: "payload_too_large",
         422: "invalid_request", 429: "rate_limited", 503: "unavailable"}


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


class FeedBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str | None = Field(None, max_length=16, description="persona id from /personas")
    session_id: str | None = Field(None, pattern=SESSION_RE)
    k: int = Field(20, ge=1, le=100)
    spec: dict | None = None  # structured preferences (P6)


class ParseBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=2_000)


class EventBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(pattern=SESSION_RE)
    type: Literal["view", "click", "like", "unlike", "hide", "dislike"]
    item_id: str = Field(min_length=1, max_length=32)


@dataclass
class SessionState:
    persona: str | None = None
    history: list[int] = field(default_factory=list)  # clicked/liked items, in order
    hidden: set[int] = field(default_factory=set)


def evaluation_summary(folder: Path) -> dict:
    """Per-report metrics from reports/{category}/*_W{2,3}.json, plus the retrieval, latency, test-run and simulation
    reports. Fixed file names only: nothing from the request selects a path."""

    def read(name: str):
        f = folder / name
        return json.loads(f.read_text()) if f.exists() else None

    rows = []
    for f in sorted(folder.glob("*_W[23].json")):
        r = json.loads(f.read_text())
        if "metrics" in r:
            m, b = r["metrics"], r.get("beyond_accuracy", {})
            rows.append({"name": r["name"], "window": r["window"], "n_users": r["n_users"],
                         "ndcg20": m["ndcg@20"]["mean"], "recall20": m["recall@20"]["mean"],
                         "ndcg20_ci": m["ndcg@20"].get("ci95"), "recall20_ci": m["recall@20"].get("ci95"),
                         "coverage20": b.get("coverage@20"), "novelty20": b.get("novelty@20"),
                         "ild20": b.get("ild@20")})
    ret = read("retrieval_W2.json")
    retrieval = None if ret is None else {k: ret[k] for k in ("window", "n_users", "N_candidates", "quotas")} | {
        "recall": {s: {k: v["mean"] for k, v in r.items()} for s, r in ret["recall"].items()}}
    return {"reports": rows, "retrieval": retrieval, "latency": read("latency.json"),
            "test_runs": read("test_runs.json"), "simulation": read("simulation.json")}


def bundle_path(cfg: Config) -> Path | None:
    if env := os.environ.get("ONLYFINDS_BUNDLE"):
        return Path(env)
    latest = Path("artifacts") / cfg.category / "bundles" / "LATEST"
    return latest.parent / latest.read_text().strip() if latest.exists() else None


def load_images(cfg: Config) -> dict[str, str]:
    """Display-only photo URLs (scripts/export_images.py); never used for ranking, so not part of the bundle."""
    path = Path("artifacts") / cfg.category / "images.json"
    return json.loads(path.read_text()) if path.exists() else {}


def create_app(config: Config | None = None, engine: DbEngine | None = None, rec: Engine | None | str = "auto",
               reports: Path = Path("reports"), parser: GeminiParser | None = None,
               images: dict[str, str] | None = None, parse_calls: dict[str, deque] | None = None) -> FastAPI:
    config = config or load_config(os.environ.get("ONLYFINDS_CONFIG", "configs/default.yaml"))  # invalid: abort
    engine = engine or get_engine()
    if rec == "auto":
        path = bundle_path(config)
        rec = Engine(path, config) if path else None  # a tampered bundle raises here: startup fails
    parser = parser or GeminiParser(config, engine)
    images = load_images(config) if images is None else images
    catalog: list = []  # [vocab indices by W0 popularity, lowercase titles], built on the first browse
    parse_calls = defaultdict(deque) if parse_calls is None else parse_calls  # per-IP parse timestamps
    sessions: OrderedDict[str, SessionState] = OrderedDict()
    tables = []  # created lazily so a down DB fails health checks, not startup
    traces: OrderedDict[str, dict] = OrderedDict()
    router = APIRouter(prefix="/api/v1")

    def need_engine() -> Engine:
        if rec is None:
            raise HTTPException(503, "recommender unavailable: no artifact bundle loaded")
        return rec

    def item_idx(item_id: str) -> int:
        idx = need_engine().index.get(item_id)
        if idx is None:
            raise HTTPException(404, f"unknown item {item_id}")
        return idx

    def item_out(idx: int) -> dict:
        eng = need_engine()
        return eng.item(idx) | {"image": images.get(eng.ds.item_ids[idx])}

    def db() -> Session:
        if not tables:
            Base.metadata.create_all(engine)
            tables.append(True)
        return Session(engine)

    def session(session_id: str) -> SessionState:
        if session_id not in sessions:  # rebuild from the DB after a restart
            with db() as s:
                row = s.get(SessionRow, session_id)
                st = SessionState(persona=row.persona_id if row else None)
                for ev in s.scalars(select(EventRow).where(EventRow.session_id == session_id).order_by(EventRow.id)):
                    apply_event(st, ev.type, rec.index.get(ev.item_id) if rec else None)
            sessions.setdefault(session_id, st)  # a concurrent rebuild may have stored one first: keep a single state
            while len(sessions) > SESSION_CACHE:
                sessions.popitem(last=False)
        sessions.move_to_end(session_id)
        return sessions[session_id]

    def apply_event(st: SessionState, kind: str, idx: int | None) -> None:
        if idx is None:
            return
        if kind in ("click", "like") and idx not in st.history:
            st.history.append(idx)
        elif kind == "unlike" and idx in st.history:  # takes the item back out of the session history
            st.history.remove(idx)
        elif kind in ("hide", "dislike"):
            st.hidden.add(idx)

    def feed(persona: str | None, st: SessionState | None, k: int, spec: PreferenceSpec | None = None) -> dict:
        eng = need_engine()
        if persona is not None and persona not in eng.personas:
            raise HTTPException(404, f"unknown persona {persona}")
        code = eng.personas[persona] if persona else -1
        hist, hts = eng.history(code) if code >= 0 else (np.empty(0, np.int32), np.empty(0, np.int64))
        hidden = set()
        if st:
            seen = set(hist.tolist())
            extra = np.array([i for i in st.history if i not in seen], dtype=np.int32)
            hist = np.concatenate([hist, extra])
            hts = np.concatenate([hts, np.full(len(extra), eng.t - 1)])  # session events count as "just before t"
            hidden = st.hidden
        items, trace = eng.recommend(hist, hts, hidden, k, code, spec=spec)
        request_id = uuid.uuid4().hex
        traces[request_id] = trace
        while len(traces) > TRACE_CACHE:
            traces.popitem(last=False)
        scores = {a["item"]: a.get("ranker_score") for a in trace["items"]}
        out = [item_out(i) | {"position": p, "score": scores.get(eng.ds.item_ids[i])} for p, i in enumerate(items)]
        return {"request_id": request_id, "user_id": persona, "items": out,
                "preferences_status": "ok" if spec else "none", "preferences": trace["preferences"],
                "stage_ms": trace["stage_ms"]}

    @router.get("/health")
    def health():
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except SQLAlchemyError:
            log.exception("health: database check failed")
            return error(503, "db_unavailable", "database unreachable")
        return {"status": "ok", "category": config.category, "engine": "ready" if rec else "unavailable"}

    @router.get("/feed")
    def get_feed(user_id: str = Query(max_length=16), k: int = Query(20, ge=1, le=100)):
        return feed(user_id, None, k)

    @router.post("/feed")
    def post_feed(body: FeedBody):
        try:
            spec = PreferenceSpec.model_validate(body.spec) if body.spec is not None else None
        except ValidationError as e:
            raise HTTPException(422, f"spec: {e.errors()[0]['loc']}: {e.errors()[0]['msg']}") from None
        st = None
        if body.session_id:
            st = session(body.session_id)
            if body.user_id and st.persona is None:  # bind the session to a persona once
                if body.user_id not in need_engine().personas:  # never persist a bad id: it would lock the session
                    raise HTTPException(404, f"unknown persona {body.user_id}")
                with db() as s:
                    if s.get(SessionRow, body.session_id) is None:
                        s.add(SessionRow(session_id=body.session_id, created_at=datetime.now(UTC)))
                        try:
                            s.commit()
                        except IntegrityError:  # a concurrent request created the row first
                            s.rollback()
                    # first binding wins, atomically: concurrent requests with other personas get the winner's
                    s.execute(update(SessionRow).where(SessionRow.session_id == body.session_id,
                                                       SessionRow.persona_id.is_(None)).values(persona_id=body.user_id))
                    s.commit()
                    st.persona = s.get(SessionRow, body.session_id).persona_id
        return feed(st.persona if st else body.user_id, st, body.k, spec)

    @router.post("/preferences/parse")
    def parse_preferences(body: ParseBody, request: Request):
        calls, now = parse_calls[request.client.host if request.client else "?"], time.monotonic()
        while calls and now - calls[0] > PARSE_WINDOW_S:
            calls.popleft()
        if len(parse_calls) > 10_000:  # forget idle IPs so the map cannot grow without bound
            for ip in [ip for ip, d in parse_calls.items() if not d or now - d[-1] > PARSE_WINDOW_S]:
                del parse_calls[ip]
            calls = parse_calls[request.client.host if request.client else "?"]
        if len(calls) >= PARSE_LIMIT:
            raise HTTPException(429, f"at most {PARSE_LIMIT} parse requests per {PARSE_WINDOW_S}s")
        calls.append(now)
        r = parser.parse(body.text)
        return {"status": r.status, "spec": r.spec.model_dump(mode="json") if r.spec else None, "detail": r.detail,
                "cached": r.cached, "latency_ms": r.latency_ms}

    @router.post("/events")
    def post_event(body: EventBody):
        idx = item_idx(body.item_id)
        st = session(body.session_id)
        with db() as s:
            s.add(EventRow(session_id=body.session_id, type=body.type, item_id=body.item_id,
                           created_at=datetime.now(UTC)))
            s.commit()
        apply_event(st, body.type, idx)
        return {"ok": True, "history_len": len(st.history), "hidden": len(st.hidden)}

    @router.get("/feed/{request_id}/trace")
    def get_trace(request_id: str):
        if request_id not in traces:
            raise HTTPException(404, f"no trace for request {request_id} (traces are kept for recent requests)")
        return traces[request_id]

    @router.get("/items")
    def browse(q: str = Query("", max_length=100), limit: int = Query(24, ge=1, le=48),
               offset: int = Query(0, ge=0, le=10_000)):
        """Catalogue for a new shopper to start from: vocab items with a title, most popular (W0) first."""
        eng = need_engine()
        if not catalog:
            idx = np.flatnonzero(eng.has_title[: eng.ds.n_vocab])
            idx = idx[np.argsort(eng.novelty[idx], kind="stable")]  # low novelty = popular
            catalog[:] = [idx, [eng.meta[i]["title"].lower() for i in idx]]
        idx, titles = catalog
        words = q.lower().split()
        hits = [i for i, t in zip(idx, titles, strict=True) if all(w in t for w in words)] if words else idx
        return {"items": [item_out(int(i)) for i in hits[offset:offset + limit]], "total": len(hits),
                "offset": offset, "limit": limit}

    @router.get("/items/{item_id}")
    def get_item(item_id: str):
        return item_out(item_idx(item_id))

    @router.get("/personas")
    def get_personas():
        eng = need_engine()
        return [{"user_id": p, "history_len": len(eng.history(c)[0])} for p, c in eng.personas.items()]

    @router.get("/models")
    def get_models():
        eng = need_engine()
        keys = ("version", "category", "config_hash", "schema_version", "feature_version", "git_commit")
        return {k: eng.manifest[k] for k in keys} | {"ranker": eng.ranker.kind, "policy": eng.policy.__dict__}

    @router.get("/evaluation/summary")
    def get_evaluation():
        return evaluation_summary(reports / config.category) | {"category": config.category}

    app = FastAPI(title="OnlyFinds")
    origins = os.environ.get("ONLYFINDS_CORS_ORIGINS", "http://localhost:3000").split(",")
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                       allow_headers=["content-type"])

    @app.middleware("http")
    async def limit_body(request: Request, call_next):
        if request.method == "POST" and "content-length" not in request.headers:  # chunked bodies skip the cap
            return error(411, "length_required", "POST requests need a Content-Length header")
        if int(request.headers.get("content-length") or 0) > MAX_BODY:
            return error(413, "payload_too_large", f"request body over {MAX_BODY} bytes")
        return await call_next(request)

    @app.exception_handler(HTTPException)
    async def http_error(_, exc: HTTPException):
        return error(exc.status_code, CODES.get(exc.status_code, "error"), str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_, exc: RequestValidationError):
        first = exc.errors()[0]
        return error(422, "invalid_request", f"{'.'.join(map(str, first['loc']))}: {first['msg']}")

    app.include_router(router)
    return app


def multi_app(configs: list[Config], **kw) -> FastAPI:
    """One process, several categories: each category's API under /{category}/api/v1."""
    app = FastAPI(title="OnlyFinds")
    calls: dict[str, deque] = defaultdict(deque)  # one parse rate limit per client across all categories
    for cfg in configs:
        app.mount(f"/{cfg.category}", create_app(cfg, parse_calls=calls, **kw))
    return app


def serve_all() -> FastAPI:
    """Local factory for every category: `uvicorn onlyfinds.api.app:serve_all --factory` (reads .env).

    ONLYFINDS_CONFIGS lists the configs (comma-separated); default Video_Games and Electronics.
    """
    load_env_file()
    if os.environ.get("ONLYFINDS_BUNDLE"):  # names one bundle; every other category would fail verification
        raise SystemExit("ONLYFINDS_BUNDLE selects a single bundle: unset it, or use onlyfinds.api.app:serve")
    paths = os.environ.get("ONLYFINDS_CONFIGS", "configs/default.yaml,configs/electronics.yaml")
    return multi_app([load_config(p.strip()) for p in paths.split(",")])


def serve() -> FastAPI:
    """Local server factory that reads .env first: `uvicorn onlyfinds.api.app:serve --factory`.

    Docker Compose passes the environment directly and uses create_app.
    """
    load_env_file()
    return create_app()
