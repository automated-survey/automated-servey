"""Database access for surveys. No business rules here."""

from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Platform, Survey, SurveyEvent, SurveyStatus
from app.schemas.survey import SortOrder, SurveySort

# Reward per estimated minute. NULL when either side is unknown, so it sorts last.
RATE = Survey.estimated_reward / func.nullif(Survey.estimated_duration_minutes, 0)
OPEN_STATUSES = (SurveyStatus.DISCOVERED, SurveyStatus.AVAILABLE)


class SurveyFilters:
    def __init__(
        self,
        *,
        q: str | None = None,
        platform_ids: Sequence[int] = (),
        statuses: Sequence[SurveyStatus] = (),
        min_reward: Decimal | None = None,
        max_duration: int | None = None,
    ) -> None:
        self.q = q.strip() if q else None
        self.platform_ids = list(platform_ids)
        self.statuses = list(statuses)
        self.min_reward = min_reward
        self.max_duration = max_duration


def _apply_filters(stmt: Select[Survey], f: SurveyFilters) -> Select[Survey]:
    if f.q:
        like = f"%{f.q.replace('%', r'\%').replace('_', r'\_')}%"
        stmt = stmt.where(
            or_(
                Survey.title.ilike(like, escape="\\"),
                Survey.description.ilike(like, escape="\\"),
                Survey.external_id.ilike(like, escape="\\"),
            )
        )
    if f.platform_ids:
        stmt = stmt.where(Survey.platform_id.in_(f.platform_ids))
    if f.statuses:
        stmt = stmt.where(Survey.status.in_([s.value for s in f.statuses]))
    if f.min_reward is not None:
        stmt = stmt.where(Survey.estimated_reward >= f.min_reward)
    if f.max_duration is not None:
        stmt = stmt.where(Survey.estimated_duration_minutes <= f.max_duration)
    return stmt


class SurveyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, survey_id: int) -> Survey | None:
        return self.db.get(Survey, survey_id)

    def get_with_events(self, survey_id: int) -> Survey | None:
        stmt = select(Survey).where(Survey.id == survey_id).options(selectinload(Survey.events))
        return self.db.scalars(stmt).unique().one_or_none()

    def search(
        self,
        filters: SurveyFilters,
        sort: SurveySort,
        order: SortOrder,
        offset: int,
        limit: int,
    ) -> tuple[list[Survey], int]:
        base = _apply_filters(select(Survey), filters)
        total = self.db.scalar(select(func.count()).select_from(base.subquery())) or 0
        col = RATE if sort is SurveySort.REWARD_PER_MINUTE else getattr(Survey, sort.value)
        ordered = col.asc() if order is SortOrder.ASC else col.desc()
        stmt = base.order_by(ordered.nulls_last(), Survey.id.desc()).offset(offset).limit(limit)
        return list(self.db.scalars(stmt).unique()), total

    def best_open(self, limit: int) -> list[Survey]:
        now = func.now()
        stmt = (
            select(Survey)
            .where(
                Survey.status.in_([s.value for s in OPEN_STATUSES]),
                Survey.estimated_reward.is_not(None),
                Survey.estimated_duration_minutes.is_not(None),
                or_(Survey.expires_at.is_(None), Survey.expires_at > now),
            )
            .order_by(RATE.desc(), Survey.estimated_duration_minutes.asc(), Survey.id.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).unique())

    def find_by_external_id(self, platform_id: int, external_id: str) -> Survey | None:
        stmt = select(Survey).where(
            Survey.platform_id == platform_id, Survey.external_id == external_id
        )
        return self.db.scalars(stmt).first()

    def find_by_url(self, platform_id: int, url: str) -> Survey | None:
        stmt = select(Survey).where(Survey.platform_id == platform_id, Survey.survey_url == url)
        return self.db.scalars(stmt).first()

    def add(self, survey: Survey) -> Survey:
        self.db.add(survey)
        self.db.flush()
        return survey

    def add_event(self, event: SurveyEvent) -> None:
        self.db.add(event)

    def delete(self, survey: Survey) -> None:
        self.db.delete(survey)

    def platform_exists(self, platform_id: int) -> bool:
        return self.db.get(Platform, platform_id) is not None

    def count_by_status(self) -> dict[str, int]:
        rows = self.db.execute(select(Survey.status, func.count()).group_by(Survey.status))
        return {status: count for status, count in rows}

    def reward_totals(self, statuses: Sequence[SurveyStatus]) -> list[tuple[str, Decimal]]:
        stmt = (
            select(Survey.reward_currency, func.sum(Survey.estimated_reward))
            .where(
                Survey.status.in_([s.value for s in statuses]),
                Survey.estimated_reward.is_not(None),
            )
            .group_by(Survey.reward_currency)
            .order_by(Survey.reward_currency)
        )
        return [
            (cur, amt) for cur, amt in self.db.execute(stmt) if cur is not None and amt is not None
        ]

    def count_platforms(self) -> int:
        return self.db.scalar(select(func.count()).select_from(Platform)) or 0

    def list_platforms(self) -> list[Platform]:
        return list(self.db.scalars(select(Platform).order_by(Platform.name)))
