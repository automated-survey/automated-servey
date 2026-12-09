# API (v1)

Base URL: `http://localhost:8000/api/v1`. Interactive docs at `/docs`.
Errors are `{"detail": "..."}` (or a list of field errors for 422).

## Health
| Method | Path | Notes |
|---|---|---|
| GET | `/health` | 200 `ok`, or 503 `degraded` naming the failing component |

## Platforms
| Method | Path | Notes |
|---|---|---|
| GET | `/platforms` | All platforms, by name. All are `manual` until an integration is verified. |

## Surveys
| Method | Path | Notes |
|---|---|---|
| GET | `/surveys` | List. Query: `q`, `platform_id` (repeatable), `status` (repeatable), `min_reward`, `max_duration`, `sort` (`discovered_at`, `estimated_reward`, `estimated_duration_minutes`, `reward_per_minute`, `expires_at`, `title`, `updated_at`), `order` (`asc`/`desc`), `page`, `page_size` (≤100). Missing values sort last. |
| GET | `/surveys/best` | Open surveys (discovered or available, not expired) with a reward and a duration, ranked by reward per estimated minute. `limit` ≤ 50, default 5. Rates are in each survey's own currency. |
| GET | `/surveys/summary` | Counts by status, platform count, estimated reward totals per currency (open and completed). Estimates only. |
| POST | `/surveys` | Create. 409 on duplicate, 422 on bad input or unknown platform. Records the first history event. |
| GET | `/surveys/{id}` | One survey, with `allowed_next_statuses`. |
| PATCH | `/surveys/{id}` | Partial update. Cannot change `status` or `platform_id`. |
| POST | `/surveys/{id}/status` | `{status, note?}`. 409 if the transition is not allowed. Appends a history event. |
| GET | `/surveys/{id}/events` | Status history, oldest first. |
| GET | `/surveys/events/recent` | Latest status changes across all surveys, with survey title and platform. Query: `limit` (≤200). Used by History. |
| DELETE | `/surveys/{id}` | 204. Deletes its history too. |

### Rules
- `estimated_reward` needs `reward_currency`. Rewards are ≥ 0 with 2 decimals. Unknown values stay `null`, never 0.
- Duplicates: same `external_id` on the same platform, or same `survey_url` on the same platform. The database also enforces unique `(platform_id, external_id)`.
- `expires_at` must include a timezone. All timestamps are stored in UTC.

### Status transitions
```
discovered  → available, in_progress, unavailable, expired
available   → in_progress, unavailable, expired
in_progress → awaiting_user_review, completed, rejected, unavailable
awaiting_user_review → in_progress, completed, rejected
completed   → rejected        (platform reversed it)
unavailable → available
rejected, expired → (final)
```

## Profile
| Method | Path | Notes |
|---|---|---|
| GET/PATCH | `/profile/settings` | `ai_profile_sharing` (master switch, default off), `preferred_language` |
| GET | `/profile/facts` | Optional `category` filter |
| POST | `/profile/facts` | `{category, label, value, share_with_ai=false, is_sensitive=false}` |
| PATCH | `/profile/facts/{id}` | Changing `value` refreshes `last_confirmed_at` |
| POST | `/profile/facts/{id}/confirm` | Mark as still true today |
| DELETE | `/profile/facts/{id}` | Hard delete |

## Assistant
See [AI_INTEGRATION.md](AI_INTEGRATION.md).

## Earnings
| Method | Path | Notes |
|---|---|---|
| GET | `/earnings` | List. Query: `survey_id`, `platform_id`, `status`. |
| POST | `/earnings` | `{platform_id, survey_id?, amount, currency, status?, note?}`. One reward per survey (409). Only completed (or later rejected) surveys can get one (422 otherwise). |
| PATCH | `/earnings/{id}` | Edit amount, currency, note. |
| POST | `/earnings/{id}/confirm` | pending → confirmed. Adds a `reward_updated` notification. |
| POST | `/earnings/{id}/reverse` | pending/confirmed → reversed. Reversed is final (409 after). |
| DELETE | `/earnings/{id}` | 204. |
| GET | `/earnings/summary` | Per currency: pending, confirmed, reversed, paid_out, adjustments, balance, hours on confirmed surveys, per-hour rate (null when no time recorded); plus a monthly series. Currencies are never added together. |
| GET/POST | `/transactions` | Redemptions, withdrawals, adjustments. |
| PATCH/DELETE | `/transactions/{id}` | Change status or delete. |

