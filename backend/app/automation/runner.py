"""Execute one job: overlap prevention, retries with backoff, cooperative timeout and cancel,
a log line for every step, and error notifications."""

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.registry import AdapterRegistry
from app.automation.workflows import WORKFLOWS, Workflow, WorkflowContext
from app.models import (
    AutomationJob,
    AutomationLog,
    AutomationRun,
    JobRunStatus,
    NotificationKind,
    Platform,
)
from app.services.notification_service import add_notification

_py = logging.getLogger("app.automation")


class RunCancelled(Exception):  # noqa: N818 - control flow, not an error
    pass


class RunTimedOut(Exception):  # noqa: N818
    pass


class JobRunner:
    def __init__(
        self,
        make_session: sessionmaker[Session] | Callable[[], Session],
        registry: AdapterRegistry,
        workflows: dict[str, Workflow] | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        sleep: Callable[[float], None] = time.sleep,
        backoff_seconds: float = 2.0,
    ) -> None:
        self.make_session = make_session
        self.registry = registry
        self.workflows = workflows if workflows is not None else WORKFLOWS
        self.clock = clock
        self.sleep = sleep
        self.backoff_seconds = backoff_seconds

    def _log(self, db: Session, run_id: int, level: str, message: str) -> None:
        _py.log(logging.WARNING if level != "info" else logging.INFO, "run %s: %s", run_id, message)
        db.add(AutomationLog(run_id=run_id, level=level, message=message))
        db.commit()

    def start_run(self, db: Session, job_id: int, trigger: str) -> AutomationRun | None:
        """Insert the running row. The database refuses a second running row for the job."""
        run = AutomationRun(job_id=job_id, trigger=trigger, status=JobRunStatus.RUNNING)
        db.add(run)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            _py.info("job %s is already running; %s run skipped", job_id, trigger)
            return None
        return run

    def execute(self, job_id: int, trigger: str) -> int | None:
        with self.make_session() as db:
            job = db.get(AutomationJob, job_id)
            if job is None:
                return None
            run = self.start_run(db, job_id, trigger)
            if run is None:
                return None
            self._execute(db, job, run)
            return run.id

    def _execute(self, db: Session, job: AutomationJob, run: AutomationRun) -> None:
        platform = db.get(Platform, job.platform_id)
        assert platform is not None
        adapter = self.registry.adapter_for(
            platform.id, platform.slug, platform.name, platform.integration_mode
        )
        deadline = self.clock() + timedelta(seconds=job.timeout_seconds)
        run_id = run.id

        def check() -> None:
            cancelled = db.scalar(
                select(AutomationRun.cancel_requested).where(AutomationRun.id == run_id)
            )
            if cancelled:
                raise RunCancelled()
            if self.clock() > deadline:
                raise RunTimedOut()

        ctx = WorkflowContext(
            db=db,
            platform=platform,
            adapter=adapter,
            registry=self.registry,
            log=lambda level, msg: self._log(db, run_id, level, msg),
            check=check,
        )
        workflow = self.workflows[job.workflow_type]
        self._log(db, run_id, "info", f"Started ({run.trigger}) for {platform.name}")

        status, summary, error = JobRunStatus.FAILED, None, None
        for attempt in range(1, job.max_retries + 2):
            db.execute(
                update(AutomationRun).where(AutomationRun.id == run_id).values(attempts=attempt)
            )
            db.commit()
            try:
                if not platform.is_enabled:
                    status, summary = JobRunStatus.SKIPPED, f"{platform.name} is disabled."
                    self._log(db, run_id, "info", summary)
                    break
                check()
                result = workflow(ctx)
                status, summary = JobRunStatus(result.status), result.summary
                break
            except RunCancelled:
                db.rollback()
                status, summary = JobRunStatus.CANCELLED, "Stopped by you."
                self._log(db, run_id, "info", summary)
                break
            except RunTimedOut:
                db.rollback()
                status = JobRunStatus.TIMED_OUT
                error = f"Took longer than {job.timeout_seconds} s."
                self._log(db, run_id, "error", error)
                break
            except Exception as exc:  # noqa: BLE001 - recorded and retried
                db.rollback()
                error = f"{type(exc).__name__}: {exc}"
                self._log(db, run_id, "error", f"Attempt {attempt} failed: {error}")
                if attempt <= job.max_retries:
                    wait = self.backoff_seconds * 2 ** (attempt - 1)
                    self._log(db, run_id, "info", f"Retrying in {wait:g} s")
                    self.sleep(wait)
                    continue
                status = JobRunStatus.FAILED

        self._finish(db, job, run_id, status, summary, error)

    def _finish(
        self,
        db: Session,
        job: AutomationJob,
        run_id: int,
        status: JobRunStatus,
        summary: str | None,
        error: str | None,
    ) -> None:
        now = self.clock()
        db.execute(
            update(AutomationRun)
            .where(AutomationRun.id == run_id)
            .values(status=status, summary=summary, error=error, finished_at=now)
        )
        db.execute(
            update(AutomationJob)
            .where(AutomationJob.id == job.id)
            .values(last_run_at=now, last_status=status)
        )
        if status in (JobRunStatus.FAILED, JobRunStatus.TIMED_OUT):
            add_notification(
                db,
                NotificationKind.WORKFLOW_FAILURE,
                f"Workflow failed: {job.workflow_type.replace('_', ' ')}",
                error,
                f"/automation?run={run_id}",
            )
        db.commit()
        self._log(db, run_id, "info", f"Finished: {status}")


def recover_interrupted(db: Session) -> int:
    """At startup: runs still marked running lost their thread. Mark them failed."""
    res = db.execute(
        update(AutomationRun)
        .where(AutomationRun.status == JobRunStatus.RUNNING)
        .values(
            status=JobRunStatus.FAILED,
            error="Interrupted: the app restarted during this run.",
            finished_at=datetime.now(UTC),
        )
    )
    db.commit()
    return int(getattr(res, "rowcount", 0) or 0)


def expire_stuck_runs(db: Session, grace_seconds: int = 60) -> int:
    """Watchdog: a run past its timeout plus grace is marked timed out so the job can run again,
    and asked to stop."""
    now = datetime.now(UTC)
    stuck = db.execute(
        select(AutomationRun.id, AutomationJob.timeout_seconds, AutomationRun.started_at)
        .join(AutomationJob, AutomationJob.id == AutomationRun.job_id)
        .where(AutomationRun.status == JobRunStatus.RUNNING)
    ).all()
    n = 0
    for run_id, timeout, started in stuck:
        if started + timedelta(seconds=timeout + grace_seconds) < now:
            db.execute(
                update(AutomationRun)
                .where(AutomationRun.id == run_id)
                .values(
                    status=JobRunStatus.TIMED_OUT,
                    cancel_requested=True,
                    error="No progress within the timeout; marked timed out by the watchdog.",
                    finished_at=now,
                )
            )
            n += 1
    db.commit()
    return n
