"""Persistence the runner needs, behind a small interface so the engine can be tested alone."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.browser.autofill import FactRef
from app.models import (
    FINISHED_RUN_STATUSES,
    ApprovalStatus,
    BrowserApproval,
    BrowserRun,
    BrowserRunLog,
    NotificationKind,
    ProfileFact,
    RunStatus,
)
from app.services.notification_service import add_notification


@dataclass(frozen=True)
class RunInfo:
    id: int
    start_url: str
    status: str
    cancel_requested: bool


class RunStore(Protocol):
    def run_info(self, run_id: int) -> RunInfo: ...
    def update(self, run_id: int, **fields: Any) -> None: ...
    def log(self, run_id: int, level: str, message: str, data: dict[str, Any] | None) -> None: ...
    def request_approval(
        self, run_id: int, kind: str, summary: str, payload: dict[str, Any], timeout_s: float
    ) -> int: ...
    def approval_status(self, approval_id: int) -> str: ...
    def approval_payload(self, approval_id: int) -> dict[str, Any]: ...
    def expire_approval(self, approval_id: int) -> None: ...
    def autofill_facts(self) -> list[FactRef]: ...


class DbRunStore:
    """Short-lived sessions per call, so it is safe to use from a worker thread."""

    def __init__(self, make_session: sessionmaker[Session]) -> None:
        self._make = make_session

    def run_info(self, run_id: int) -> RunInfo:
        with self._make() as db:
            r = db.get(BrowserRun, run_id)
            if r is None:
                raise LookupError(f"run {run_id} not found")
            return RunInfo(r.id, r.start_url, r.status, r.cancel_requested)

    def update(self, run_id: int, **fields: Any) -> None:
        with self._make() as db:
            db.execute(update(BrowserRun).where(BrowserRun.id == run_id).values(**fields))
            status = fields.get("status")
            if status in (RunStatus.FAILED, RunStatus.BLOCKED):
                add_notification(
                    db,
                    NotificationKind.WORKFLOW_FAILURE,
                    f"Browser run {run_id} {status}",
                    fields.get("error") or fields.get("step"),
                    f"/browser?run={run_id}",
                )
            db.commit()

    def log(self, run_id: int, level: str, message: str, data: dict[str, Any] | None) -> None:
        with self._make() as db:
            db.add(BrowserRunLog(run_id=run_id, level=level, message=message, data=data))
            db.commit()

    def request_approval(
        self, run_id: int, kind: str, summary: str, payload: dict[str, Any], timeout_s: float
    ) -> int:
        with self._make() as db:
            a = BrowserApproval(
                run_id=run_id,
                kind=kind,
                summary=summary,
                payload=payload,
                status=ApprovalStatus.PENDING,
                expires_at=datetime.now(UTC) + timedelta(seconds=timeout_s),
            )
            db.add(a)
            add_notification(
                db,
                NotificationKind.APPROVAL_REQUIRED,
                "Browser assistant needs you",
                summary,
                f"/browser?run={run_id}",
            )
            db.commit()
            return a.id

    def approval_status(self, approval_id: int) -> str:
        with self._make() as db:
            a = db.get(BrowserApproval, approval_id)
            return a.status if a else ApprovalStatus.EXPIRED

    def approval_payload(self, approval_id: int) -> dict[str, Any]:
        with self._make() as db:
            a = db.get(BrowserApproval, approval_id)
            return dict(a.payload or {}) if a else {}

    def expire_approval(self, approval_id: int) -> None:
        with self._make() as db:
            db.execute(
                update(BrowserApproval)
                .where(
                    BrowserApproval.id == approval_id,
                    BrowserApproval.status == ApprovalStatus.PENDING,
                )
                .values(status=ApprovalStatus.EXPIRED, decided_at=datetime.now(UTC))
            )
            db.commit()

    def autofill_facts(self) -> list[FactRef]:
        # Active, non-sensitive facts the user stated. Each fill still needs approval.
        with self._make() as db:
            rows = db.scalars(
                select(ProfileFact).where(
                    ProfileFact.is_active.is_(True), ProfileFact.is_sensitive.is_(False)
                )
            )
            return [FactRef(f.id, f.label, f.value, tuple(f.question_aliases or ())) for f in rows]


def recover_interrupted_runs(db: Session) -> int:
    """After a restart, runs that were mid-flight have no browser any more. Mark them failed."""
    now = datetime.now(UTC)
    unfinished = [s.value for s in RunStatus if s not in FINISHED_RUN_STATUSES]
    res = db.execute(
        update(BrowserRun)
        .where(BrowserRun.status.in_(unfinished))
        .values(
            status=RunStatus.FAILED,
            error="Interrupted: the app restarted while this run was open.",
            finished_at=now,
        )
    )
    db.execute(
        update(BrowserApproval)
        .where(BrowserApproval.status == ApprovalStatus.PENDING)
        .values(status=ApprovalStatus.EXPIRED, decided_at=now)
    )
    db.commit()
    return int(getattr(res, "rowcount", 0) or 0)
