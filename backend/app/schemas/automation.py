from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.automation import JobRunStatus, JobState, RunTrigger, WorkflowType


class JobRead(BaseModel):
    id: int
    workflow_type: WorkflowType
    platform_id: int
    platform_name: str
    state: JobState
    interval_minutes: int
    timeout_seconds: int
    max_retries: int
    next_run_at: datetime | None
    last_run_at: datetime | None
    last_status: JobRunStatus | None
    running_run_id: int | None
    # False when the platform's adapter lacks the capability: runs will be skipped.
    supported: bool
    support_note: str


class JobUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    interval_minutes: int | None = Field(default=None, ge=5, le=10080)
    timeout_seconds: int | None = Field(default=None, ge=5, le=3600)
    max_retries: int | None = Field(default=None, ge=0, le=5)


class AutomationLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    level: str
    message: str
    created_at: datetime


class RunRead(BaseModel):
    id: int
    job_id: int
    workflow_type: WorkflowType
    platform_name: str
    trigger: RunTrigger
    status: JobRunStatus
    attempts: int
    summary: str | None
    error: str | None
    cancel_requested: bool
    started_at: datetime
    finished_at: datetime | None


class RunDetail(RunRead):
    logs: list[AutomationLogRead]


class SchedulerStatus(BaseModel):
    enabled: bool
    running: bool
    tick_seconds: int
    active_jobs: int
    running_runs: int
