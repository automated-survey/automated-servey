# Database schema

Managed by Alembic (`backend/migrations`). `alembic check` in CI fails if models and migrations drift.

| Table | Migration | Purpose |
|---|---|---|
| `platforms` | 0001 | Platform registry. `integration_mode` ∈ official_api, authorized_web, user_assisted, manual. Seeded: YouGov, Toluna, ySense (manual). |
| `surveys` | 0002 | One row per survey. Unique `(platform_id, external_id)`. Checks: valid status/source, reward ≥ 0, reward needs currency, duration > 0. Indexed on platform, status, discovered_at. `metadata` is JSONB. |
| `survey_events` | 0002 | Append-only status history: `from_status`, `to_status`, `note`, `actor`, `created_at`. Cascades on survey delete. |

Planned (later phases): user_profiles, profile_facts, earnings, transactions, automation_jobs/runs/logs, notifications, ai_interactions.

| `profile_settings` | 0003 | Single row (id=1): `ai_profile_sharing` (default false), `preferred_language`. |
| `profile_facts` | 0003 | User-stated facts: category, label, value, `share_with_ai`, `is_sensitive`, `is_active`, source, `last_confirmed_at`. |
| `ai_interactions` | 0003 | Metadata only: kind, model, input_chars, facts_shared, succeeded, error_type, tokens. |
