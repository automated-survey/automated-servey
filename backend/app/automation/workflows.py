"""The four workflow types. Each takes a context and returns a result; they never submit or
answer anything, and they call a platform only through its adapter."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.base import (
    Availability,
    Capability,
    ConnectionState,
    PlatformAdapter,
)
from app.adapters.registry import AdapterRegistry
from app.models import (
    Notification,
    NotificationKind,
    Platform,
    Survey,
    SurveyStatus,
    WorkflowType,
)
from app.schemas.survey import StatusChange
from app.services.adapter_service import AdapterService
from app.services.notification_service import add_notification
from app.services.survey_service import SurveyService, reward_per_minute

OPEN_STATUSES = (SurveyStatus.DISCOVERED.value, SurveyStatus.AVAILABLE.value)


@dataclass(frozen=True)
class WorkflowResult:
    status: Literal["succeeded", "skipped"]
    summary: str


@dataclass
class WorkflowContext:
    db: Session
    platform: Platform
    adapter: PlatformAdapter
    registry: AdapterRegistry
    log: Callable[[str, str], None]  # (level, message)
    check: Callable[[], None]  # raises when cancelled or out of time


def _skip(ctx: WorkflowContext, what: str) -> WorkflowResult:
    msg = (
        f"Skipped: {ctx.platform.name} has no verified integration for {what}. Nothing was fetched."
    )
    ctx.log("info", msg)
    return WorkflowResult("skipped", msg)


def _best_of(ctx: WorkflowContext, ids: list[int]) -> str | None:
    """Names the new survey with the most reward per minute, if any can be ranked."""
    ranked = [
        (rate, s)
        for s in ctx.db.scalars(select(Survey).where(Survey.id.in_(ids)))
        if (rate := reward_per_minute(s)) is not None
    ]
    if not ranked:
        return None
    rate, best = max(ranked, key=lambda t: t[0])
    return f"Best: {best.title} ({rate.normalize():f} {best.reward_currency} per minute)"


def survey_discovery(ctx: WorkflowContext) -> WorkflowResult:
    if not ctx.adapter.supports(Capability.DISCOVER_SURVEYS):
        return _skip(ctx, "survey discovery")
    ctx.check()
    r = AdapterService(ctx.db, ctx.registry).discover(ctx.platform.id)
    if r.created:
        add_notification(
            ctx.db,
            NotificationKind.NEW_SURVEY,
            f"{len(r.created)} new survey(s) on {ctx.platform.name}",
            _best_of(ctx, r.created),
            f"/surveys?platform_id={ctx.platform.id}",
        )
        ctx.db.commit()
    msg = (
        f"Found {r.found}: {len(r.created)} added, {r.duplicates} already known, "
        f"{r.unavailable} unavailable."
    )
    ctx.log("info", msg)
    return WorkflowResult("succeeded", msg)


def connection_health_check(ctx: WorkflowContext) -> WorkflowResult:
    ctx.check()
    info = AdapterService(ctx.db, ctx.registry).validate(ctx.platform.id)
    detail = info.connection_detail or ""
    if info.connection_state == ConnectionState.ERROR:
        add_notification(
            ctx.db,
            NotificationKind.CONNECTION_ISSUE,
            f"{ctx.platform.name}: connection problem",
            detail,
            "/platforms",
        )
        ctx.db.commit()
        ctx.log("warning", detail)
    else:
        ctx.log("info", detail)
    return WorkflowResult("succeeded", f"{info.connection_state}: {detail}")


def _open_surveys(ctx: WorkflowContext) -> list[Survey]:
    q = select(Survey).where(
        Survey.platform_id == ctx.platform.id, Survey.status.in_(OPEN_STATUSES)
    )
    return list(ctx.db.scalars(q.order_by(Survey.id)))


EXPIRING_WINDOW = timedelta(hours=24)


def _alert_expiring(ctx: WorkflowContext, s: Survey, now: datetime) -> int:
    """One alert per survey, the first time it is seen closing within a day."""
    link = f"/surveys/{s.id}"
    already = ctx.db.scalar(
        select(Notification.id).where(
            Notification.kind == NotificationKind.SURVEY_EXPIRING.value, Notification.link == link
        )
    )
    if already is not None:
        return 0
    hours = max(1, int((s.expires_at - now).total_seconds() // 3600)) if s.expires_at else 0
    add_notification(
        ctx.db,
        NotificationKind.SURVEY_EXPIRING,
        f"Closes in about {hours} h: {s.title}",
        f"{ctx.platform.name}. Open it soon if you want to take it.",
        link,
    )
    ctx.db.commit()
    return 1


def survey_availability_check(ctx: WorkflowContext) -> WorkflowResult:
    """Expiry is checked from local data for every platform. Availability is asked from the
    platform only when its adapter supports survey details."""
    surveys = SurveyService(ctx.db)
    can_ask = ctx.adapter.supports(Capability.SURVEY_DETAILS)
    now = datetime.now(UTC)
    expired = gone = soon = 0
    open_surveys = _open_surveys(ctx)
    for s in open_surveys:
        ctx.check()
        if s.expires_at is not None and s.expires_at <= now:
            surveys.change_status(
                s.id,
                StatusChange(status=SurveyStatus.EXPIRED, note="Expiry time passed"),
                actor="automation",
            )
            expired += 1
            continue
        if s.expires_at is not None and s.expires_at <= now + EXPIRING_WINDOW:
            soon += _alert_expiring(ctx, s, now)
        if can_ask and s.external_id:
            try:
                details = ctx.adapter.get_survey_details(s.external_id)
            except LookupError:
                details = None
            if details is None or details.availability is Availability.UNAVAILABLE:
                surveys.change_status(
                    s.id,
                    StatusChange(status=SurveyStatus.UNAVAILABLE, note="Platform reports closed"),
                    actor="automation",
                )
                gone += 1
    how = "expiry and platform status" if can_ask else "expiry only (no verified integration)"
    msg = (
        f"Checked {len(open_surveys)} open survey(s) by {how}: {expired} expired, {gone} closed, "
        f"{soon} closing within a day."
    )
    ctx.log("info", msg)
    return WorkflowResult("succeeded", msg)


def data_sync(ctx: WorkflowContext) -> WorkflowResult:
    """Refresh known surveys' verified fields from the platform. Only fields the platform
    returns are updated; nothing is cleared."""
    if not ctx.adapter.supports(Capability.SURVEY_DETAILS):
        return _skip(ctx, "survey details")
    updated = 0
    targets = [s for s in _open_surveys(ctx) if s.external_id]
    for s in targets:
        ctx.check()
        try:
            d = ctx.adapter.get_survey_details(s.external_id or "")
        except LookupError:
            continue
        changes = {
            "estimated_reward": d.reward if d.currency else None,
            "reward_currency": d.currency if d.reward is not None else None,
            "estimated_duration_minutes": d.duration_minutes,
            "expires_at": d.expires_at,
        }
        changed = False
        for field, value in changes.items():
            if value is not None and getattr(s, field) != value:
                setattr(s, field, value)
                changed = True
        if changed:
            s.last_checked_at = datetime.now(UTC)
            updated += 1
    ctx.db.commit()
    msg = f"Synced {len(targets)} survey(s); {updated} updated."
    ctx.log("info", msg)
    return WorkflowResult("succeeded", msg)


Workflow = Callable[[WorkflowContext], WorkflowResult]

WORKFLOWS: dict[str, Workflow] = {
    WorkflowType.SURVEY_DISCOVERY: survey_discovery,
    WorkflowType.CONNECTION_HEALTH_CHECK: connection_health_check,
    WorkflowType.SURVEY_AVAILABILITY_CHECK: survey_availability_check,
    WorkflowType.DATA_SYNC: data_sync,
}

DEFAULT_INTERVALS: dict[str, int] = {
    WorkflowType.SURVEY_DISCOVERY: 60,
    WorkflowType.CONNECTION_HEALTH_CHECK: 360,
    WorkflowType.SURVEY_AVAILABILITY_CHECK: 60,
    WorkflowType.DATA_SYNC: 720,
}

# Which adapter capability makes a workflow do real work against the platform.
REQUIRED_CAPABILITY: dict[str, Capability | None] = {
    WorkflowType.SURVEY_DISCOVERY: Capability.DISCOVER_SURVEYS,
    WorkflowType.CONNECTION_HEALTH_CHECK: None,
    WorkflowType.SURVEY_AVAILABILITY_CHECK: None,
    WorkflowType.DATA_SYNC: Capability.SURVEY_DETAILS,
}
