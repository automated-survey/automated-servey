# Survey Hub

Personal, local-first dashboard for managing legitimate online survey platforms: track surveys and
rewards, translate and explain questions, and keep a human in control of every answer and submission.

Full product spec: [`docs/SURVEY_HUB_MASTER_SPEC.md`](docs/SURVEY_HUB_MASTER_SPEC.md).

**Status:** Phase 1 (foundation). App shell, API, database, migrations, health checks and tests.
No platform integrations, AI or browser automation yet.

## Stack

| Part | Tech |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript strict, Tailwind CSS 4, shadcn/ui conventions |
| Backend | Python 3.12+, FastAPI, Pydantic Settings, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 16 |
| Tests | Pytest, Vitest + Testing Library |
| Runtime | Docker Compose |

## Quick start (Docker)

```bash
cp .env.example .env        # edit passwords if you like
docker compose up -d --build
```

- Dashboard: http://localhost:3000
- API: http://localhost:8000 · health: http://localhost:8000/api/v1/health
- API docs: http://localhost:8000/docs

The backend runs `alembic upgrade head` on start, which creates the `platforms` table and seeds
YouGov, Toluna and ySense in `manual` mode (no integration is verified yet).

Ports are bound to `127.0.0.1` only. Postgres is not exposed to the host.

## Local development (without Docker for the apps)

Start only Postgres in Docker, publishing its port (uncomment `ports` under `db` in
`docker-compose.yml`), then:

```bash
# backend
cd backend
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql+psycopg://surveyhub:change_me@localhost:5432/surveyhub
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# frontend (new terminal)
cd frontend
npm install
npm run dev
```

Or run `scripts/setup.sh` (macOS/Linux) / `scripts\setup.bat` (Windows) to install both.

## Checks

```bash
# backend
cd backend
ruff check . && ruff format --check .
mypy app
pytest -q                                   # DB test is skipped unless TEST_DATABASE_URL is set
TEST_DATABASE_URL=$DATABASE_URL pytest -q   # include the Postgres integration test
alembic check                               # models and migrations in sync

# frontend
cd frontend
npm run lint && npm run typecheck && npm run format:check && npm test && npm run build
```

CI runs the same checks in `.github/workflows/`.

## Layout

```text
backend/
  app/
    main.py            FastAPI app factory, CORS, router
    core/              settings, structured JSON logging (with secret redaction), DB session
    api/v1/            routes (GET /api/v1/health)
    models/            SQLAlchemy models (Platform)
    schemas/           Pydantic response models
    services/ repositories/   empty, filled from Phase 2
  migrations/          Alembic (0001: platforms + seed)
  tests/
frontend/
  app/                 routes: / plus placeholder pages for every sidebar section
  components/          app shell, sidebar, page header, ui primitives (card, badge, button)
  features/dashboard/  stat cards, live system status, roadmap
  lib/                 api client, nav config, cn()
  tests/
docs/                  spec and architecture notes
```

## Rules this project follows

These come from the spec and apply to every phase:

- The user writes and submits every answer. No automatic submissions, no AI-invented personal
  answers, no automated eligibility declarations.
- No fake identities, multiple accounts, CAPTCHA or anti-bot bypass, or scraping without permission.
- Missing data is shown as missing, never as zero. Estimated rewards are never shown as confirmed.
- Secrets stay in `.env` (git-ignored) and are redacted from logs.

## Known limitations (Phase 1)

- No authentication yet. Run it on your own machine only (ports are bound to localhost).
- Dashboard numbers other than the platform count show "No data yet" until Phase 2.
- shadcn/ui primitives were written by hand to match the shadcn conventions in `components.json`;
  more can be added later with `npx shadcn@latest add <component>`.
