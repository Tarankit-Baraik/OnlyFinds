# PROGRESS

Current: P0 done (gate passed 2026-11-29). Next: P1 data pipeline.

## Done
- P0 T0.1 pyproject, ruff, pytest (`slow` marker), `onlyfinds.config` (pydantic, extra=forbid)
- P0 T0.2 commit-msg hook, `scripts/check_commits.sh`, .gitignore, .gitattributes (LF), .env.example, README stub
- P0 T0.3 `GET /api/v1/health` (config + DB), Dockerfile, docker-compose.yml (api + postgres 16)
- P0 T0.4 `tests/fixtures/make_toy.py` (raw jsonl.gz, 200 users, 300 items, 2788 reviews), CI workflow

## Decisions
- Project/package name `onlyfinds` (handbook says pulserank): `src/onlyfinds/`.
- Handbook copied to repo root as PULSERANK_BUILD.md, excluded locally via .git/info/exclude (not pushed).
- App started via factory: `uvicorn onlyfinds.api.app:create_app --factory`.
- DATABASE_URL default when unset: `sqlite:///onlyfinds.db`.
- Toy categories: `categories` = [Toy, Cat{c}, Cat{c} Sub{s}]; 6 top, 18 leaf values. Partner items (i, i^1).
- CI check_commits runs over full history (`HEAD`, fetch-depth 0).

## Last gate (P0)
- `pytest -q`: 15 passed. Bad config raises ValidationError naming field.
- Hook rejected a live commit with a Claude co-author line (exit 1).
- `docker compose up --build --wait`: `/api/v1/health` 200 against Postgres.

## Blockers / unverified
- Pushed to origin/main; CI run 46189839709 green. Warning: checkout@v4/setup-python@v5 target deprecated Node 20.
