# Survey Hub

Personal, local-first dashboard for managing legitimate online survey platforms: track surveys and
rewards, translate and explain questions, and keep a human in control of every answer and submission.

Full product spec: [`docs/SURVEY_HUB_MASTER_SPEC.md`](docs/SURVEY_HUB_MASTER_SPEC.md).
To just use the app, see [Download](#download).

**Status:** see the roadmap in the spec. Done so far: foundation, dashboard, survey management,
AI assistant (translate, explain, classify, grounded drafting), My Profile, earnings tracker,
notifications, history, and a browser assistant with approval checkpoints
([`docs/BROWSER_ASSISTANT.md`](docs/BROWSER_ASSISTANT.md)), and a platform adapter framework
([`docs/PLATFORM_INTEGRATIONS.md`](docs/PLATFORM_INTEGRATIONS.md)). No platform has an automatic
integration: none publishes an API or permission for members' tools. Workflow scheduler and
Automation Center: [`docs/AUTOMATION.md`](docs/AUTOMATION.md). See [`docs/API_SPECIFICATION.md`](docs/API_SPECIFICATION.md).

## Download

**[Download survey-hub.zip](https://github.com/automated-survey/automated-servey/releases/latest/download/survey-hub.zip)**
(latest release; all versions are on the [Releases page](https://github.com/automated-survey/automated-servey/releases)).

The zip holds the whole app and a start script for each system. It runs on your own computer
with Docker, and nothing is sent anywhere except the AI requests you make with your own key.

**You need** [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows, macOS)
or Docker Engine with Compose (Linux), running, and a few GB of free disk space.

**Files in the zip**

| File | What it does |
|---|---|
| `start-windows.bat` | Windows: double-click to start. Opens http://localhost:3000 when ready. |
| `start-mac.command` | macOS: double-click to start. The first time, right-click it and choose Open, because it is not signed. |
| `start-linux.sh` | Linux: run `./start-linux.sh` in a terminal. |
| `stop-windows.bat`, `stop-mac.command`, `stop-linux.sh` | Stop the app. Your data is kept. |
| `.env.example` | Settings template. The first start copies it to `.env` with new random passwords. |
| `docs/` | Guides: security, browser assistant, automation, QA report. |

**Steps**

1. Download the zip and unzip it anywhere (for example your Documents folder).
2. Start Docker Desktop and wait until it says it is running.
3. Double-click the start file for your system. The first start builds the app and takes
   several minutes; later starts take seconds.
4. Your browser opens Survey Hub at http://localhost:3000.
5. Optional: to use translation and the AI assistant, put your Anthropic API key in `.env`
   (`ANTHROPIC_API_KEY=...`) and run the start file again.

To update, download the new zip, unzip it over the old folder (keep your `.env`), and start
again. Your data lives in a Docker volume, so it survives updates. Back it up first with
`python scripts/backup.py backup` (see [Backup and restore](#backup-and-restore)).

**For maintainers:** a release is made by pushing a version tag (`git tag v1.0.0 && git push
origin v1.0.0`) or by running the `release` workflow from the Actions tab. The workflow builds
`survey-hub.zip` with `git archive` and attaches it to the release.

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
    main.py            FastAPI app factory, middleware (token, security headers, hosts, CORS)
    core/              settings, JSON logging (secret redaction), DB session, security middleware
    api/v1/            routes: health, platforms, surveys, profile, assistant, earnings,
                       notifications, browser, integrations, automation, settings, privacy
    models/            SQLAlchemy models
    schemas/           Pydantic request/response models
    services/          use cases (surveys, earnings, adapters, automation, privacy)
    repositories/      survey queries (filters, sorting, pagination, totals)
    ai/                Claude client, prompts, guards (AI assistant)
    browser/           Playwright engine: policy, detector, inspector, autofill plan, runner
    adapters/          platform adapters and the integration registry
    automation/        workflows, job runner, scheduler
  migrations/          Alembic 0001-0008
  testsite/            local pages the browser tests run against
  tests/
frontend/
  app/                 one folder per route (/, surveys, platforms, profile, assistant, earnings,
                       history, browser, automation, settings)
  components/          app shell, sidebar, states (loading/empty/error), ui primitives
  features/            one folder per section
  lib/                 api client, formatters, useApi hook, nav config
  tests/
scripts/               setup scripts, backup.py
docs/                  spec, architecture, API, security and QA notes
```

## Rules this project follows

These come from the spec and apply to every phase:

- The user writes and submits every answer. No automatic submissions, no AI-invented personal
  answers, no automated eligibility declarations.
- No fake identities, multiple accounts, CAPTCHA or anti-bot bypass, or scraping without permission.
- Missing data is shown as missing, never as zero. Estimated rewards are never shown as confirmed.
- Secrets stay in `.env` (git-ignored) and are redacted from logs.

## Backup and restore

Backups use `pg_dump`/`pg_restore` (install the PostgreSQL client tools, same major version as
the server). The script reads `DATABASE_URL` from the environment or `.env`.

```bash
python scripts/backup.py backup                          # writes backups/surveyhub-<time>.dump + .sha256
python scripts/backup.py verify backups/<file>.dump      # checks the checksum and the archive
python scripts/backup.py restore backups/<file>.dump --yes
```

Restore replaces the current data in one transaction. Stop the backend first and run
`alembic upgrade head` afterwards if the backup came from an older version. Backups hold your
profile facts and earnings, are written with owner-only permissions, and `backups/` is
git-ignored. Keep copies somewhere private.

Without local client tools, use the database container:

```bash
docker compose exec -T db pg_dump -U surveyhub -Fc surveyhub > backups/surveyhub.dump
docker compose exec -T db pg_restore -U surveyhub -d surveyhub --clean --if-exists < backups/surveyhub.dump
```

Settings in the app also lets you export everything as JSON, delete data by category, and
clean up old logs. See `docs/SECURITY.md`.

## Known limitations

See `docs/QA_REPORT.md` for the full list. The main ones:

- Built for one person on one machine. Ports are bound to localhost. If anything else can reach
  the backend, set `API_TOKEN`.
- No real survey platform has an automated integration. YouGov, Toluna and ySense stay manual or
  user-assisted, because no member API or written automation permission was found.
- The AI assistant was tested against a fake client only. It needs your own Anthropic API key.
- Sorting by reward compares raw numbers across currencies and points.
