# OnlyFinds

Multi-stage product recommender (retrieve, filter, rank, re-rank, feed, feedback) on Amazon Reviews 2023,
with optional natural-language preference parsing via Gemini. Offline-evaluated on a temporal split.

## Dev setup

```
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"   # Linux/macOS: .venv/bin/python
git config core.hooksPath scripts/hooks
pytest -q
```

Copy `.env.example` to `.env` and fill in values. Never commit `.env`.
