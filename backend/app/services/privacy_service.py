"""Data the user controls: what is stored, export, deletion and retention."""

import logging
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import Engine, delete, func, inspect, select, update
from sqlalchemy.orm import Session

from app.models import (
    AIInteraction,
    AutomationLog,
    AutomationRun,
    BrowserApproval,
    BrowserRun,
    BrowserRunLog,
    Earning,
    JobRunStatus,
    Notification,
    Platform,
    ProfileFact,
    ProfileSettings,
    Survey,
    SurveyEvent,
    Transaction,
)
from app.models.browser import FINISHED_RUN_STATUSES
from app.services.errors import ConflictError

log = logging.getLogger("app.privacy")


class DeleteScope(StrEnum):
    PROFILE = "profile"  # facts; AI sharing switched off
    AI_HISTORY = "ai_history"  # AI usage records (metadata only)
    BROWSER_HISTORY = "browser_history"  # finished browser runs, their logs, captured metadata
    AUTOMATION_HISTORY = "automation_history"  # finished workflow runs and logs
    NOTIFICATIONS = "notifications"
    SURVEYS = "surveys"  # surveys and their history (earnings stay, unlinked)
    EARNINGS = "earnings"  # rewards and transactions
    ALL = "all"


_COUNTED: dict[str, Any] = {
    "profile_facts": ProfileFact,
    "surveys": Survey,
    "survey_events": SurveyEvent,
    "earnings": Earning,
    "transactions": Transaction,
    "notifications": Notification,
    "ai_interactions": AIInteraction,
    "browser_runs": BrowserRun,
    "browser_run_logs": BrowserRunLog,
    "automation_runs": AutomationRun,
    "automation_logs": AutomationLog,
}


def _row(obj: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for attr in inspect(obj).mapper.column_attrs:
        v = getattr(obj, attr.key)
        out[attr.key] = v.isoformat() if isinstance(v, datetime) else v
    return out


class PrivacyService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def summary(self) -> dict[str, int]:
        return {
            name: int(self.db.scalar(select(func.count()).select_from(model)) or 0)
            for name, model in _COUNTED.items()
        }

    def export(self) -> dict[str, Any]:
        """Everything you entered or the app recorded about you, as JSON."""
        settings = self.db.get(ProfileSettings, 1)
        data: dict[str, Any] = {
            "exported_at": datetime.now(UTC).isoformat(),
            "format": "survey-hub-export/1",
            "profile_settings": _row(settings) if settings else None,
        }
        models: dict[str, Any] = {
            "platforms": Platform,
            "profile_facts": ProfileFact,
            "surveys": Survey,
            "survey_events": SurveyEvent,
            "earnings": Earning,
            "transactions": Transaction,
            "notifications": Notification,
            "ai_interactions": AIInteraction,
            "browser_runs": BrowserRun,
        }
        for name, model in models.items():
            data[name] = [_row(o) for o in self.db.scalars(select(model).order_by(model.id))]
        return data

    def delete(self, scope: DeleteScope) -> dict[str, int]:
        scopes = (
            [s for s in DeleteScope if s is not DeleteScope.ALL]
            if scope is DeleteScope.ALL
            else [scope]
        )
        if DeleteScope.BROWSER_HISTORY in scopes and self.db.scalar(
            select(func.count())
            .select_from(BrowserRun)
            .where(BrowserRun.status.not_in([s.value for s in FINISHED_RUN_STATUSES]))
        ):
            raise ConflictError("Stop the open browser runs first.")
        if DeleteScope.AUTOMATION_HISTORY in scopes and self.db.scalar(
            select(func.count())
            .select_from(AutomationRun)
            .where(AutomationRun.status == JobRunStatus.RUNNING)
        ):
            raise ConflictError("Wait for running workflows to finish, or stop them first.")

        counts: dict[str, int] = {}

        def rm(name: str, stmt: Any) -> None:
            res = self.db.execute(stmt)
            counts[name] = counts.get(name, 0) + int(getattr(res, "rowcount", 0) or 0)

        for s in scopes:
            if s is DeleteScope.PROFILE:
                rm("profile_facts", delete(ProfileFact))
                self.db.execute(update(ProfileSettings).values(ai_profile_sharing=False))
            elif s is DeleteScope.AI_HISTORY:
                rm("ai_interactions", delete(AIInteraction))
            elif s is DeleteScope.BROWSER_HISTORY:
                rm("browser_approvals", delete(BrowserApproval))
                rm("browser_run_logs", delete(BrowserRunLog))
                rm("browser_runs", delete(BrowserRun))
            elif s is DeleteScope.AUTOMATION_HISTORY:
                rm("automation_logs", delete(AutomationLog))
                rm("automation_runs", delete(AutomationRun))
            elif s is DeleteScope.NOTIFICATIONS:
                rm("notifications", delete(Notification))
            elif s is DeleteScope.SURVEYS:
                rm("survey_events", delete(SurveyEvent))
                rm("surveys", delete(Survey))
            elif s is DeleteScope.EARNINGS:
                rm("earnings", delete(Earning))
                rm("transactions", delete(Transaction))
        self.db.commit()
        log.info("user deleted data: %s", counts)
        return counts

    def purge_expired(self, retention_days: int) -> dict[str, int]:
        """Retention: drop logs, AI usage records and read notifications older than the limit,
        plus finished browser runs. Surveys, earnings and profile facts are never purged."""
        cutoff = datetime.now(UTC) - timedelta(days=retention_days)
        counts: dict[str, int] = {}

        def rm(name: str, stmt: Any) -> None:
            res = self.db.execute(stmt)
            counts[name] = int(getattr(res, "rowcount", 0) or 0)

        rm("automation_logs", delete(AutomationLog).where(AutomationLog.created_at < cutoff))
        rm(
            "automation_runs",
            delete(AutomationRun).where(
                AutomationRun.started_at < cutoff, AutomationRun.status != JobRunStatus.RUNNING
            ),
        )
        rm(
            "browser_runs",
            delete(BrowserRun).where(
                BrowserRun.created_at < cutoff,
                BrowserRun.status.in_([s.value for s in FINISHED_RUN_STATUSES]),
            ),
        )
        rm("ai_interactions", delete(AIInteraction).where(AIInteraction.created_at < cutoff))
        rm(
            "notifications",
            delete(Notification).where(
                Notification.read_at.is_not(None), Notification.created_at < cutoff
            ),
        )
        self.db.commit()
        return counts


def vacuum(engine: Engine) -> None:
    """Ask PostgreSQL to reclaim space held by deleted rows. Best effort; needs autocommit."""
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.exec_driver_sql("VACUUM")
    except Exception as exc:  # noqa: BLE001 - deletion already happened; vacuum is a bonus
        log.warning("VACUUM after deletion failed: %s", exc)
