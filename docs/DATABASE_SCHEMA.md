# Database schema

Managed by Alembic (`backend/migrations`). `alembic check` in CI fails if models and migrations drift.

| Table | Migration | Purpose |
|---|---|---|
| `platforms` | 0001 | Platform registry. `integration_mode` ∈ official_api, authorized_web, user_assisted, manual. Seeded: YouGov, Toluna, ySense (manual). |
| `surveys` | 0002 | One row per survey. Unique `(platform_id, external_id)`. Checks: valid status/source, reward ≥ 0, reward needs currency, duration > 0. Indexed on platform, status, discovered_at. `metadata` is JSONB. |
| `survey_events` | 0002 | Append-only status history: `from_status`, `to_status`, `note`, `actor`, `created_at`. Cascades on survey delete. |

| `profile_settings` | 0003 | Single row (id=1): `ai_profile_sharing` (default false), `preferred_language`. |
| `profile_facts` | 0003 | User-stated facts: category, label, value, `share_with_ai`, `is_sensitive`, `is_active`, source, `last_confirmed_at`. |
| `ai_interactions` | 0003 | Metadata only: kind, model, input_chars, facts_shared, succeeded, error_type, tokens. |
| `earnings` | 0004 | One reward per survey (unique `survey_id`, nullable for manual rewards). `status` ∈ pending, confirmed, reversed. Check: `confirmed_at` is set exactly when status is confirmed. Amount ≥ 0. |
| `transactions` | 0004 | Money moving out of or into a platform balance: `type` ∈ redemption, withdrawal, adjustment (only adjustments may be negative), `status` ∈ pending, completed, failed. |
| `notifications` | 0004 | In-app notices: kind, title, body, link, `read_at`. |
| `surveys.time_spent_minutes` | 0004 | Minutes you actually spent (0–1440). Used for earnings per hour. |

| `browser_runs` | 0005 | One browser assistant run: start URL, status, current step, page kind, captured page metadata (JSONB), error, `cancel_requested`. |
| `browser_run_logs` | 0005 | Activity log per run (info/warning/error). Cascades with the run. |
| `browser_approvals` | 0005 | Human approval requests: kind (`autofill`, `user_action`), summary, payload (the exact field → value list), status, `expires_at`. |

| `platforms.connection_*` | 0006 | `connection_state`, `connection_detail`, `connection_checked_at`: the adapter's last connection check. |

| `automation_jobs` | 0007 | One per (workflow_type, platform): state (active/paused), interval, timeout, max_retries, next/last run, last status. |
| `automation_runs` | 0007 | Each execution: trigger, status, attempts, summary, error, `cancel_requested`. Partial unique index: one `running` row per job. |
| `automation_logs` | 0007 | Log lines per run. Cascades with the run. |
