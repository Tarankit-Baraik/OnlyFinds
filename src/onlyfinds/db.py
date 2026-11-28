import os

from sqlalchemy import Engine, create_engine


def get_engine(url: str | None = None) -> Engine:
    return create_engine(url or os.environ.get("DATABASE_URL", "sqlite:///onlyfinds.db"), pool_pre_ping=True)
