"""WorkflowRunner: one run = open one allowlisted page, read it, help where allowed, hand over.

The run never submits anything and never clicks on the page. See the package docstring.
"""

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from playwright.sync_api import Page

from app.browser.approval import HumanApprovalService, RunCancelledError
from app.browser.autofill import NEVER_FILL_TYPES, FillItem, fillable_questions, plan_autofill
from app.browser.detector import Detection, PageKind, SurveyPageDetector
from app.browser.inspector import PageInspector, capture_metadata
from app.browser.logger import AutomationLogger
from app.browser.manager import BrowserManager, BrowserSession, BrowserUnavailableError
from app.browser.navigation import (
    NavGuard,
    NavigationBlockedError,
    NavigationFailedError,
    NavigationService,
)
from app.browser.store import RunStore
from app.models import ApprovalKind, ApprovalStatus, RunStatus

MAX_USER_PAUSES = 3

USER_STEP_TEXT = {
    PageKind.CAPTCHA: "This page asks for human verification. Complete it yourself in the "
    "browser window, then press Continue. Survey Hub never solves or bypasses CAPTCHAs.",
    PageKind.LOGIN: "This page asks you to sign in. Sign in yourself in the browser window, "
    "then press Continue. Survey Hub never stores or types your password.",
    PageKind.ELIGIBILITY: "This page asks you to make a declaration or give consent. Read it "
    "and answer it yourself in the browser window, then press Continue.",
}


class RunTimeoutError(Exception):
    pass


class BrowserCrashedError(Exception):
    pass


