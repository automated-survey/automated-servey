"""Profile facts and consent. The user owns and controls every fact."""

from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ProfileFact, ProfileSettings, QuestionCategory
from app.schemas.profile import FactCreate, FactUpdate, ProfileSettingsUpdate
from app.services.errors import NotFoundError


class ProfileService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def settings(self) -> ProfileSettings:
        row = self.db.get(ProfileSettings, 1)
        if row is None:  # migration seeds it; recreate if someone deleted it
            row = ProfileSettings(id=1)
            self.db.add(row)
            self.db.commit()
            self.db.refresh(row)
        return row

    def update_settings(self, data: ProfileSettingsUpdate) -> ProfileSettings:
        row = self.settings()
        for key, value in data.model_dump(exclude_unset=True, exclude_none=True).items():
            setattr(row, key, value)
        self.db.commit()
        self.db.refresh(row)
        return row

    def list_facts(self, category: QuestionCategory | None = None) -> list[ProfileFact]:
        stmt = select(ProfileFact).order_by(ProfileFact.category, ProfileFact.label)
        if category is not None:
            stmt = stmt.where(ProfileFact.category == category.value)
        return list(self.db.scalars(stmt))

    def create_fact(self, data: FactCreate) -> ProfileFact:
        fact = ProfileFact(
            category=data.category.value,
            label=data.label,
            value=data.value,
            share_with_ai=data.share_with_ai,
            is_sensitive=data.is_sensitive,
            question_aliases=data.question_aliases,
            source="user",
        )
        self.db.add(fact)
        self.db.commit()
        self.db.refresh(fact)
        return fact

    def update_fact(self, fact_id: int, data: FactUpdate) -> ProfileFact:
        fact = self._get(fact_id)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        if "category" in changes:
            changes["category"] = changes["category"].value
        for key, value in changes.items():
            setattr(fact, key, value)
        if "value" in changes:
            fact.last_confirmed_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(fact)
        return fact

    def confirm_fact(self, fact_id: int) -> ProfileFact:
        fact = self._get(fact_id)
        fact.last_confirmed_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(fact)
        return fact

    def delete_fact(self, fact_id: int) -> None:
        self.db.delete(self._get(fact_id))
        self.db.commit()

    def shareable_facts(self, categories: Sequence[QuestionCategory]) -> list[ProfileFact]:
        """Facts the user allowed the AI to see. Empty unless the master switch is on."""
        if not self.settings().ai_profile_sharing:
            return []
        stmt = select(ProfileFact).where(
            ProfileFact.share_with_ai.is_(True), ProfileFact.is_active.is_(True)
        )
        if categories:
            stmt = stmt.where(ProfileFact.category.in_([c.value for c in categories]))
        return list(self.db.scalars(stmt.order_by(ProfileFact.id)))

    def _get(self, fact_id: int) -> ProfileFact:
        fact = self.db.get(ProfileFact, fact_id)
        if fact is None:
            raise NotFoundError("Profile fact not found")
        return fact
