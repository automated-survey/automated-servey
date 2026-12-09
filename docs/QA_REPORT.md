# QA report (Prompt 08)

Date: 2026-12-09. Covers phases 1-8 (PRs #1-#8). Everything below was run in a Linux sandbox
against PostgreSQL 16 and Chromium 1243 (Playwright 1.65). Nothing was tested against a real
survey platform or the real Anthropic API.

## 1. Completed features

| Area | What works |
|---|---|
| Dashboard | Survey counts by status, pending and confirmed rewards, earnings chart, recent notifications, recent workflow runs, system health. |
| Surveys | Create, edit, delete, filters, sorting, pagination, duplicate detection, status rules with full history. |
| Platforms | Registry (YouGov, Toluna, ySense), integration mode with research notes, connection check, survey discovery where the adapter supports it. |
| My Profile | Facts you enter and confirm, per-fact AI sharing, a global AI sharing switch (off by default). |
| AI assistant | Translate, explain, classify, and help word your own answer. Uses only shared facts; never answers eligibility or declarations. |
| Earnings | Rewards linked to completed or rejected surveys, pending/confirmed/reversed, transactions, totals per currency, monthly chart. |
| Notifications and history | Status changes, rewards, browser handovers and workflow results; a combined timeline. |
| Browser Assistant | Opens allowlisted pages in an isolated Chromium context, classifies the page, stops at CAPTCHA/login/restricted pages, proposes autofill from shared facts, asks your approval for each field, never submits. Hands over to you; you finish and submit. |
| Adapters | Manual and user-assisted adapters for all three platforms; a fixture adapter used only in tests. Automatic modes stay locked unless verified adapter code exists. |
| Automation Center | Four workflows per platform (all created paused), schedule, run now, pause, resume, stop, retries with backoff, timeouts, logs, recovery after restart. |
| Security and privacy | Optional access token, Host allowlist, security headers, restricted CORS, log redaction, settings overview without secrets, JSON export, scoped deletion with typed confirmation, daily retention purge. |
| Backup | `scripts/backup.py` backup / verify / restore with checksums and owner-only files. |

### MVP checklist (spec section 11)

- [x] Dashboard and basic statistics.
- [x] Platform registry.
- [x] Survey CRUD and history.
- [x] Earnings tracking.
- [x] AI translation and question explanation (tested with a fake client only).
- [x] Playwright browser session management.
- [x] Workflow discovery from permitted sources (fixture source in tests; no real platform permits it).
- [x] Notifications.
- [x] Human approval checkpoints.
- [x] Local Docker deployment (`docker compose config` validates; images were built in earlier phases).
- [x] Backup and restore (round trip into a fresh database checked: same row counts, same migration revision; a tampered file is refused).
- [x] Automated tests.

## 2. Known bugs and gaps

- Sorting surveys by reward compares raw numbers across currencies and points.
- `SECRET_KEY` and `ENCRYPTION_KEY` are read but not used by any feature yet. Nothing is
  encrypted inside the database; use disk encryption on the machine that holds it.
- The access token is kept in the browser's localStorage. Any script running on the frontend's
  origin could read it. The app loads no third-party scripts, so this is acceptable for local use
  only.
- When the scheduler is off, retention runs only when you press the clean-up button.
- The Browser Assistant's page detector works from page text and form structure. Unusual pages
  may be classified as "unknown"; it then does nothing and hands over to you.
- Running the full Docker stack end to end (all containers together) was not repeated in this
  phase.

## 3. Security review

| Topic | Finding |
|---|---|
| Authentication and authorization | Single user, no accounts. Ports bound to localhost. Optional bearer token (`API_TOKEN`), compared in constant time, on every route except health and docs. No roles needed. |
| Session management | No server sessions or cookies. The token is sent as a header, so cross-site requests cannot carry it. |
| API key storage | Anthropic key only in `.env`, git-ignored, `repr=False`, redacted from logs, never returned by the API. |
| Database access | SQLAlchemy with bound parameters only; one DB user; Docker Compose does not publish the Postgres port. |
| Input validation | Pydantic schemas on every request body and query (lengths, ranges, enums). Status changes go through the transition table. |
| Browser session isolation | One fresh browser context per run, no saved storage state, closed at the end. Allowlist checked on every navigation and redirect hop. Form posts and off-list navigations are blocked while the engine is in control. |
| Secret management | `.env` only. Settings endpoint reports whether secrets are set. Startup warning when `SECRET_KEY` is the default outside development. |
| Personal information | AI sharing off by default and per fact. AI usage records keep no text. Export, scoped deletion and retention are in Settings. |
| Logging and retention | JSON logs with redaction of DB passwords, API keys and bearer tokens. Retention default 90 days for logs, AI records, read notifications and finished runs. |
| Backup and recovery | Checksummed `pg_dump` archives, owner-only permissions, restore in one transaction. |
| Web protections | Host allowlist (DNS rebinding), CORS restricted to the frontend origin and needed methods, `X-Frame-Options`, `nosniff`, `no-referrer`, `no-store` on API responses. |
| Dependencies | `npm audit --omit=dev`: 0 vulnerabilities. |

No open high-severity issues. The medium ones are the unused encryption key and the token in
localStorage, both listed above.

## 4. Performance

Measured on the sandbox with a small data set (6 surveys):

- API responses: 3-8 ms (`/health`, `/surveys`, `/surveys/summary`, `/earnings/summary`,
  `/settings`, `/privacy/summary`, `/automation/jobs`).
- Frontend production build: 16 routes, 1.2 MB of static assets.
- Full backend test suite: about 25 s, including real Chromium runs.

Not measured: behaviour with thousands of surveys. Survey lists are paginated and indexed, but
the earnings chart and summaries aggregate in one query each, which should be checked at scale.
Each browser session uses a full Chromium process; `BROWSER_MAX_SESSIONS` (default 2) caps it.

## 5. Test results

| Check | Result |
|---|---|
| Backend `ruff check` and `ruff format --check` | Pass |
| Backend `mypy` (strict, app and tests) | Pass, 100 files |
| Backend `pytest` with test DB and `REQUIRE_BROWSER=1` | 194 passed, 0 skipped |
| `alembic check` | No pending changes (revision 0007) |
| Frontend `eslint`, `tsc --noEmit`, `prettier --check` | Pass |
| Frontend `vitest` | 53 passed in 13 files |
| Frontend `next build` | Pass |
| End-to-end smoke (Playwright, every route against the running stack) | 11 routes load, no console errors. The only alert is the expected "AI is not set up" on /assistant. |
| Integration tests | Browser engine against the local test site (survey, CAPTCHA, login, consent, auto-submit, redirect, slow pages); adapter flows; scheduler with real DB locking; backup round trip. |

## 6. Missing integrations

- **YouGov, Toluna, ySense**: no public member API and no written permission for automated
  access was found (research dated 2026-12-09, sources in the Platforms page). They stay manual
  or user-assisted. No real integration is claimed.
- **Anthropic API**: the code uses the official SDK, but it was only tested with a fake client.
  Add your key and try one translation before relying on it.
- **Survey discovery**: only the test fixture adapter can discover surveys. Real discovery needs
  a platform that offers an API or written permission.

## 7. Recommended improvements

1. Try the AI assistant once with your own key and report anything odd.
2. Set `API_TOKEN` and a real `SECRET_KEY` if the app runs anywhere but your laptop.
3. Use `ENCRYPTION_KEY` to encrypt profile fact values at rest, or remove the setting.
4. Convert rewards to one currency (or keep points separate) so sorting by reward is meaningful.
5. Add a scheduled backup job to the Automation Center.
6. Load-test lists and summaries with a few thousand surveys.
7. If a platform ever publishes a member API, add an adapter behind the existing registry and
   verify it against their test environment before enabling it.