class WorkflowRunner:
    def __init__(
        self,
        store: RunStore,
        manager: BrowserManager,
        navigation: NavigationService,
        approvals: HumanApprovalService,
        *,
        headless: bool,
        run_timeout_seconds: float,
        inspector: PageInspector | None = None,
        detector: SurveyPageDetector | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.store = store
        self.manager = manager
        self.navigation = navigation
        self.approvals = approvals
        self.headless = headless
        self.run_timeout_seconds = run_timeout_seconds
        self.inspector = inspector or PageInspector()
        self.detector = detector or SurveyPageDetector()
        self._clock = clock

    # -- state helpers -------------------------------------------------------------------

    def _finish(self, run_id: int, status: RunStatus, step: str, error: str | None = None) -> None:
        self.store.update(
            run_id, status=status, step=step, error=error, finished_at=datetime.now(UTC)
        )

    def _check(self, run_id: int, session: BrowserSession, deadline: float) -> None:
        if self.store.run_info(run_id).cancel_requested:
            raise RunCancelledError()
        if self._clock() > deadline:
            raise RunTimeoutError()
        if not session.alive:
            raise BrowserCrashedError()

    # -- entry point -----------------------------------------------------------------------

    def run(self, run_id: int) -> None:
        log = AutomationLogger(self.store, run_id)
        info = self.store.run_info(run_id)
        if info.cancel_requested:
            self._finish(run_id, RunStatus.CANCELLED, "Cancelled before it started.")
            return
        decision = self.navigation.policy.check(info.start_url)
        if not decision.allowed:
            log.warning("Blocked by the URL policy", {"reason": decision.reason})
            self._finish(run_id, RunStatus.BLOCKED, "Not on the allowlist.", decision.reason)
            return

        self.store.update(
            run_id, status=RunStatus.RUNNING, step="Starting browser", started_at=datetime.now(UTC)
        )
        deadline = self._clock() + self.run_timeout_seconds
        try:
            with self.manager.open() as session:
                log.info("Browser session opened", {"headless": self.headless})
                self._drive(run_id, session, info.start_url, deadline, log)
        except RunCancelledError:
            log.info("Run cancelled by you")
            self._finish(run_id, RunStatus.CANCELLED, "Cancelled.")
        except NavigationBlockedError as exc:
            log.warning("Stopped: page not allowed", {"reason": str(exc)})
            self._finish(
                run_id, RunStatus.BLOCKED, "Stopped on a page that is not allowed.", str(exc)
            )
        except NavigationFailedError as exc:
            log.error("Navigation failed", {"error": str(exc)})
            self._finish(run_id, RunStatus.FAILED, "Could not open the page.", str(exc))
        except BrowserUnavailableError as exc:
            log.error("Browser unavailable", {"error": str(exc)})
            self._finish(run_id, RunStatus.FAILED, "Browser unavailable.", str(exc))
        except BrowserCrashedError:
            log.error("Browser crashed or was closed")
            self._finish(
                run_id, RunStatus.FAILED, "Browser crashed.", "The browser closed unexpectedly."
            )
        except RunTimeoutError:
            log.error("Run timed out", {"limit_seconds": self.run_timeout_seconds})
            self._finish(run_id, RunStatus.FAILED, "Timed out.", "The run took too long.")
        except Exception as exc:  # noqa: BLE001 - any other failure ends the run cleanly
            log.error("Unexpected error", {"error": f"{type(exc).__name__}: {exc}"})
            self._finish(run_id, RunStatus.FAILED, "Failed.", f"{type(exc).__name__}: {exc}")

    # -- the workflow ------------------------------------------------------------------------

    def _drive(
        self,
        run_id: int,
        session: BrowserSession,
        url: str,
        deadline: float,
        log: AutomationLogger,
    ) -> None:
        page = session.page
        guard = self.navigation.guard(page)
        self.store.update(run_id, step="Opening page")
        nav = self.navigation.open(page, url, guard)
        log.info(
            "Opened page", {"url": nav.url, "status": nav.http_status, "attempts": nav.attempts}
        )
        http_status = nav.http_status
        pauses = 0

        while True:
            self._check(run_id, session, deadline)
            snap = self.inspector.snapshot(page, http_status)
            det = self.detector.detect(snap)
            self.store.update(run_id, page_kind=det.kind.value, current_url=snap.url)
            log.info(
                f"Page looks like: {det.kind.value}", {"reasons": det.reasons, "url": snap.url}
            )

            if det.must_stop:
                self._finish(
                    run_id,
                    RunStatus.BLOCKED,
                    "The site restricts access. Stopped without retrying.",
                    "; ".join(det.reasons),
                )
                return

            if det.needs_user:
                pauses += 1
                if pauses > MAX_USER_PAUSES:
                    self._finish(
                        run_id, RunStatus.COMPLETED, "Handed over to you after repeated pauses."
                    )
                    return
                guard.engine_in_control = False
                try:
                    if not self._wait_for_user(run_id, det, log):
                        return
                finally:
                    guard.engine_in_control = True
                self.navigation.check_current(page)
                http_status = None  # the user navigated; no response object for that
                continue

            if det.kind is PageKind.SURVEY:
                self._assist_survey(run_id, page, snap, guard, log)
                return

            if det.kind is PageKind.COMPLETE:
                self.store.update(run_id, captured=capture_metadata(snap))
                self._finish(run_id, RunStatus.COMPLETED, "This is the survey's end page.")
                return

            self._finish(run_id, RunStatus.COMPLETED, "No survey detected on this page.")
            return

    def _wait_for_user(self, run_id: int, det: Detection, log: AutomationLogger) -> bool:
        text = USER_STEP_TEXT[det.kind]
        if self.headless:
            text += (
                " This run is headless, so there is no window to act in. Stop the run, or set "
                "BROWSER_HEADLESS=false to get a visible window."
            )
        self.store.update(run_id, status=RunStatus.WAITING_FOR_USER, step=text)
        log.info("Waiting for you", {"page_kind": det.kind.value})
        result = self.approvals.ask(
            run_id, ApprovalKind.USER_ACTION, text, {"page_kind": det.kind.value}
        )
        if result == ApprovalStatus.APPROVED:
            self.store.update(run_id, status=RunStatus.RUNNING, step="Checking the page again")
            log.info("You chose to continue")
            return True
        if result == ApprovalStatus.REJECTED:
            log.info("You chose to stop")
            self._finish(run_id, RunStatus.CANCELLED, "Stopped by you.")
        else:
            log.warning("No answer in time")
            self._finish(
                run_id, RunStatus.FAILED, "Stopped: no answer in time.", "Approval expired."
            )
        return False

    def _assist_survey(
        self, run_id: int, page: Page, snap: Any, guard: NavGuard, log: AutomationLogger
    ) -> None:
        captured = capture_metadata(snap)
        log.info("Captured page metadata", captured)
        captured["questions"] = fillable_questions(snap)
        self.store.update(run_id, captured=captured, step="Reading the survey page")

        plan = plan_autofill(snap, self.store.autofill_facts())
        if not plan:
            log.info("No fields match your profile facts; nothing to fill")
        else:
            summary = (
                f"Fill {len(plan)} field(s) with your saved answers. Untick any you want to "
                "answer differently. Nothing is submitted."
            )
            self.store.update(run_id, status=RunStatus.WAITING_FOR_USER, step=summary)
            result, decided = self.approvals.ask_detail(
                run_id, ApprovalKind.AUTOFILL, summary, {"items": [i.to_dict() for i in plan]}
            )
            self.store.update(run_id, status=RunStatus.RUNNING)
            if result == ApprovalStatus.APPROVED:
                chosen = decided.get("approved_selectors")
                if isinstance(chosen, list):  # the user approved some fields only
                    plan = [i for i in plan if i.selector in set(chosen)]
                filled = self._fill(page, plan, guard, log) if plan else 0
                log.info(f"Filled {filled} of {len(plan)} field(s)")
            else:
                log.info(f"Autofill {result}; nothing was filled")

        handover = "Answer the remaining questions and submit the survey yourself."
        if not self.headless:
            # Keep the window open while the user finishes. The engine does nothing meanwhile.
            text = f"Your turn. {handover} Press Done when you have finished."
            self.store.update(run_id, status=RunStatus.WAITING_FOR_USER, step=text)
            guard.engine_in_control = False
            self.approvals.ask(run_id, ApprovalKind.USER_ACTION, text, {"handover": True})
            guard.engine_in_control = True
        self._finish(run_id, RunStatus.COMPLETED, f"Handed over. {handover}")

    def _fill(
        self, page: Page, plan: list[FillItem], guard: NavGuard, log: AutomationLogger
    ) -> int:
        """Fill approved fields only. The guard blocks any submission the page triggers."""
        before = page.url
        already_blocked = len(guard.blocked_submissions)
        filled = 0
        for item in plan:
            if item.field_type in NEVER_FILL_TYPES:  # defence in depth
                continue
            try:
                loc = page.locator(item.selector)
                if item.field_type == "select":
                    loc.first.select_option(label=item.value)
                elif item.field_type == "radio":
                    idx = loc.evaluate_all(
                        "(els, v) => els.findIndex((e) => ((e.labels && e.labels[0] ? "
                        "e.labels[0].innerText : e.value) || '').trim() === v)",
                        item.value,
                    )
                    if idx < 0:
                        continue
                    loc.nth(idx).check()
                else:
                    loc.first.fill(item.value)
                filled += 1
            except Exception as exc:  # noqa: BLE001 - skip a field that cannot be filled
                log.warning(
                    "Could not fill a field", {"field": item.field_label, "error": str(exc)}
                )
        page.wait_for_timeout(300)  # let page scripts react before checking
        if len(guard.blocked_submissions) > already_blocked:
            log.warning(
                "Blocked a form submission triggered by the page",
                {"urls": guard.blocked_submissions[already_blocked:]},
            )
        if page.url != before:
            log.warning("The page changed address while filling", {"from": before, "to": page.url})
        return filled
