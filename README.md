# Survey Hub

Personal, local-first dashboard for managing legitimate online survey platforms: track surveys and
rewards, translate and explain questions, and keep a human in control of every answer and submission.

Full product spec: [`docs/SURVEY_HUB_MASTER_SPEC.md`](docs/SURVEY_HUB_MASTER_SPEC.md).

**Status:** see the roadmap in the spec. Done so far: foundation, dashboard, survey management,
AI assistant (translate, explain, classify, grounded drafting), My Profile, earnings tracker,
notifications, history, and a browser assistant with approval checkpoints
([`docs/BROWSER_ASSISTANT.md`](docs/BROWSER_ASSISTANT.md)), and a platform adapter framework
([`docs/PLATFORM_INTEGRATIONS.md`](docs/PLATFORM_INTEGRATIONS.md)). No platform has an automatic
integration: none publishes an API or permission for members' tools. Not yet: scheduler. See [`docs/API_SPECIFICATION.md`](docs/API_SPECIFICATION.md).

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

The backend runs `alembic upgrade head` on start. It seeds YouGov, Toluna and ySense in `manual`
mode (no integration is verified yet).

Ports are bound to `127.0.0.1` only. Postgres is not exposed to the host.

## Local development (without Docker for the apps)

Start only Postgres in Docker, publishing its port (uncomment `ports` under `db` in
`docker-compose.yml`), then:

```bash
# backend
cd backend
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python -m playwright install chromium               # for the browser assistant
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
pytest -q                                   # DB tests are skipped unless TEST_DATABASE_URL is set
TEST_DATABASE_URL=postgresql+psycopg://surveyhub:change_me@localhost:5432/surveyhub_test pytest -q
# ^ use a separate, empty database: tests migrate it and roll back after each test
# Browser engine tests launch Chromium against the local test site; skipped if none is installed.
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
    api/v1/            routes: health, platforms, surveys
    models/            SQLAlchemy models (Platform, Survey, SurveyEvent, status transitions)
    schemas/           Pydantic request/response models
    services/          use cases (survey create/update/status, duplicate checks, summary)
    repositories/      queries (filters, sorting, pagination, totals)
  migrations/          Alembic (0001 platforms + seed, 0002 surveys + survey_events)
  tests/
frontend/
  app/                 routes: /, /surveys, /surveys/new, /surveys/[id], /surveys/[id]/edit,
                       /platforms, plus placeholders for later sections
  components/          app shell, sidebar, states (loading/empty/error), ui primitives
  features/            dashboard, surveys, platforms
  lib/                 api client, formatters, useApi hook, nav config
  lib/mock/            SAMPLE data for dashboard cards whose feature isn't built yet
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

## Known limitations

- No authentication yet. Run it on your own machine only (ports are bound to localhost).
- Automation activity on the dashboard uses sample data (marked "Sample data") until the
  scheduler exists.
- Sorting by reward compares raw numbers across currencies and points.
- shadcn/ui primitives were written by hand to match the shadcn conventions in `components.json`;
  more can be added later with `npx shadcn@latest add <component>`.