## Notifications
| Method | Path | Notes |
|---|---|---|
| GET | `/notifications` | Newest first. Query: `unread` (bool), `limit` (≤200). |
| GET | `/notifications/unread-count` | `{unread}`. |
| POST | `/notifications/{id}/read` | Mark one read. |
| POST | `/notifications/read-all` | Mark all read. |

Status changes create notifications: awaiting review → `approval_required`, completed → `record_reward`, expired/unavailable → `survey_unavailable`.

## Browser assistant
See [BROWSER_ASSISTANT.md](BROWSER_ASSISTANT.md) for the safeguards.

| Method | Path | Notes |
|---|---|---|
| GET | `/browser/status` | enabled, headless, allowed hosts, session limit, active runs. |
| GET | `/browser/check-url?url=` | `{allowed, reason}` from the URL policy. |
| GET | `/browser/runs` | Newest first. `limit` ≤ 200. |
| POST | `/browser/runs` | `{url, survey_id?}`. 422 if off the allowlist, 409 at the session limit, 503 if disabled. Starts the run on a worker thread. |
| GET | `/browser/runs/{id}` | Run with its activity log and approval requests. |
| POST | `/browser/runs/{id}/cancel` | Queued runs stop at once; running runs stop at the next check. 409 if finished. |
| DELETE | `/browser/runs/{id}` | Only finished runs (409 otherwise). |
| GET | `/browser/approvals` | Pending approval requests. |
| POST | `/browser/approvals/{id}/approve` · `/reject` | 409 if already decided or expired. Approve takes an optional `{selectors: [...]}` for autofill: only those fields are filled (422 for a field that was not proposed or on a non-autofill request). |
| POST | `/browser/runs/{id}/translate` | Vietnamese translation and short explanation of every question the run captured. One AI call, then kept with the run. 422 without questions, 503 without an API key. |

## Platform integrations
See [PLATFORM_INTEGRATIONS.md](PLATFORM_INTEGRATIONS.md).

| Method | Path | Notes |
|---|---|---|
| PATCH | `/platforms/{id}` | `{integration_mode?, is_enabled?, notes?}`. `official_api`/`authorized_web` only with verified adapter code (422). |
| GET | `/platforms/{id}/integration` | Adapter, mode, capabilities, last connection check, documented research. |
| POST | `/platforms/{id}/validate` | Runs the adapter's connection check and stores the result. |
| POST | `/platforms/{id}/discover` | `{found, created, duplicates, unavailable}`. 422 when the adapter cannot discover, 409 if the platform is disabled. |
| POST | `/browser/runs/{id}/import` | `{platform_id}`. Saves the run's captured page metadata as a survey. The platform must be user-assisted (422); duplicates give 409. |

## Automation
See [AUTOMATION.md](AUTOMATION.md).

| Method | Path | Notes |
|---|---|---|
| GET | `/automation/status` | Scheduler enabled/running, tick, active jobs, running runs. |
| GET | `/automation/jobs` | All jobs (created paused per platform and workflow), with last/next run, running run, and whether the adapter supports the workflow. |
| PATCH | `/automation/jobs/{id}` | `interval_minutes` (5–10080), `timeout_seconds` (5–3600), `max_retries` (0–5). |
| POST | `/automation/jobs/{id}/resume` · `/pause` | Resume schedules it for the next tick. Pause clears `next_run_at`. |
| POST | `/automation/jobs/{id}/run` | Run now. 409 if already running. |
| GET | `/automation/runs` | `job_id?`, `limit` ≤ 200. Newest first. |
| GET | `/automation/runs/{id}` | Run with its log. |
| POST | `/automation/runs/{id}/stop` | Asks a running run to stop at its next check. 409 if not running. |

## Settings and privacy
See [SECURITY.md](SECURITY.md).

| Method | Path | Notes |
|---|---|---|
| GET | `/settings` | App, security, AI, browser and scheduler status, retention days, DB revision. Says whether secrets are set; never returns them. |
| GET | `/privacy/summary` | Row counts per kind of stored data. |
| GET | `/privacy/export` | Everything as one JSON file (`survey-hub-export/1`), sent as an attachment. |
| POST | `/privacy/delete` | `{scope, confirm: "DELETE"}`. Scopes: `profile`, `ai_history`, `browser_history`, `automation_history`, `notifications`, `surveys`, `earnings`, `all`. Returns removed counts. 422 without the confirmation, 409 while browser runs or workflow runs are open. |
| POST | `/privacy/purge` | Applies the retention limit now. Returns removed counts. |

## Access token
When the backend runs with `API_TOKEN` set, every route except `/health` and the OpenAPI docs
needs `Authorization: Bearer <token>`; without it the answer is 401. Requests with a `Host`
header outside `ALLOWED_HOSTS` get 400.
