"""APScheduler drives one 'tick' job. Each tick claims due jobs in PostgreSQL (row locks with
SKIP LOCKED, so two processes never claim the same job) and hands them to a small thread pool.
Job configuration lives only in the database, so a restart loses nothing."""

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.automation.runner import JobRunner, expire_stuck_runs
from app.models import AutomationJob, JobState, RunTrigger

log = logging.getLogger("app.automation")
# One line per tick is noise; keep APScheduler to warnings and errors.
logging.getLogger("apscheduler").setLevel(logging.WARNING)


def claim_due_jobs(db: Session, now: datetime | None = None) -> list[int]:
    now = now or datetime.now(UTC)
    rows = db.scalars(
        select(AutomationJob)
        .where(AutomationJob.state == JobState.ACTIVE, AutomationJob.next_run_at <= now)
        .order_by(AutomationJob.next_run_at)
        .with_for_update(skip_locked=True)
    ).all()
    for job in rows:
        # Next run is counted from now: missed runs during downtime are not replayed.
        job.next_run_at = now + timedelta(minutes=job.interval_minutes)
    db.commit()
    return [j.id for j in rows]


class AutomationScheduler:
    def __init__(
        self,
        make_session: sessionmaker[Session],
        runner: JobRunner,
        tick_seconds: int = 30,
        workers: int = 2,
    ) -> None:
        self.make_session = make_session
        self.runner = runner
        self.tick_seconds = tick_seconds
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="automation")
        self.scheduler: BackgroundScheduler | None = None
        self.retention_days: int | None = None  # set to enable the daily retention purge
        self._last_purge: datetime | None = None

    @property
    def running(self) -> bool:
        return self.scheduler is not None and self.scheduler.running

    def start(self) -> None:
        if self.running:
            return
        self.scheduler = BackgroundScheduler(timezone=UTC)
        self.scheduler.add_job(
            self.tick,
            "interval",
            seconds=self.tick_seconds,
            id="automation-tick",
            max_instances=1,
            coalesce=True,
            next_run_time=datetime.now(UTC) + timedelta(seconds=2),
        )
        self.scheduler.start()
        log.info("automation scheduler started (tick %ss)", self.tick_seconds)

    def tick(self) -> list[int]:
        try:
            with self.make_session() as db:
                if n := expire_stuck_runs(db):
                    log.warning("watchdog marked %d stuck run(s) timed out", n)
                due = claim_due_jobs(db)
                self._maybe_purge(db)
        except Exception:
            log.exception("scheduler tick failed")
            return []
        for job_id in due:
            self.submit(job_id, RunTrigger.SCHEDULED)
        return due

    def _maybe_purge(self, db: Session) -> None:
        now = datetime.now(UTC)
        if self.retention_days is None:
            return
        if self._last_purge and now - self._last_purge < timedelta(days=1):
            return
        from app.services.privacy_service import PrivacyService

        counts = PrivacyService(db).purge_expired(self.retention_days)
        self._last_purge = now
        if any(counts.values()):
            log.info("retention purge (%s days): %s", self.retention_days, counts)

    def submit(self, job_id: int, trigger: str) -> Future[int | None]:
        def job() -> int | None:
            try:
                return self.runner.execute(job_id, trigger)
            except Exception:
                log.exception("job %s crashed", job_id)
                return None

        return self.pool.submit(job)

    def shutdown(self) -> None:
        if self.scheduler is not None and self.scheduler.running:
            self.scheduler.shutdown(wait=False)
        self.pool.shutdown(wait=False, cancel_futures=True)
