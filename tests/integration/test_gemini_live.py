"""Opt-in live check of the real Gemini call: GEMINI_API_KEY=... GEMINI_MODEL=... pytest -m slow -k live.

Reads only the process environment (never .env), so normal test runs make no network calls.
"""

import os

import pytest
from sqlalchemy import create_engine

from onlyfinds.preferences.gemini_client import GeminiParser

pytestmark = [pytest.mark.slow,
              pytest.mark.skipif(not (os.environ.get("GEMINI_API_KEY") and os.environ.get("GEMINI_MODEL")),
                                 reason="needs GEMINI_API_KEY and GEMINI_MODEL in the environment")]


def test_live_parse_returns_valid_spec(toy_cfg, tmp_path):
    r = GeminiParser(toy_cfg, create_engine(f"sqlite:///{tmp_path / 'live.db'}")).parse(
        "Wireless headset under $80, not Razer")
    assert r.status == "ok", r.detail
    assert r.spec.hard.max_price_usd == 80 and "razer" in [b.lower() for b in r.spec.hard.brands_exclude]
