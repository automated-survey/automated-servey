"""Scheduler and workflows against the test database. Everything runs in the test thread on the
test transaction, so no state leaks between tests."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.fixture import FixtureApiAdapter
from app.adapters.registry import AdapterRegistry
from app.automation.runner import JobRunner, expire_stuck_runs, recover_interrupted
from app.automation.scheduler import AutomationScheduler, claim_due_jobs
from app.automation.workflows import WorkflowContext, WorkflowResult
from app.models import (
    AutomationJob,
    AutomationLog,
    AutomationRun,
    Notification,
    Platform,
    Survey,
    SurveyEvent,
)
from app.services.automation_service import ensure_jobs
from tests.conftest import requires_db

pytestmark = requires_db
FIXTURE = Path(__file__).parent / "fixtures" / "fixture_api.json"


@pytest.fixture
def make(db_session: Session) -> sessionmaker[Session]:
    return sessionmaker(
        bind=db_session.connection(),
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )


@pytest.fixture
def reg() -> AdapterRegistry:
    r = AdapterRegistry()
    r.register("fixture", lambda i, n: FixtureApiAdapter(i, n, FIXTURE))
    return r


@pytest.fixture
def fixture_pid(db_session: Session) -> int:
    p = Platform(slug="fixture", name="Fixture Panel", integration_mode="official_api")
    db_session.add(p)
    db_session.commit()
    return p.id


def job(db: Session, platform_id: int, wt: str, **kw: Any) -> AutomationJob:
    j = db.scalar(
        select(AutomationJob).where(
            AutomationJob.platform_id == platform_id, AutomationJob.workflow_type == wt
        )
    )
    if j is None:
        j = AutomationJob(
            workflow_type=wt, platform_id=platform_id, state="paused", interval_minutes=60
        )
        db.add(j)
    for k, v in {"timeout_seconds": 120, "max_retries": 0, **kw}.items():
        setattr(j, k, v)
    db.commit()
    return j


def run_of(db: Session, run_id: int | None) -> AutomationRun:
    assert run_id is not None
    db.expire_all()
    r = db.get(AutomationRun, run_id)
    assert r is not None
    return r


def logs(db: Session, run_id: int) -> list[str]:
    return list(db.scalars(select(AutomationLog.message).where(AutomationLog.run_id == run_id)))


def pid_of(db: Session, slug: str) -> int:
    p = db.scalar(select(Platform.id).where(Platform.slug == slug))
    assert p is not None
    return p


# -- jobs and workflows -------------------------------------------------------------------------


def test_ensure_jobs_is_idempotent(db_session: Session) -> None:
    n_platforms = len(db_session.scalars(select(Platform)).all())
    ensure_jobs(db_session)
    jobs = db_session.scalars(select(AutomationJob)).all()
    assert len(jobs) == 4 * n_platforms
    assert {j.state for j in jobs} == {"paused"}
    assert ensure_jobs(db_session) == 0


def test_manual_platform_skips_discovery_and_sync(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry
) -> None:
    runner = JobRunner(make, reg)
    yg = pid_of(db_session, "yougov")
    for wt in ("survey_discovery", "data_sync"):
        r = run_of(db_session, runner.execute(job(db_session, yg, wt).id, "manual"))
        assert r.status == "skipped" and "no verified integration" in (r.summary or "")
    r = run_of(
        db_session, runner.execute(job(db_session, yg, "connection_health_check").id, "manual")
    )
    assert r.status == "succeeded" and r.summary and r.summary.startswith("manual")


def test_discovery_with_verified_adapter(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry, fixture_pid: int
) -> None:
    runner = JobRunner(make, reg)
    run_id = runner.execute(job(db_session, fixture_pid, "survey_discovery").id, "scheduled")
    r = run_of(db_session, run_id)
    assert r.status == "succeeded" and "4 added" in (r.summary or "")
    n = db_session.scalar(select(Notification).where(Notification.kind == "new_survey"))
    assert n is not None and n.body and n.body.startswith("Best: ") and "per minute" in n.body
    j = db_session.get(AutomationJob, r.job_id)
    assert j is not None and j.last_status == "succeeded" and j.last_run_at is not None
    assert "Finished: succeeded" in logs(db_session, r.id)


def test_availability_check(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry, fixture_pid: int
) -> None:
    past = datetime.now(UTC) - timedelta(hours=1)
    old = Survey(platform_id=fixture_pid, title="Old", status="available", expires_at=past)
    closed = Survey(platform_id=fixture_pid, title="Closed", status="available", external_id="A4")
    fine = Survey(platform_id=fixture_pid, title="Open", status="available", external_id="A1")
    db_session.add_all([old, closed, fine])
    db_session.commit()
    r = run_of(
        db_session,
        JobRunner(make, reg).execute(
            job(db_session, fixture_pid, "survey_availability_check").id, "manual"
        ),
    )
    assert r.status == "succeeded" and "1 expired, 1 closed" in (r.summary or "")
    db_session.expire_all()
    assert (old.status, closed.status, fine.status) == ("expired", "unavailable", "available")
    actors = db_session.scalars(
        select(SurveyEvent.actor).where(
            SurveyEvent.survey_id == old.id, SurveyEvent.from_status.is_not(None)
        )
    ).all()
    assert actors == ["automation"]


def test_availability_on_manual_platform_uses_local_expiry_only(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry
) -> None:
    yg = pid_of(db_session, "yougov")
    r = run_of(
        db_session,
        JobRunner(make, reg).execute(job(db_session, yg, "survey_availability_check").id, "manual"),
    )
    assert "expiry only" in (r.summary or "")


def test_data_sync_updates_only_provided_fields(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry, fixture_pid: int
) -> None:
    s = Survey(
        platform_id=fixture_pid,
        title="Streaming",
        status="available",
        external_id="A1",
        estimated_reward=9,
        reward_currency="USD",
        description="mine",
    )
    s3 = Survey(
        platform_id=fixture_pid,
        title="No unit",
        status="available",
        external_id="A3",
        estimated_duration_minutes=7,
    )
    db_session.add_all([s, s3])
    db_session.commit()
    r = run_of(
        db_session,
        JobRunner(make, reg).execute(job(db_session, fixture_pid, "data_sync").id, "manual"),
    )
    assert r.status == "succeeded" and "1 updated" in (r.summary or "")
    db_session.expire_all()
    assert str(s.estimated_reward) == "1.25" and s.estimated_duration_minutes == 12
    assert s.description == "mine"
    assert s3.estimated_duration_minutes == 7  # source had no valid duration: kept


# -- retries, cancellation, timeouts, overlap -------------------------------------------------


class Flaky:
    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.calls = 0

    def __call__(self, ctx: WorkflowContext) -> WorkflowResult:
        self.calls += 1
        if self.calls <= self.failures:
            raise RuntimeError(f"boom {self.calls}")
        return WorkflowResult("succeeded", "ok")


def test_retries_with_backoff(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry
) -> None:
    sleeps: list[float] = []
    flaky = Flaky(2)
    runner = JobRunner(make, reg, workflows={"data_sync": flaky}, sleep=sleeps.append)
    j = job(db_session, pid_of(db_session, "yougov"), "data_sync", max_retries=2)
    r = run_of(db_session, runner.execute(j.id, "manual"))
    assert (r.status, r.attempts, flaky.calls, sleeps) == ("succeeded", 3, 3, [2.0, 4.0])
    assert "Attempt 1 failed: RuntimeError: boom 1" in logs(db_session, r.id)


def test_retry_limit_then_failure_notification(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry
) -> None:
    runner = JobRunner(make, reg, workflows={"data_sync": Flaky(99)}, sleep=lambda s: None)
    j = job(db_session, pid_of(db_session, "yougov"), "data_sync", max_retries=1)
    r = run_of(db_session, runner.execute(j.id, "manual"))
    assert (r.status, r.attempts) == ("failed", 2)
    assert "boom 2" in (r.error or "")
    n = db_session.scalar(select(Notification).where(Notification.kind == "workflow_failure"))
    assert n is not None and n.link == f"/automation?run={r.id}"


def test_cancel(db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry) -> None:
    def wf(ctx: WorkflowContext) -> WorkflowResult:
        run = ctx.db.scalar(select(AutomationRun).where(AutomationRun.status == "running"))
        assert run is not None
        run.cancel_requested = True  # what POST /runs/{id}/stop does
        ctx.db.commit()
        ctx.check()
        raise AssertionError("not reached")

    runner = JobRunner(make, reg, workflows={"data_sync": wf})
    j = job(db_session, pid_of(db_session, "yougov"), "data_sync", max_retries=3)
    r = run_of(db_session, runner.execute(j.id, "manual"))
    assert (r.status, r.attempts) == ("cancelled", 1)


def test_timeout(db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry) -> None:
    now = [datetime(2026, 1, 1, tzinfo=UTC)]

    def wf(ctx: WorkflowContext) -> WorkflowResult:
        now[0] += timedelta(seconds=31)
        ctx.check()
        return WorkflowResult("succeeded", "late")

    runner = JobRunner(make, reg, workflows={"data_sync": wf}, clock=lambda: now[0])
    j = job(
        db_session, pid_of(db_session, "yougov"), "data_sync", timeout_seconds=30, max_retries=2
    )
    r = run_of(db_session, runner.execute(j.id, "manual"))
    assert (r.status, r.attempts) == ("timed_out", 1)


def test_overlap_is_prevented(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry
) -> None:
    j = job(db_session, pid_of(db_session, "yougov"), "connection_health_check")
    db_session.add(AutomationRun(job_id=j.id, trigger="scheduled", status="running"))
    db_session.commit()
    assert JobRunner(make, reg).execute(j.id, "manual") is None
    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(AutomationRun(job_id=j.id, trigger="manual", status="running"))


def test_disabled_platform_is_skipped(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry
) -> None:
    yg = db_session.get(Platform, pid_of(db_session, "yougov"))
    assert yg is not None
    yg.is_enabled = False
    db_session.commit()
    r = run_of(
        db_session,
        JobRunner(make, reg).execute(
            job(db_session, yg.id, "connection_health_check").id, "manual"
        ),
    )
    assert r.status == "skipped" and "disabled" in (r.summary or "")


# -- scheduling and recovery -----------------------------------------------------------------


def test_claim_due_jobs(db_session: Session) -> None:
    yg = pid_of(db_session, "yougov")
    now = datetime.now(UTC)
    due = job(db_session, yg, "data_sync", state="active", next_run_at=now - timedelta(minutes=1))
    later = job(
        db_session, yg, "survey_discovery", state="active", next_run_at=now + timedelta(hours=1)
    )
    paused = job(db_session, yg, "connection_health_check", state="paused", next_run_at=now)
    claimed = claim_due_jobs(db_session, now)
    assert due.id in claimed and later.id not in claimed and paused.id not in claimed
    db_session.refresh(due)
    assert due.next_run_at == now + timedelta(minutes=60)
    assert due.id not in claim_due_jobs(db_session, now)  # not claimed twice


def test_tick_submits_due_jobs_and_apscheduler_lifecycle(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry
) -> None:
    yg = pid_of(db_session, "yougov")
    j = job(db_session, yg, "data_sync", state="active", next_run_at=datetime.now(UTC))
    sched = AutomationScheduler(make, JobRunner(make, reg), tick_seconds=3600)
    submitted: list[tuple[int, str]] = []
    sched.submit = lambda job_id, trigger: submitted.append((job_id, trigger))  # type: ignore[method-assign,assignment,return-value]
    assert j.id in sched.tick()
    assert (j.id, "scheduled") in submitted
    sched.start()
    assert sched.running
    sched.shutdown()
    assert not sched.running


def test_restart_recovery_and_watchdog(db_session: Session) -> None:
    yg = pid_of(db_session, "yougov")
    a = job(db_session, yg, "data_sync", timeout_seconds=10)
    b = job(db_session, yg, "survey_discovery", timeout_seconds=10)
    old = datetime.now(UTC) - timedelta(minutes=10)
    stuck = AutomationRun(job_id=a.id, trigger="scheduled", status="running", started_at=old)
    fresh = AutomationRun(job_id=b.id, trigger="manual", status="running")
    db_session.add_all([stuck, fresh])
    db_session.commit()
    assert expire_stuck_runs(db_session) == 1
    db_session.refresh(stuck)
    assert stuck.status == "timed_out" and stuck.cancel_requested
    assert recover_interrupted(db_session) == 1
    db_session.refresh(fresh)
    assert fresh.status == "failed" and "restarted" in (fresh.error or "")


# -- API -------------------------------------------------------------------------------------


@pytest.fixture
def submitted(api: TestClient) -> Iterator[list[int]]:
    from app.api.v1.automation import get_submitter

    calls: list[int] = []
    api.app.dependency_overrides[get_submitter] = lambda: calls.append  # type: ignore[attr-defined]
    yield calls


def test_api_controls(api: TestClient, db_session: Session, submitted: list[int]) -> None:
    jobs = api.get("/api/v1/automation/jobs").json()
    assert len(jobs) >= 12
    disc = next(
        j
        for j in jobs
        if j["platform_name"] == "YouGov" and j["workflow_type"] == "survey_discovery"
    )
    assert disc["supported"] is False and "no verified integration" in disc["support_note"]
    assert disc["state"] == "paused" and disc["next_run_at"] is None

    jid = disc["id"]
    res = api.post(f"/api/v1/automation/jobs/{jid}/resume").json()
    assert res["state"] == "active" and res["next_run_at"] is not None
    res = api.post(f"/api/v1/automation/jobs/{jid}/pause").json()
    assert res["state"] == "paused" and res["next_run_at"] is None

    assert (
        api.patch(f"/api/v1/automation/jobs/{jid}", json={"interval_minutes": 1}).status_code == 422
    )
    upd = api.patch(
        f"/api/v1/automation/jobs/{jid}", json={"interval_minutes": 30, "max_retries": 0}
    )
    assert upd.json()["interval_minutes"] == 30

    api.post(f"/api/v1/automation/jobs/{jid}/run")
    assert submitted == [jid]

    db_session.add(AutomationRun(job_id=jid, trigger="manual", status="running"))
    db_session.commit()
    assert api.post(f"/api/v1/automation/jobs/{jid}/run").status_code == 409
    run = api.get("/api/v1/automation/runs", params={"job_id": jid}).json()[0]
    stopped = api.post(f"/api/v1/automation/runs/{run['id']}/stop").json()
    assert stopped["cancel_requested"] is True
    detail = api.get(f"/api/v1/automation/runs/{run['id']}").json()
    assert detail["logs"] == [] and detail["platform_name"] == "YouGov"

    st = api.get("/api/v1/automation/status").json()
    assert st["enabled"] is False and st["running_runs"] == 1


def test_availability_alerts_once_for_surveys_closing_soon(
    db_session: Session, make: sessionmaker[Session], reg: AdapterRegistry
) -> None:
    yg = pid_of(db_session, "yougov")
    soon = Survey(
        platform_id=yg,
        title="Closing soon",
        status="available",
        expires_at=datetime.now(UTC) + timedelta(hours=5),
    )
    later = Survey(
        platform_id=yg,
        title="Next week",
        status="available",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    db_session.add_all([soon, later])
    db_session.commit()
    runner = JobRunner(make, reg)
    j = job(db_session, yg, "survey_availability_check")
    r = run_of(db_session, runner.execute(j.id, "manual"))
    assert "1 closing within a day" in (r.summary or "")
    runner.execute(j.id, "manual")  # second check: no duplicate alert
    alerts = db_session.scalars(
        select(Notification).where(Notification.kind == "survey_expiring")
    ).all()
    assert [a.link for a in alerts] == [f"/surveys/{soon.id}"]
    assert "Closes in about" in alerts[0].title
