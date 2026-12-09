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
| GET | `/surveys` | List. Query: `q`, `platform_id` (repeatable), `status` (repeatable), `min_reward`, `max_duration`, `sort` (`discovered_at`, `estimated_reward`, `estimated_duration_minutes`, `expires_at`, `title`, `updated_at`), `order` (`asc`/`desc`), `page`, `page_size` (≤100). Missing values sort last. |
| GET | `/surveys/summary` | Counts by status, platform count, estimated reward totals per currency (open and completed). Estimates only. |
| POST | `/surveys` | Create. 409 on duplicate, 422 on bad input or unknown platform. Records the first history event. |
| GET | `/surveys/{id}` | One survey, with `allowed_next_statuses`. |
| PATCH | `/surveys/{id}` | Partial update. Cannot change `status` or `platform_id`. |
| POST | `/surveys/{id}/status` | `{status, note?}`. 409 if the transition is not allowed. Appends a history event. |
| GET | `/surveys/{id}/events` | Status history, oldest first. |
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
