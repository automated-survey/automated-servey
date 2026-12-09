"""User-controlled profile: verified facts and AI-sharing consent."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, Text, func, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class QuestionCategory(StrEnum):
    DEMOGRAPHICS = "demographics"
    SHOPPING_BEHAVIOR = "shopping_behavior"
    PRODUCT_PREFERENCES = "product_preferences"
    BRAND_AWARENESS = "brand_awareness"
    LIFESTYLE = "lifestyle"
    PERSONAL_OPINIONS = "personal_opinions"
    EMPLOYMENT = "employment"
    HOUSEHOLD = "household"
    SENSITIVE = "sensitive"
    ELIGIBILITY = "eligibility"


def _cats() -> str:
    return "category IN (" + ",".join(f"'{c.value}'" for c in QuestionCategory) + ")"


class ProfileSettings(TimestampMixin, Base):
    """Single-row table (id = 1) with global consent switches."""

    __tablename__ = "profile_settings"
    __table_args__ = (CheckConstraint("id = 1", name="single_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    # Master switch: when false, no profile fact is ever sent to the AI provider.
    ai_profile_sharing: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    preferred_language: Mapped[str] = mapped_column(
        String(16), nullable=False, default="vi", server_default="vi"
    )


class ProfileFact(TimestampMixin, Base):
    """One fact the user has stated about themselves, with provenance."""

    __tablename__ = "profile_facts"
    __table_args__ = (CheckConstraint(_cats(), name="category"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    # Per-fact consent. Sensitive facts are never shared unless this is explicitly on.
    share_with_ai: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    is_sensitive: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    source: Mapped[str] = mapped_column(
        String(64), nullable=False, default="user", server_default="user"
    )
    last_confirmed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    # Other wordings of the same question, saved by the user, so autofill can recognise it.
    question_aliases: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )


class AIInteraction(Base):
    """Minimal metadata about AI calls. Never stores question text, answers or facts."""

    __tablename__ = "ai_interactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    input_chars: Mapped[int] = mapped_column(Integer, nullable=False)
    facts_shared: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    succeeded: Mapped[bool] = mapped_column(Boolean, nullable=False)
    error_type: Mapped[str | None] = mapped_column(String(64))
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
