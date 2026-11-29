# Threat model (one page)

**Assets:** Gemini API key; Postgres session/event data; artifact bundle integrity; availability of the API.

| Threat | Mitigation |
|---|---|
| Prompt injection in preference text changes behaviour or permissions | Text is sanitized (control/zero-width chars, `<user_text>` delimiters removed, length cap) and wrapped as data; system prompt says it is data; no tools/function calling; reply must pass a strict schema (`extra=forbid`); the spec can only filter and boost, never grant access. Tests: `tests/security/test_preferences.py`. The prompt (v2) also tells the model to ignore text that sets fields directly; live eval: 15/15 injection cases resisted (v1 without that rule: 12/15). Any value that still slips through changes only the requester's own feed. |
| API key exposure | Key read only from server env; never logged, returned or placed in `NEXT_PUBLIC_*`; `.env` gitignored; tests assert it never appears in logs or results. |
| Quota exhaustion / cost abuse via parse endpoint | Per-IP rate limit (10/min; behind a reverse proxy run uvicorn with `--proxy-headers` or all clients share one limit), daily call budget, response cache keyed by normalized text, bounded retries with backoff. |
| Tampered or mismatched model bundle | sha256 manifest plus schema/feature/config checks at startup; any mismatch aborts. |
| Malformed or oversized requests | Pydantic models with `extra=forbid` and length/range limits; 16 KB body cap; consistent error bodies without stack traces. |
| Re-identification of reviewers | API accepts anonymized persona ids only; raw reviewer ids never leave the bundle; demo JSON holds persona ids and public catalog data only. |
| XSS through product titles | Web app renders text nodes only (React escaping); no raw HTML injection. |
| Pickle deserialization of the ranker | Loaded only from the verified bundle written by our own pipeline. |
| SQL injection | SQLAlchemy ORM for app data; DuckDB paths come from config, not requests. |
| AI attribution in history | commit-msg hook and CI `check_commits.sh` reject AI co-author trailers. |

Out of scope: authentication/authorization of end users (demo has none), DDoS beyond simple rate limits, TLS
termination (deploy behind a proxy).
