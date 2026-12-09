# System architecture (Phase 1)

```text
Browser ──> Next.js (3000) ──fetch──> FastAPI (8000) ──SQLAlchemy──> PostgreSQL
```

- **Frontend** renders a static app shell. The only live call is `GET /api/v1/health` from the
  System status card (client-side, CORS allowed for `FRONTEND_URL`).
- **Backend** is a modular monolith: `api` (HTTP), `schemas` (Pydantic), `services` (use cases),
  `repositories` (DB access), `models` (ORM), `core` (settings, logging, DB).
- **Health** returns `200 ok` when the DB answers `SELECT 1`, otherwise `503 degraded` with the
  failing component named. Error details are not leaked.
- **Logging** is JSON to stdout. Database passwords, `sk-ant-…` keys and `password=/token=/secret=/api_key=`
  values are redacted.
- **Migrations** are the source of truth for schema. `alembic check` in CI fails if models drift.

Later phases add: survey + earnings modules (2), AI assistant behind the backend (3), an isolated
Playwright worker process (4), platform adapters with declared capabilities (5).
