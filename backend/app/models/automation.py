"""Scheduled workflows: job configuration, runs and their logs. PostgreSQL is the source of truth;
the in-process scheduler only decides when to look for due jobs."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class WorkflowType(StrEnum):
    SURVEY_DISCOVERY = "survey_discovery"
    CONNECTION_HEALTH_CHECK = "connection_health_check"
    SURVEY_AVAILABILITY_CHECK = "survey_availability_check"
    DATA_SYNC = "data_sync"


class JobState(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"


class JobRunStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    SKIPPED = "skipped"  # the adapter does not support this workflow; nothing was done
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


class RunTrigger(StrEnum):
    SCHEDULED = "scheduled"
    MANUAL = "manual"


def _in(col: str, enum: type[StrEnum]) -> str:
    return f"{col} IN (" + ",".join(f"'{v.value}'" for v in enum) + ")"


class AutomationJob(TimestampMixin, Base):
    __tablename__ = "automation_jobs"
    __table_args__ = (
        CheckConstraint(_in("workflow_type", WorkflowType), name="workflow_type"),
        CheckConstraint(_in("state", JobState), name="state"),
        CheckConstraint("interval_minutes BETWEEN 5 AND 10080", name="interval"),
        CheckConstraint("timeout_seconds BETWEEN 5 AND 3600", name="timeout"),
        CheckConstraint("max_retries BETWEEN 0 AND 5", name="retries"),
        UniqueConstraint("workflow_type", "platform_id", name="uq_automation_jobs_type_platform"),
        Index("ix_automation_jobs_due", "state", "next_run_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workflow_type: Mapped[str] = mapped_column(String(40), nullable=False)
    platform_id: Mapped[int] = mapped_column(
        ForeignKey("platforms.id", ondelete="CASCADE"), nullable=False
    )
    state: Mapped[str] = mapped_column(String(16), nullable=False, default=JobState.PAUSED)
    interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_status: Mapped[str | None] = mapped_column(String(16))


class AutomationRun(Base):
    __tablename__ = "automation_runs"
    __table_args__ = (
        CheckConstraint(_in("status", JobRunStatus), name="status"),
        CheckConstraint(_in("trigger", RunTrigger), name="trigger"),
        # At most one running execution per job, enforced by the database.
        Index(
            "uq_automation_runs_one_running",
            "job_id",
            unique=True,
            postgresql_where=text("status = 'running'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("automation_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trigger: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=JobRunStatus.RUNNING)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    cancel_requested: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AutomationLog(Base):
    __tablename__ = "automation_logs"
    __table_args__ = (CheckConstraint("level IN ('info','warning','error')", name="level"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("automation_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
