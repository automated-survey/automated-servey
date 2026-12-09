"""Survey platform registry (Phase 1 seed table)."""

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class Platform(TimestampMixin, Base):
    __tablename__ = "platforms"
    __table_args__ = (
        CheckConstraint(
            "integration_mode IN ('official_api','authorized_web','user_assisted','manual')",
            name="integration_mode",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(512))
    # official_api | authorized_web | user_assisted | manual
    integration_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="manual", server_default="manual"
    )
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    notes: Mapped[str | None] = mapped_column(Text)
    # Last result of the adapter's validate_connection(): manual | connected | not_connected | error
    connection_state: Mapped[str | None] = mapped_column(String(16))
    connection_detail: Mapped[str | None] = mapped_column(Text)
    connection_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
