"""Create, inspect and control browser assistant runs. The work itself happens in app.browser."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.browser.policy import PolicyDecision, UrlPolicy
from app.core.config import Settings
from app.models import (
    FINISHED_RUN_STATUSES,
    ApprovalKind,
    ApprovalStatus,
    BrowserApproval,
    BrowserRun,
    BrowserRunLog,
    RunStatus,
    Survey,
)
from app.schemas.browser import PageTranslation

if TYPE_CHECKING:
    from app.services.assistant_service import AssistantService
from app.services.errors import ConflictError, InvalidInputError, NotFoundError, ServiceError


class BrowserDisabledError(ServiceError):
    status_code = 503


Submit = Callable[[int], object]

_UNFINISHED = [s.value for s in RunStatus if s not in FINISHED_RUN_STATUSES]


class BrowserService:
    def __init__(self, db: Session, settings: Settings, submit: Submit) -> None:
        self.db = db
        self.settings = settings
        self.submit = submit
        self.policy = UrlPolicy(settings.browser_hosts)

    def check_url(self, url: str) -> PolicyDecision:
        return self.policy.check(url)

    def active_count(self) -> int:
        q = select(func.count()).select_from(BrowserRun).where(BrowserRun.status.in_(_UNFINISHED))
        return int(self.db.scalar(q) or 0)

    def create(self, url: str, survey_id: int | None) -> BrowserRun:
        if not self.settings.browser_enabled:
            raise BrowserDisabledError("The browser assistant is turned off (BROWSER_ENABLED).")
        decision = self.policy.check(url)
        if not decision.allowed:
            raise InvalidInputError(decision.reason)
        if survey_id is not None and self.db.get(Survey, survey_id) is None:
            raise InvalidInputError("Unknown survey_id")
        if self.active_count() >= self.settings.browser_max_sessions:
            raise ConflictError(
                "Too many browser runs are open. Finish or cancel one first "
                f"(limit {self.settings.browser_max_sessions})."
            )
        run = BrowserRun(start_url=url.strip(), survey_id=survey_id, status=RunStatus.QUEUED)
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        self.submit(run.id)
        return run

    def search(self, limit: int) -> list[BrowserRun]:
        q = select(BrowserRun).order_by(BrowserRun.created_at.desc(), BrowserRun.id.desc())
        return list(self.db.scalars(q.limit(limit)))

    def get(self, run_id: int) -> BrowserRun:
        run = self.db.get(BrowserRun, run_id)
        if run is None:
            raise NotFoundError("Browser run not found")
        return run

    def logs(self, run_id: int) -> list[BrowserRunLog]:
        q = select(BrowserRunLog).where(BrowserRunLog.run_id == run_id).order_by(BrowserRunLog.id)
        return list(self.db.scalars(q))

    def approvals(self, run_id: int) -> list[BrowserApproval]:
        q = (
            select(BrowserApproval)
            .where(BrowserApproval.run_id == run_id)
            .order_by(BrowserApproval.id)
        )
        return list(self.db.scalars(q))

    def pending_approvals(self) -> list[BrowserApproval]:
        q = (
            select(BrowserApproval)
            .where(BrowserApproval.status == ApprovalStatus.PENDING)
            .order_by(BrowserApproval.id)
        )
        return list(self.db.scalars(q))

    def cancel(self, run_id: int) -> BrowserRun:
        run = self.get(run_id)
        if run.status in FINISHED_RUN_STATUSES:
            raise ConflictError("This run has already finished.")
        run.cancel_requested = True
        if run.status == RunStatus.QUEUED:
            run.status = RunStatus.CANCELLED
            run.step = "Cancelled before it started."
            run.finished_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(run)
        return run

    def decide(
        self, approval_id: int, approve: bool, selectors: list[str] | None = None
    ) -> BrowserApproval:
        a = self.db.get(BrowserApproval, approval_id)
        if a is None:
            raise NotFoundError("Approval request not found")
        if a.status != ApprovalStatus.PENDING:
            raise ConflictError(f"This request is already {a.status}.")
        now = datetime.now(UTC)
        if a.expires_at <= now:
            a.status = ApprovalStatus.EXPIRED
            a.decided_at = now
            self.db.commit()
            raise ConflictError("This request has expired.")
        if approve and selectors is not None:
            if a.kind != ApprovalKind.AUTOFILL:
                raise InvalidInputError("Only autofill requests take a field selection.")
            offered = {i.get("selector") for i in (a.payload or {}).get("items", [])}
            if not set(selectors) <= offered:
                raise InvalidInputError("You can only approve fields that were proposed.")
            # Reassign so the JSONB change is saved.
            a.payload = {**(a.payload or {}), "approved_selectors": list(dict.fromkeys(selectors))}
        a.status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
        a.decided_at = now
        self.db.commit()
        self.db.refresh(a)
        return a

    def translate_page(self, run_id: int, assistant: "AssistantService") -> PageTranslation:
        run = self.get(run_id)
        captured = dict(run.captured or {})
        questions = captured.get("questions") or []
        if not questions:
            raise InvalidInputError("This run has no survey questions to translate.")
        if captured.get("translations"):
            return PageTranslation.model_validate(captured["translations"])
        result = assistant.translate_page(questions)
        run.captured = {**captured, "translations": result.model_dump()}
        self.db.commit()
        return result

    def delete(self, run_id: int) -> None:
        run = self.get(run_id)
        if run.status not in FINISHED_RUN_STATUSES:
            raise ConflictError("Cancel the run before deleting it.")
        self.db.delete(run)
        self.db.commit()
