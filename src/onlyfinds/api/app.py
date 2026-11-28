import logging

from fastapi import APIRouter, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from onlyfinds.config import Config, load_config
from onlyfinds.db import get_engine

log = logging.getLogger(__name__)


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


def create_app(config: Config | None = None, engine: Engine | None = None) -> FastAPI:
    config = config or load_config()  # invalid config aborts startup
    engine = engine or get_engine()
    router = APIRouter(prefix="/api/v1")

    @router.get("/health")
    def health():
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except SQLAlchemyError:
            log.exception("health: database check failed")
            return error(503, "db_unavailable", "database unreachable")
        return {"status": "ok", "category": config.category}

    app = FastAPI(title="OnlyFinds")
    app.include_router(router)
    return app
