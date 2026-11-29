# OnlyFinds web

Next.js (app router) UI for the OnlyFinds API: `/feed`, `/preferences`, `/evaluation`, `/simulation`, `/about`.

- Live: `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm run dev` (API from the repo root via docker compose).
- Demo (static JSON in `public/demo/{category}/`, made by `python scripts/export_demo.py [--config ...]`): `NEXT_PUBLIC_DEMO=1 npm run build && npm start`.

No secrets live here; `NEXT_PUBLIC_*` values are public by design.
