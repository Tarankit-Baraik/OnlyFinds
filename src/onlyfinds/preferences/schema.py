"""PreferenceSpec (handbook section 3). Strict models validate server-side; lax twins go to Gemini's response_schema
(handbook fallback: no additionalProperties:false, which the SDK may reject); every reply is re-validated
against the strict models. Not yet verified against the live API (needs GEMINI_API_KEY).
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1"
STATUSES = ("ok", "invalid_input", "schema_invalid", "blocked", "quota_exhausted", "upstream_error", "timeout",
            "disabled")


class Aspect(StrEnum):
    battery_life = "battery_life"
    microphone_quality = "microphone_quality"
    sound_quality = "sound_quality"
    noise_cancellation = "noise_cancellation"
    comfort = "comfort"
    durability = "durability"
    wireless = "wireless"
    portability = "portability"
    ease_of_use = "ease_of_use"
    value = "value"


def _models(strict: bool):
    cfg = ConfigDict(extra="forbid") if strict else ConfigDict()
    short = Annotated[str, Field(max_length=60)]

    class Hard(BaseModel):
        model_config = cfg
        max_price_usd: Annotated[float, Field(ge=0, le=1e5)] | None = None
        min_avg_rating: Annotated[float, Field(ge=1, le=5)] | None = None
        brands_include: Annotated[list[short], Field(max_length=5)] = []
        brands_exclude: Annotated[list[short], Field(max_length=5)] = []

    class Attribute(BaseModel):
        model_config = cfg
        aspect: Aspect
        importance: Literal["low", "medium", "high"]

    class PreferenceSpec(BaseModel):
        model_config = cfg
        schema_version: Literal["1"] = "1"
        intent_categories: Annotated[list[short], Field(max_length=3)] = []
        hard: Hard = Hard()
        price_preference: Literal["low", "mid", "high", "unspecified"] = "unspecified"
        desired_attributes: Annotated[list[Attribute], Field(max_length=6)] = []
        use_cases: Annotated[list[short], Field(max_length=5)] = []
        negations: Annotated[list[short], Field(max_length=5)] = []
        retrieval_text: Annotated[str, Field(max_length=200)] = ""
        ambiguities: Annotated[list[Annotated[str, Field(max_length=120)]], Field(max_length=3)] = []
        confidence: Annotated[float, Field(ge=0, le=1)] = 0.0

    return PreferenceSpec


PreferenceSpec = _models(strict=True)
GeminiSpec = _models(strict=False)


@dataclass
class ParseResult:
    status: str
    spec: PreferenceSpec | None = None
    detail: str = ""
    cached: bool = False
    latency_ms: float | None = None
