"""Rewards and money movements. Estimates on surveys are never treated as income."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.platform import Platform


class EarningStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REVERSED = "reversed"


class TransactionType(StrEnum):
    REDEMPTION = "redemption"  # points exchanged for a voucher / cash
    WITHDRAWAL = "withdrawal"  # cash paid out
    ADJUSTMENT = "adjustment"  # manual correction (can be negative)


class TransactionStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


def _in(col: str, e: type[StrEnum]) -> str:
    return f"{col} IN (" + ",".join(f"'{v.value}'" for v in e) + ")"


class Earning(TimestampMixin, Base):
    __tablename__ = "earnings"
    __table_args__ = (
        CheckConstraint(_in("status", EarningStatus), name="status"),
        CheckConstraint("amount >= 0", name="amount_non_negative"),
        CheckConstraint(
            "(status = 'confirmed') = (confirmed_at IS NOT NULL)", name="confirmed_at_matches"
        ),
        # One reward record per survey.
        Index("uq_earnings_survey_id", "survey_id", unique=True),
        Index("ix_earnings_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    platform_id: Mapped[int] = mapped_column(
        ForeignKey("platforms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    survey_id: Mapped[int | None] = mapped_column(ForeignKey("surveys.id", ondelete="SET NULL"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    earned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(Text)

    platform: Mapped[Platform] = relationship(lazy="joined")


class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint(_in("type", TransactionType), name="type"),
        CheckConstraint(_in("status", TransactionStatus), name="status"),
        CheckConstraint("type = 'adjustment' OR amount > 0", name="amount_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    platform_id: Mapped[int] = mapped_column(
        ForeignKey("platforms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="completed")
    method: Mapped[str | None] = mapped_column(String(64))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    note: Mapped[str | None] = mapped_column(Text)

    platform: Mapped[Platform] = relationship(lazy="joined")
