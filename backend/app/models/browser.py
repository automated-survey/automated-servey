"""Browser assistant runs, their activity log and human approval requests."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    false,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_FOR_USER = "waiting_for_user"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"
    CANCELLED = "cancelled"


FINISHED_RUN_STATUSES = frozenset(
    {RunStatus.COMPLETED, RunStatus.BLOCKED, RunStatus.FAILED, RunStatus.CANCELLED}
)


class ApprovalKind(StrEnum):
    # Fill listed form fields with listed profile values. Never submits.
    AUTOFILL = "autofill"
    # The user did something themselves (signed in, solved a CAPTCHA) and wants the run to go on.
    USER_ACTION = "user_action"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class LogLevel(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


def _in(col: str, enum: type[StrEnum]) -> str:
    return f"{col} IN (" + ",".join(f"'{v.value}'" for v in enum) + ")"


class BrowserRun(TimestampMixin, Base):
    __tablename__ = "browser_runs"
    __table_args__ = (
        CheckConstraint(_in("status", RunStatus), name="status"),
        Index("ix_browser_runs_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    start_url: Mapped[str] = mapped_column(String(2000), nullable=False)
    survey_id: Mapped[int | None] = mapped_column(
        ForeignKey("surveys.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default=RunStatus.QUEUED)
    # Short human-readable description of where the run is right now.
    step: Mapped[str | None] = mapped_column(String(300))
    page_kind: Mapped[str | None] = mapped_column(String(32))
    current_url: Mapped[str | None] = mapped_column(String(2000))
    captured: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    cancel_requested: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BrowserRunLog(Base):
    __tablename__ = "browser_run_logs"
    __table_args__ = (CheckConstraint(_in("level", LogLevel), name="level"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("browser_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BrowserApproval(Base):
    __tablename__ = "browser_approvals"
    __table_args__ = (
        CheckConstraint(_in("kind", ApprovalKind), name="kind"),
        CheckConstraint(_in("status", ApprovalStatus), name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("browser_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    # Exactly what will happen if approved, e.g. the field -> value list for autofill.
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=ApprovalStatus.PENDING)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


__all__ = [
    "ApprovalKind",
    "ApprovalStatus",
    "BrowserApproval",
    "BrowserRun",
    "BrowserRunLog",
    "FINISHED_RUN_STATUSES",
    "LogLevel",
    "RunStatus",
]
