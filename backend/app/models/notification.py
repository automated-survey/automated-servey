from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class NotificationKind(StrEnum):
    NEW_SURVEY = "new_survey"
    CONNECTION_ISSUE = "connection_issue"
    WORKFLOW_FAILURE = "workflow_failure"
    APPROVAL_REQUIRED = "approval_required"
    SURVEY_UNAVAILABLE = "survey_unavailable"
    REWARD_UPDATED = "reward_updated"
    RECORD_REWARD = "record_reward"
    SURVEY_EXPIRING = "survey_expiring"


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            "kind IN (" + ",".join(f"'{k.value}'" for k in NotificationKind) + ")", name="kind"
        ),
        Index("ix_notifications_unread", "read_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    # In-app path such as /surveys/12. Never an external URL.
    link: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
