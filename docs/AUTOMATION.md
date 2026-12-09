# Workflow scheduler

## Workflows

One job per platform and workflow type, created **paused**. Each workflow uses only what the
platform's adapter declares (see [PLATFORM_INTEGRATIONS.md](PLATFORM_INTEGRATIONS.md)).

| Workflow | Does | Without a verified integration |
|---|---|---|
| Survey discovery | `adapter.discover_surveys()`, stores new surveys as `discovered`, notifies | Skipped, and says so |
| Connection health check | `adapter.validate_connection()`, stores the result, notifies on errors | Records "manual" |
| Survey availability check | Marks open surveys `expired` when their expiry passed; asks the platform for status when the adapter supports details | Expiry from your own data only |
| Data synchronization | Refreshes reward, duration and expiry of open surveys from the platform; never clears a field | Skipped |

None of them answers, submits or opens surveys.

## How it runs

- APScheduler runs one `tick` every `SCHEDULER_TICK_SECONDS` (default 30, max one at a time).
- Each tick claims due jobs with `SELECT … FOR UPDATE SKIP LOCKED` and moves `next_run_at`
  forward. Two processes never claim the same job, and runs missed during downtime are not
  replayed: the next run is counted from now.
- A partial unique index allows one `running` row per job, so a job never overlaps itself,
  whether it was started by the schedule or by **Run now**.
- Timeouts are checked between steps (`timeout_seconds`, default 120). A watchdog marks a run that
  is still `running` 60 s after its timeout as `timed_out` and asks it to stop.
- Errors are retried up to `max_retries` (default 2) with backoff of 2 s, 4 s, 8 s and so on.
  Timeouts and stops are not retried.
- Every step writes to `automation_logs`. Failed and timed-out runs create a notification.
- On startup, runs left `running` by a crash or restart are marked failed.
- Configuration lives only in PostgreSQL (`automation_jobs`), so restarts lose nothing.

`SCHEDULER_ENABLED=false` (the default) keeps the scheduler off. **Run now** still works.

## Alerts

- Survey discovery (only for platforms with a verified integration) notifies about new surveys
  and names the one with the most reward per minute.
- The availability check also alerts once per survey when an open survey closes within 24 hours.
  This works for every platform, because it uses the expiry time you entered.
- The dashboard's "Best surveys to take now" ranks open surveys by reward per estimated minute,
  each in its own currency.
