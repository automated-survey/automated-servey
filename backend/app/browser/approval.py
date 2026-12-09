"""Pause a run until the user approves or rejects, the request expires, or the run is cancelled."""

import time
from collections.abc import Callable
from typing import Any

from app.browser.store import RunStore
from app.models import ApprovalStatus


class RunCancelledError(Exception):
    pass


class HumanApprovalService:
    def __init__(
        self,
        store: RunStore,
        timeout_seconds: float,
        poll_seconds: float = 0.5,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.store = store
        self.timeout_seconds = timeout_seconds
        self.poll_seconds = poll_seconds
        self._sleep = sleep
        self._clock = clock

    def ask(self, run_id: int, kind: str, summary: str, payload: dict[str, Any]) -> str:
        """Blocks. Returns approved, rejected or expired. Raises RunCancelledError on cancel."""
        return self.ask_detail(run_id, kind, summary, payload)[0]

    def ask_detail(
        self, run_id: int, kind: str, summary: str, payload: dict[str, Any]
    ) -> tuple[str, dict[str, Any]]:
        """Like `ask`, also returning the stored payload, which holds the user's choices."""
        approval_id = self.store.request_approval(
            run_id, kind, summary, payload, self.timeout_seconds
        )
        deadline = self._clock() + self.timeout_seconds
        while True:
            status = self.store.approval_status(approval_id)
            if status != ApprovalStatus.PENDING:
                return status, self.store.approval_payload(approval_id)
            if self.store.run_info(run_id).cancel_requested:
                self.store.expire_approval(approval_id)
                raise RunCancelledError()
            if self._clock() >= deadline:
                self.store.expire_approval(approval_id)
                return ApprovalStatus.EXPIRED, {}
            self._sleep(self.poll_seconds)
