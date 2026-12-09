# Security and privacy

Survey Hub is a personal, single-user app meant to run on your own machine. This page covers
what it protects against, what it stores, and how to control that data.

## Threat model

| Risk | What the app does |
|---|---|
| Another device on your network reaches the API | Docker Compose binds ports to `127.0.0.1`. Optional `API_TOKEN` makes every API call need a bearer token (compared in constant time). |
| A web page in your browser calls `localhost:8000` (CSRF, DNS rebinding) | CORS allows only `CORS_ORIGINS`, methods and headers are restricted, and the `Host` header must be in `ALLOWED_HOSTS`, which blocks DNS rebinding. With a token set, cross-site requests also fail because they cannot add the header. |
| Clickjacking, MIME sniffing, cached responses | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy`, `Permissions-Policy`, and `Cache-Control: no-store` on every `/api/` response. |
| Secrets leaking | Secrets live only in `.env` (git-ignored). Settings fields hold them with `repr=False`; logs redact API keys and bearer tokens; `GET /settings` reports only whether a secret is set. A startup warning appears if `SECRET_KEY` is still the default outside development. |
| Browser Assistant opening unexpected sites | Host allowlist (`BROWSER_ALLOWED_HOSTS`), checked before navigation and on every redirect hop. While the engine is in control, off-list navigations and form posts are blocked. It never submits, never fills passwords, checkboxes or declarations, and stops at CAPTCHA, login and restricted pages. See BROWSER_ASSISTANT.md. |
| AI using personal data without consent | The assistant sees My Profile only when you switch sharing on. AI usage records keep metadata only, not answers. See AI_INTEGRATION.md. |
| Prompt injection from survey text | The model's output is parsed against a fixed schema, the assistant has no tools and cannot act, and drafts are only suggestions you edit and submit yourself. |
| SQL injection | All queries go through SQLAlchemy with bound parameters. |
| Losing data | `scripts/backup.py` with checksums, plus JSON export from Settings. |

Out of scope: multiple users, roles, and exposing the app to the internet. If you need remote
access, put it behind a VPN or an authenticating reverse proxy with TLS, and set `API_TOKEN`.

## What is stored

Everything is in your PostgreSQL database. Nothing is sent anywhere except the AI requests you
make with your own Anthropic API key.

| Data | Where | Removed by |
|---|---|---|
| Profile facts and AI sharing choice | `profile_facts`, `profile_settings` | Delete "My Profile" |
| Surveys and their status history | `surveys`, `survey_events` | Delete "Surveys" |
| Rewards and transactions | `earnings`, `transactions` | Delete "Earnings" |
| AI usage records (feature, model, input size; no text or answers) | `ai_interactions` | Delete "AI usage history", retention |
| Browser runs, logs, approvals, captured page metadata | `browser_runs`, `browser_run_logs`, `browser_approvals` | Delete "Browser Assistant history", retention (finished runs) |
| Workflow runs and logs | `automation_runs`, `automation_logs` | Delete "Automation history", retention |
| Notifications | `notifications` | Delete "Notifications", retention (read ones) |

Platforms, workflow schedules and app settings are configuration, not personal data, and stay.

## Controls (Settings page)

- **Access token**: saved in this browser's localStorage and sent with every request.
- **Export**: downloads every table above as one JSON file.
- **Delete**: pick a category (or everything) and type `DELETE`. Deletion is refused while a
  browser run or workflow run is still open. The database is vacuumed afterwards.
- **Retention**: `RETENTION_DAYS` (default 90). Old logs, AI usage records, read notifications
  and finished runs are purged once a day while the scheduler is on, or when you press the
  clean-up button. Surveys, earnings and profile facts are never purged automatically.

## Recommended setup

1. Generate a real `SECRET_KEY` and keep `.env` private.
2. Set `API_TOKEN` if you run the app anywhere other than your own laptop.
3. Keep `BROWSER_ALLOWED_HOSTS` to sites whose terms you have checked.
4. Back up regularly and store backups somewhere private; they contain personal data.
5. Keep dependencies updated (`pip list --outdated`, `npm outdated`, `npm audit`).
