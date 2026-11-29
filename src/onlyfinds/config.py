"""Load and validate configs/default.yaml. Unknown keys or bad values raise at load time."""

import hashlib
import os
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

DEFAULT_PATH = Path("configs/default.yaml")
SEED = 42

Frac = Annotated[float, Field(ge=0, le=1)]
PosInt = Annotated[int, Field(gt=0)]
NonNegInt = Annotated[int, Field(ge=0)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Quotas(Strict):
    knn: NonNegInt
    mf: NonNegInt
    tt: NonNegInt
    pop: NonNegInt
    sem: NonNegInt


class Rerank(Strict):
    lambda_: Frac = Field(alias="lambda")
    cat_cap: PosInt
    brand_cap: PosInt
    novelty_w: Annotated[float, Field(ge=0)]
    dup_cos: Frac


class PriceBand(Strict):
    low: tuple[Frac, Frac]
    mid: tuple[Frac, Frac]
    high: tuple[Frac, Frac]

    @field_validator("low", "mid", "high")
    @classmethod
    def _ordered(cls, v: tuple[float, float]) -> tuple[float, float]:
        if v[0] >= v[1]:
            raise ValueError(f"band lower bound must be < upper bound, got {list(v)}")
        return v


class Gemini(Strict):
    timeout_s: Annotated[float, Field(gt=0)]
    max_attempts: PosInt
    max_chars: PosInt


class Config(Strict):
    category: Annotated[str, Field(min_length=1)]
    source: Literal["raw", "5core"] = "raw"  # 5core: UCSD benchmark ratings CSV + streamed meta
    start_date: date
    user_sample_pct: Annotated[float, Field(gt=0, le=100)]
    window_quantiles: tuple[float, float, float]
    min_user_train: PosInt
    min_item_w0: PosInt
    N_candidates: PosInt
    quotas: Quotas
    K_eval: Annotated[list[PosInt], Field(min_length=1)]
    K_feed: PosInt
    bootstrap: PosInt
    ranker_max_queries: PosInt
    hist_len: PosInt
    rerank: Rerank
    price_band: PriceBand
    pref_blend_w: Annotated[float, Field(ge=0)]
    gemini: Gemini

    @field_validator("window_quantiles")
    @classmethod
    def _increasing(cls, v: tuple[float, float, float]) -> tuple[float, float, float]:
        if not (0 < v[0] < v[1] < v[2] < 1):
            raise ValueError(f"must be strictly increasing within (0, 1), got {list(v)}")
        return v


def load_config(path: str | Path = DEFAULT_PATH) -> Config:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: top level must be a mapping")
    return Config.model_validate(raw)


def config_hash(cfg: Config) -> str:
    return hashlib.sha256(cfg.model_dump_json(by_alias=True).encode()).hexdigest()[:16]


def load_env_file(path: str | Path = ".env") -> None:
    """Copy KEY=VALUE lines from a local .env into os.environ; variables already set win. Values are never logged.

    Called only by entry points (scripts, the local server factory), never by library code, so tests cannot pick
    up a real key from the developer's .env.
    """
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
