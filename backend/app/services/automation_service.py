"""Automation Center use cases. Scheduling decisions are stored on the job rows."""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.base import Capability
from app.adapters.registry import AdapterRegistry
from app.automation.workflows import DEFAULT_INTERVALS, REQUIRED_CAPABILITY
from app.models import (
    AutomationJob,
    AutomationLog,
    AutomationRun,
    JobRunStatus,
    JobState,
    Platform,
    WorkflowType,
)
from app.schemas.automation import AutomationLogRead, JobRead, JobUpdate, RunDetail, RunRead
from app.services.errors import ConflictError, NotFoundError

Submit = Callable[[int], object]


def ensure_jobs(db: Session) -> int:
    """One job per platform and workflow type, created paused. Returns how many were added."""
    existing = set(db.execute(select(AutomationJob.workflow_type, AutomationJob.platform_id)).all())
    added = 0
    for pid in db.scalars(select(Platform.id)):
        for wt in WorkflowType:
            if (wt.value, pid) not in existing:
                db.add(
                    AutomationJob(
                        workflow_type=wt.value,
                        platform_id=pid,
                        state=JobState.PAUSED,
                        interval_minutes=DEFAULT_INTERVALS[wt],
                        timeout_seconds=120,
                        max_retries=2,
                    )
                )
                added += 1
    if added:
        db.commit()
    return added


class AutomationService:
    def __init__(self, db: Session, registry: AdapterRegistry, submit: Submit) -> None:
        self.db = db
        self.registry = registry
        self.submit = submit

    def _job(self, job_id: int) -> AutomationJob:
        j = self.db.get(AutomationJob, job_id)
        if j is None:
            raise NotFoundError("Job not found")
        return j

    def _running_run(self, job_id: int) -> int | None:
        return self.db.scalar(
            select(AutomationRun.id).where(
                AutomationRun.job_id == job_id, AutomationRun.status == JobRunStatus.RUNNING
            )
        )

    def _to_read(self, j: AutomationJob, p: Platform) -> JobRead:
        cap = REQUIRED_CAPABILITY[j.workflow_type]
        adapter = self.registry.adapter_for(p.id, p.slug, p.name, p.integration_mode)
        supported = cap is None or adapter.supports(cap)
        if j.workflow_type == WorkflowType.SURVEY_AVAILABILITY_CHECK and not adapter.supports(
            Capability.SURVEY_DETAILS
        ):
            note = "Checks expiry times from your own data only."
        elif supported:
            note = "Supported by this platform's adapter."
        else:
            note = f"Skipped: {p.name} has no verified integration for this."
        return JobRead(
            id=j.id,
            workflow_type=j.workflow_type,
            platform_id=p.id,
            platform_name=p.name,
            state=j.state,
            interval_minutes=j.interval_minutes,
            timeout_seconds=j.timeout_seconds,
            max_retries=j.max_retries,
            next_run_at=j.next_run_at,
            last_run_at=j.last_run_at,
            last_status=j.last_status,
            running_run_id=self._running_run(j.id),
            supported=supported,
            support_note=note,
        )

    def jobs(self) -> list[JobRead]:
        ensure_jobs(self.db)
        rows = self.db.execute(
            select(AutomationJob, Platform)
            .join(Platform, Platform.id == AutomationJob.platform_id)
            .order_by(Platform.name, AutomationJob.workflow_type)
        ).all()
        return [self._to_read(j, p) for j, p in rows]

    def job(self, job_id: int) -> JobRead:
        j = self._job(job_id)
        p = self.db.get(Platform, j.platform_id)
        assert p is not None
        return self._to_read(j, p)

    def update(self, job_id: int, data: JobUpdate) -> JobRead:
        j = self._job(job_id)
        for k, v in data.model_dump(exclude_none=True).items():
            setattr(j, k, v)
        self.db.commit()
        return self.job(job_id)

    def resume(self, job_id: int) -> JobRead:
        j = self._job(job_id)
        j.state = JobState.ACTIVE
        j.next_run_at = datetime.now(UTC)  # picked up on the next tick
        self.db.commit()
        return self.job(job_id)

    def pause(self, job_id: int) -> JobRead:
        j = self._job(job_id)
        j.state = JobState.PAUSED
        j.next_run_at = None
        self.db.commit()
        return self.job(job_id)

    def run_now(self, job_id: int) -> JobRead:
        self._job(job_id)
        if self._running_run(job_id) is not None:
            raise ConflictError("This workflow is already running.")
        self.submit(job_id)
        return self.job(job_id)

    def stop(self, run_id: int) -> RunRead:
        r = self.db.get(AutomationRun, run_id)
        if r is None:
            raise NotFoundError("Run not found")
        if r.status != JobRunStatus.RUNNING:
            raise ConflictError("This run is not running.")
        r.cancel_requested = True
        self.db.commit()
        return self.run(run_id)

    def _run_rows(self, job_id: int | None, limit: int) -> list[RunRead]:
        q = (
            select(AutomationRun, AutomationJob.workflow_type, Platform.name)
            .join(AutomationJob, AutomationJob.id == AutomationRun.job_id)
            .join(Platform, Platform.id == AutomationJob.platform_id)
            .order_by(AutomationRun.id.desc())
            .limit(limit)
        )
        if job_id is not None:
            q = q.where(AutomationRun.job_id == job_id)
        return [
            RunRead(
                id=r.id,
                job_id=r.job_id,
                workflow_type=wt,
                platform_name=pn,
                trigger=r.trigger,
                status=r.status,
                attempts=r.attempts,
                summary=r.summary,
                error=r.error,
                cancel_requested=r.cancel_requested,
                started_at=r.started_at,
                finished_at=r.finished_at,
            )
            for r, wt, pn in self.db.execute(q).all()
        ]

    def runs(self, job_id: int | None, limit: int) -> list[RunRead]:
        return self._run_rows(job_id, limit)

    def run(self, run_id: int) -> RunDetail:
        r = self.db.get(AutomationRun, run_id)
        if r is None:
            raise NotFoundError("Run not found")
        self.db.refresh(r)
        base = next(x for x in self._run_rows(r.job_id, 500) if x.id == run_id)
        logs = self.db.scalars(
            select(AutomationLog).where(AutomationLog.run_id == run_id).order_by(AutomationLog.id)
        )
        return RunDetail(
            **base.model_dump(), logs=[AutomationLogRead.model_validate(x) for x in logs]
        )

    def counts(self) -> tuple[int, int]:
        active = self.db.scalar(
            select(func.count()).select_from(AutomationJob).where(AutomationJob.state == "active")
        )
        running = self.db.scalar(
            select(func.count())
            .select_from(AutomationRun)
            .where(AutomationRun.status == JobRunStatus.RUNNING)
        )
        return int(active or 0), int(running or 0)
