"""Survey records and their status history."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.platform import Platform


class SurveyStatus(StrEnum):
    DISCOVERED = "discovered"
    AVAILABLE = "available"
    IN_PROGRESS = "in_progress"
    AWAITING_USER_REVIEW = "awaiting_user_review"
    COMPLETED = "completed"
    REJECTED = "rejected"
    EXPIRED = "expired"
    UNAVAILABLE = "unavailable"


class SurveySource(StrEnum):
    MANUAL = "manual"
    ADAPTER = "adapter"
    IMPORT = "import"


def _in_list(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN (" + ",".join(f"'{v.value}'" for v in values) + ")"


class Survey(TimestampMixin, Base):
    __tablename__ = "surveys"
    __table_args__ = (
        CheckConstraint(_in_list("status", SurveyStatus), name="status"),
        CheckConstraint(_in_list("source", SurveySource), name="source"),
        CheckConstraint(
            "estimated_reward IS NULL OR estimated_reward >= 0", name="reward_non_negative"
        ),
        CheckConstraint(
            "estimated_reward IS NULL OR reward_currency IS NOT NULL", name="reward_has_currency"
        ),
        CheckConstraint(
            "estimated_duration_minutes IS NULL OR estimated_duration_minutes > 0",
            name="duration_positive",
        ),
        CheckConstraint(
            "time_spent_minutes IS NULL OR time_spent_minutes >= 0", name="time_spent_non_negative"
        ),
        # External IDs are unique within a platform when present (NULLs are distinct).
        Index("uq_surveys_platform_external_id", "platform_id", "external_id", unique=True),
        Index("ix_surveys_status", "status"),
        Index("ix_surveys_discovered_at", "discovered_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    platform_id: Mapped[int] = mapped_column(
        ForeignKey("platforms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    estimated_reward: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    reward_currency: Mapped[str | None] = mapped_column(String(16))
    estimated_duration_minutes: Mapped[int | None] = mapped_column(Integer)
    # Actual minutes the user spent, entered by the user. Used for earnings per hour.
    time_spent_minutes: Mapped[int | None] = mapped_column(Integer)
    survey_url: Mapped[str | None] = mapped_column(String(2048))
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SurveyStatus.DISCOVERED.value
    )
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SurveySource.MANUAL.value
    )
    # "metadata" is reserved on declarative classes, so the attribute is named `extra`.
    extra: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )

    platform: Mapped[Platform] = relationship(lazy="joined")
    events: Mapped[list["SurveyEvent"]] = relationship(
        back_populates="survey",
        order_by="SurveyEvent.created_at",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class SurveyEvent(Base):
    """Append-only status history. Rows are never updated."""

    __tablename__ = "survey_events"
    __table_args__ = (CheckConstraint(_in_list("to_status", SurveyStatus), name="to_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    survey_id: Mapped[int] = mapped_column(
        ForeignKey("surveys.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(32))
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    # Who caused the change: "user" now; adapters/workflows later.
    actor: Mapped[str] = mapped_column(String(32), nullable=False, default="user")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    survey: Mapped[Survey] = relationship(back_populates="events")


# Allowed status transitions. Terminal states have no outgoing edges.
ALLOWED_TRANSITIONS: dict[SurveyStatus, frozenset[SurveyStatus]] = {
    SurveyStatus.DISCOVERED: frozenset(
        {
            SurveyStatus.AVAILABLE,
            SurveyStatus.IN_PROGRESS,
            SurveyStatus.UNAVAILABLE,
            SurveyStatus.EXPIRED,
        }
    ),
    SurveyStatus.AVAILABLE: frozenset(
        {SurveyStatus.IN_PROGRESS, SurveyStatus.UNAVAILABLE, SurveyStatus.EXPIRED}
    ),
    SurveyStatus.IN_PROGRESS: frozenset(
        {
            SurveyStatus.AWAITING_USER_REVIEW,
            SurveyStatus.COMPLETED,
            SurveyStatus.REJECTED,
            SurveyStatus.UNAVAILABLE,
        }
    ),
    SurveyStatus.AWAITING_USER_REVIEW: frozenset(
        {SurveyStatus.IN_PROGRESS, SurveyStatus.COMPLETED, SurveyStatus.REJECTED}
    ),
    # A platform can reverse a completion later (e.g. quality check).
    SurveyStatus.COMPLETED: frozenset({SurveyStatus.REJECTED}),
    SurveyStatus.REJECTED: frozenset(),
    SurveyStatus.EXPIRED: frozenset(),
    SurveyStatus.UNAVAILABLE: frozenset({SurveyStatus.AVAILABLE}),
}


def can_transition(current: SurveyStatus, target: SurveyStatus) -> bool:
    return target in ALLOWED_TRANSITIONS[current]
