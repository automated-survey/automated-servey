from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.adapters.registry import AdapterRegistry
from app.api.v1.integrations import get_registry
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models import RunTrigger
from app.schemas.automation import JobRead, JobUpdate, RunDetail, RunRead, SchedulerStatus
from app.services.automation_service import AutomationService, Submit

router = APIRouter(prefix="/automation", tags=["automation"])


def get_submitter() -> Submit:
    from app.automation.engine import get_scheduler

    sched = get_scheduler()
    return lambda job_id: sched.submit(job_id, RunTrigger.MANUAL)


def get_service(
    db: Annotated[Session, Depends(get_db)],
    reg: Annotated[AdapterRegistry, Depends(get_registry)],
    submit: Annotated[Submit, Depends(get_submitter)],
) -> AutomationService:
    return AutomationService(db, reg, submit)


Service = Annotated[AutomationService, Depends(get_service)]


@router.get("/status", response_model=SchedulerStatus)
def status(
    service: Service, settings: Annotated[Settings, Depends(get_settings)]
) -> SchedulerStatus:
    from app.automation.engine import get_scheduler

    running = get_scheduler.cache_info().currsize > 0 and get_scheduler().running
    active, runs = service.counts()
    return SchedulerStatus(
        enabled=settings.scheduler_enabled,
        running=running,
        tick_seconds=settings.scheduler_tick_seconds,
        active_jobs=active,
        running_runs=runs,
    )


@router.get("/jobs", response_model=list[JobRead])
def list_jobs(service: Service) -> list[JobRead]:
    return service.jobs()


@router.patch("/jobs/{job_id}", response_model=JobRead)
def update_job(service: Service, job_id: int, body: JobUpdate) -> JobRead:
    return service.update(job_id, body)


@router.post("/jobs/{job_id}/resume", response_model=JobRead)
def resume(service: Service, job_id: int) -> JobRead:
    return service.resume(job_id)


@router.post("/jobs/{job_id}/pause", response_model=JobRead)
def pause(service: Service, job_id: int) -> JobRead:
    return service.pause(job_id)


@router.post("/jobs/{job_id}/run", response_model=JobRead)
def run_now(service: Service, job_id: int) -> JobRead:
    return service.run_now(job_id)


@router.get("/runs", response_model=list[RunRead])
def list_runs(
    service: Service,
    job_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[RunRead]:
    return service.runs(job_id, limit)


@router.get("/runs/{run_id}", response_model=RunDetail)
def get_run(service: Service, run_id: int) -> RunDetail:
    return service.run(run_id)


@router.post("/runs/{run_id}/stop", response_model=RunRead)
def stop(service: Service, run_id: int) -> RunRead:
    return service.stop(run_id)
