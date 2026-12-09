"""Survey use cases: create, update, status changes, duplicate detection."""

import logging
import math
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import NotificationKind, Platform, Survey, SurveyEvent, SurveyStatus, can_transition
from app.models.survey import ALLOWED_TRANSITIONS
from app.repositories.survey_repository import SurveyFilters, SurveyRepository
from app.schemas.common import Page
from app.schemas.survey import (
    CurrencyAmount,
    RecentSurveyEvent,
    SortOrder,
    StatusChange,
    SurveyCreate,
    SurveyEventRead,
    SurveyRead,
    SurveySort,
    SurveySummary,
    SurveyUpdate,
)
from app.services.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.notification_service import add_notification

logger = logging.getLogger(__name__)

OPEN_STATUSES = (
    SurveyStatus.DISCOVERED,
    SurveyStatus.AVAILABLE,
    SurveyStatus.IN_PROGRESS,
    SurveyStatus.AWAITING_USER_REVIEW,
)


def reward_per_minute(survey: Survey) -> Decimal | None:
    if survey.estimated_reward is None or not survey.estimated_duration_minutes:
        return None
    return (survey.estimated_reward / survey.estimated_duration_minutes).quantize(Decimal("0.0001"))


def to_read(survey: Survey) -> SurveyRead:
    data = SurveyRead.model_validate(
        {
            **{c: getattr(survey, c) for c in _READ_ATTRS},
            "platform": survey.platform,
            "extra": survey.extra,
            "reward_per_minute": reward_per_minute(survey),
            "allowed_next_statuses": sorted(
                ALLOWED_TRANSITIONS[SurveyStatus(survey.status)], key=list(SurveyStatus).index
            ),
        }
    )
    return data


_READ_ATTRS = (
    "id",
    "platform_id",
    "external_id",
    "title",
    "description",
    "estimated_reward",
    "reward_currency",
    "estimated_duration_minutes",
    "time_spent_minutes",
    "survey_url",
    "status",
    "discovered_at",
    "expires_at",
    "last_checked_at",
    "source",
    "created_at",
    "updated_at",
)


class SurveyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SurveyRepository(db)

    # ---- queries -------------------------------------------------------

    def search(
        self,
        filters: SurveyFilters,
        sort: SurveySort,
        order: SortOrder,
        page: int,
        page_size: int,
    ) -> Page[SurveyRead]:
        items, total = self.repo.search(filters, sort, order, (page - 1) * page_size, page_size)
        return Page[SurveyRead](
            items=[to_read(s) for s in items],
            total=total,
            page=page,
            page_size=page_size,
            pages=max(1, math.ceil(total / page_size)),
        )

    def get(self, survey_id: int) -> SurveyRead:
        return to_read(self._get_or_404(survey_id))

    def events(self, survey_id: int) -> list[SurveyEventRead]:
        survey = self.repo.get_with_events(survey_id)
        if survey is None:
            raise NotFoundError("Survey not found")
        return [SurveyEventRead.model_validate(e) for e in survey.events]

    def recent_events(self, limit: int) -> list[RecentSurveyEvent]:
        stmt = (
            select(SurveyEvent, Survey.title, Platform.name)
            .join(Survey, Survey.id == SurveyEvent.survey_id)
            .join(Platform, Platform.id == Survey.platform_id)
            .order_by(SurveyEvent.created_at.desc(), SurveyEvent.id.desc())
            .limit(limit)
        )
        return [
            RecentSurveyEvent(
                id=e.id,
                survey_id=e.survey_id,
                survey_title=title,
                platform_name=pname,
                from_status=SurveyStatus(e.from_status) if e.from_status else None,
                to_status=SurveyStatus(e.to_status),
                note=e.note,
                actor=e.actor,
                created_at=e.created_at,
            )
            for e, title, pname in self.db.execute(stmt)
        ]

    def best(self, limit: int) -> list[SurveyRead]:
        """Open surveys worth opening first: highest reward per estimated minute. Surveys
        without a reward or a duration cannot be ranked and are left out."""
        return [to_read(s) for s in self.repo.best_open(limit)]

    def summary(self) -> SurveySummary:
        counts = self.repo.count_by_status()
        return SurveySummary(
            total=sum(counts.values()),
            by_status={s: counts.get(s.value, 0) for s in SurveyStatus},
            platforms=self.repo.count_platforms(),
            open_estimated_rewards=[
                CurrencyAmount(currency=c, amount=a)
                for c, a in self.repo.reward_totals(OPEN_STATUSES)
            ],
            completed_estimated_rewards=[
                CurrencyAmount(currency=c, amount=a)
                for c, a in self.repo.reward_totals([SurveyStatus.COMPLETED])
            ],
        )

    # ---- commands ------------------------------------------------------

    def create(self, data: SurveyCreate) -> SurveyRead:
        if not self.repo.platform_exists(data.platform_id):
            raise InvalidInputError("Unknown platform_id")
        url = str(data.survey_url) if data.survey_url else None
        self._check_duplicate(data.platform_id, data.external_id, url, exclude_id=None)

        survey = Survey(
            platform_id=data.platform_id,
            external_id=data.external_id,
            title=data.title,
            description=data.description,
            estimated_reward=data.estimated_reward,
            reward_currency=data.reward_currency,
            estimated_duration_minutes=data.estimated_duration_minutes,
            survey_url=url,
            status=data.status.value,
            expires_at=data.expires_at,
            source=data.source.value,
            extra=data.metadata,
        )
        self.repo.add(survey)
        self.repo.add_event(
            SurveyEvent(
                survey_id=survey.id,
                from_status=None,
                to_status=survey.status,
                note=f"Created ({data.source.value})",
                actor="system" if data.source.value == "adapter" else "user",
            )
        )
        self._commit()
        self.db.refresh(survey)
        logger.info("survey created", extra={"extra_fields": {"survey_id": survey.id}})
        return to_read(survey)

    def update(self, survey_id: int, data: SurveyUpdate) -> SurveyRead:
        survey = self._get_or_404(survey_id)
        changes: dict[str, Any] = data.model_dump(exclude_unset=True)
        if "survey_url" in changes and changes["survey_url"] is not None:
            changes["survey_url"] = str(changes["survey_url"])
        if "title" in changes and changes["title"] is None:
            raise InvalidInputError("title cannot be empty")

        new_ext = changes.get("external_id", survey.external_id)
        new_url = changes.get("survey_url", survey.survey_url)
        self._check_duplicate(survey.platform_id, new_ext, new_url, exclude_id=survey.id)

        reward = changes.get("estimated_reward", survey.estimated_reward)
        currency = changes.get("reward_currency", survey.reward_currency)
        if reward is not None and currency is None:
            raise InvalidInputError("reward_currency is required when estimated_reward is set")

        for key, value in changes.items():
            setattr(survey, "extra" if key == "metadata" else key, value)
        self._commit()
        self.db.refresh(survey)
        return to_read(survey)

    def change_status(
        self, survey_id: int, change: StatusChange, actor: str = "user"
    ) -> SurveyRead:
        survey = self._get_or_404(survey_id)
        current = SurveyStatus(survey.status)
        if change.status == current:
            raise InvalidInputError(f"Survey is already {current.value}")
        if not can_transition(current, change.status):
            raise ConflictError(
                f"Cannot change status from {current.value} to {change.status.value}"
            )
        survey.status = change.status.value
        self.repo.add_event(
            SurveyEvent(
                survey_id=survey.id,
                from_status=current.value,
                to_status=change.status.value,
                note=change.note or None,
                actor=actor,
            )
        )
        self._notify_status(survey, change.status)
        self._commit()
        self.db.refresh(survey)
        return to_read(survey)

    def _notify_status(self, survey: Survey, status: SurveyStatus) -> None:
        link = f"/surveys/{survey.id}"
        if status is SurveyStatus.AWAITING_USER_REVIEW:
            add_notification(
                self.db,
                NotificationKind.APPROVAL_REQUIRED,
                f"Review needed: {survey.title}",
                "Check your answers, then submit the survey yourself.",
                link,
            )
        elif status is SurveyStatus.COMPLETED:
            add_notification(
                self.db,
                NotificationKind.RECORD_REWARD,
                f"Record the reward: {survey.title}",
                "Add the reward as pending until the platform confirms it.",
                link,
            )
        elif status in (SurveyStatus.EXPIRED, SurveyStatus.UNAVAILABLE):
            add_notification(
                self.db,
                NotificationKind.SURVEY_UNAVAILABLE,
                f"Survey {status.value}: {survey.title}",
                None,
                link,
            )

    def delete(self, survey_id: int) -> None:
        self.repo.delete(self._get_or_404(survey_id))
        self._commit()

    # ---- helpers -------------------------------------------------------

    def _get_or_404(self, survey_id: int) -> Survey:
        survey = self.repo.get(survey_id)
        if survey is None:
            raise NotFoundError("Survey not found")
        return survey

    def _check_duplicate(
        self, platform_id: int, external_id: str | None, url: str | None, exclude_id: int | None
    ) -> None:
        if external_id:
            dup = self.repo.find_by_external_id(platform_id, external_id)
            if dup is not None and dup.id != exclude_id:
                raise ConflictError(
                    f"Duplicate: survey #{dup.id} already has this external ID on this platform"
                )
        if url:
            dup = self.repo.find_by_url(platform_id, url)
            if dup is not None and dup.id != exclude_id:
                raise ConflictError(
                    f"Duplicate: survey #{dup.id} already has this URL on this platform"
                )

    def _commit(self) -> None:
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            # Race with a concurrent insert, or a DB constraint we did not pre-check.
            raise ConflictError("Conflicts with an existing survey or a data rule") from exc
