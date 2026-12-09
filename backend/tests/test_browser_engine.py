"""The engine against the local test site, in a real headless Chromium.

Skipped when no browser can be launched, unless REQUIRE_BROWSER=1 (set in CI).
"""

import os
import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from app.browser.approval import HumanApprovalService
from app.browser.autofill import FactRef
from app.browser.manager import BrowserManager, BrowserOptions, BrowserUnavailableError
from app.browser.navigation import NavigationService
from app.browser.policy import UrlPolicy
from app.browser.runner import WorkflowRunner
from tests.fakes import MemoryRunStore
from testsite.server import SiteState, start

EXE = os.environ.get("BROWSER_EXECUTABLE_PATH", "")
OPTS = BrowserOptions(executable_path=EXE, headless=True, nav_timeout_ms=3000, max_sessions=2)


def _browser_ok() -> bool:
    try:
        BrowserManager(OPTS).open().close()
        return True
    except BrowserUnavailableError:
        return False


if not _browser_ok():
    if os.environ.get("REQUIRE_BROWSER") == "1":
        raise RuntimeError("REQUIRE_BROWSER=1 but Chromium could not be launched")
    pytest.skip("Chromium not available", allow_module_level=True)


@pytest.fixture(scope="module")
def site() -> Iterator[tuple[str, SiteState]]:
    server, state = start(0)
    yield f"http://127.0.0.1:{server.server_address[1]}", state
    server.shutdown()


FACTS = [
    FactRef(1, "City", "Hanoi"),
    FactRef(2, "Country", "Vietnam"),
    FactRef(3, "Household size", "3"),
    FactRef(4, "I confirm my answers are honest", "yes"),
]


def make_runner(
    store: MemoryRunStore,
    approval_timeout: float = 10,
    run_timeout: float = 30,
    retries: int = 0,
) -> WorkflowRunner:
    return WorkflowRunner(
        store,
        BrowserManager(OPTS),
        NavigationService(UrlPolicy(["127.0.0.1"]), retries=retries, backoff_seconds=0.05),
        HumanApprovalService(store, approval_timeout, poll_seconds=0.05),
        headless=True,
        run_timeout_seconds=run_timeout,
    )


def run_with_user(
    store: MemoryRunStore,
    runner: WorkflowRunner,
    answers: list[str],
    on_approval: Callable[[dict[str, Any]], None] | None = None,
) -> None:
    """Run in a thread; answer each approval in order, like the user in the UI would."""
    t = threading.Thread(target=runner.run, args=(1,))
    t.start()
    for ans in answers:
        end = time.monotonic() + 15
        while store.pending() is None and t.is_alive() and time.monotonic() < end:
            time.sleep(0.02)
        if store.pending() is None:
            break
        if on_approval:
            on_approval(store.pending() or {})
        store.decide(ans)
    t.join(30)
    assert not t.is_alive()


def messages(store: MemoryRunStore) -> list[str]:
    return [m for _, m, _ in store.logs]


def test_survey_autofill_after_approval_never_submits(site: tuple[str, SiteState]) -> None:
    base, state = site
    before = len(state.submissions)
    store = MemoryRunStore(f"{base}/survey", FACTS)
    seen: dict[str, Any] = {}
    run_with_user(store, make_runner(store), ["approved"], on_approval=seen.update)

    assert store.run["status"] == "completed"
    assert "submit the survey yourself" in store.run["step"]
    assert store.run["page_kind"] == "survey"
    assert store.run["captured"]["external_id"] == "T-100"
    assert store.run["captured"]["estimated_reward"] == "0.75"
    assert seen["kind"] == "autofill"
    filled = {i["field_label"]: i["value"] for i in seen["payload"]["items"]}
    # The declaration checkbox is never offered, even though a fact matches its label.
    assert filled == {
        "Country": "Vietnam",
        "City": "Hanoi",
        "How many people live in your household?": "3",
    }
    assert "Filled 3 of 3 field(s)" in messages(store)
    assert len(state.submissions) == before


def test_rejected_autofill_fills_nothing(site: tuple[str, SiteState]) -> None:
    base, _ = site
    store = MemoryRunStore(f"{base}/survey", FACTS)
    run_with_user(store, make_runner(store), ["rejected"])
    assert store.run["status"] == "completed"
    assert "Autofill rejected; nothing was filled" in messages(store)


def test_no_matching_facts_no_approval(site: tuple[str, SiteState]) -> None:
    base, _ = site
    store = MemoryRunStore(f"{base}/survey", [])
    make_runner(store).run(1)
    assert store.run["status"] == "completed" and store.approvals == []


def test_captcha_pauses_and_user_can_stop(site: tuple[str, SiteState]) -> None:
    base, _ = site
    store = MemoryRunStore(f"{base}/captcha", FACTS)
    run_with_user(store, make_runner(store), ["rejected"])
    assert store.approvals[0]["kind"] == "user_action"
    assert "never solves or bypasses CAPTCHAs" in store.approvals[0]["summary"]
    assert "headless" in store.approvals[0]["summary"]
    assert store.run["status"] == "cancelled"
    assert {"status": "waiting_for_user"}.items() <= next(
        h for h in store.history if h.get("status") == "waiting_for_user"
    ).items()


def test_captcha_continue_rechecks_and_gives_up_after_limit(site: tuple[str, SiteState]) -> None:
    base, _ = site
    store = MemoryRunStore(f"{base}/captcha", [])
    run_with_user(store, make_runner(store), ["approved"] * 4)
    # The page still asks for verification each time; the engine never touches it.
    assert len(store.approvals) == 3
    assert store.run["status"] == "completed"
    assert "repeated pauses" in store.run["step"]


@pytest.mark.parametrize(("path", "kind"), [("login", "login"), ("consent", "eligibility")])
def test_login_and_declarations_hand_over(
    site: tuple[str, SiteState], path: str, kind: str
) -> None:
    base, state = site
    before = len(state.submissions)
    store = MemoryRunStore(f"{base}/{path}", FACTS)
    run_with_user(store, make_runner(store), ["rejected"])
    assert store.run["page_kind"] == kind
    assert store.approvals[0]["kind"] == "user_action"
    assert len(state.submissions) == before


def test_restricted_page_stops(site: tuple[str, SiteState]) -> None:
    base, _ = site
    store = MemoryRunStore(f"{base}/restricted")
    make_runner(store).run(1)
    assert store.run["status"] == "blocked"
    assert "HTTP 403" in store.run["error"]


def test_off_allowlist_start_and_redirect(site: tuple[str, SiteState]) -> None:
    base, _ = site
    store = MemoryRunStore("https://example.com/")
    make_runner(store).run(1)
    assert store.run["status"] == "blocked" and store.run.get("started_at") is None

    store2 = MemoryRunStore(f"{base}/redirect-out")
    make_runner(store2).run(1)
    assert store2.run["status"] == "blocked"
    assert "allowlist" in store2.run["error"]


def test_autosubmitting_page_is_blocked_during_fill(site: tuple[str, SiteState]) -> None:
    base, state = site
    before = len(state.submissions)
    store = MemoryRunStore(f"{base}/autosubmit", FACTS)
    run_with_user(store, make_runner(store), ["approved"])
    assert len(state.submissions) == before
    assert "Blocked a form submission triggered by the page" in messages(store)


def test_timeout_and_retry_limit(site: tuple[str, SiteState]) -> None:
    base, _ = site
    store = MemoryRunStore(f"{base}/slow")
    make_runner(store, retries=1).run(1)
    assert store.run["status"] == "failed"
    assert "after 2 tries" in store.run["error"]


def test_unreachable_host_fails_cleanly() -> None:
    store = MemoryRunStore("http://127.0.0.1:9/")
    make_runner(store, retries=0).run(1)
    assert store.run["status"] == "failed"


def test_cancel_while_waiting(site: tuple[str, SiteState]) -> None:
    base, _ = site
    store = MemoryRunStore(f"{base}/login")
    runner = make_runner(store)
    t = threading.Thread(target=runner.run, args=(1,))
    t.start()
    end = time.monotonic() + 15
    while store.pending() is None and time.monotonic() < end:
        time.sleep(0.02)
    store.cancel_requested = True
    t.join(15)
    assert store.run["status"] == "cancelled"
    assert store.approvals[0]["status"] == "expired"


def test_approval_timeout(site: tuple[str, SiteState]) -> None:
    base, _ = site
    store = MemoryRunStore(f"{base}/login")
    make_runner(store, approval_timeout=0.3).run(1)
    assert store.run["status"] == "failed"
    assert store.approvals[0]["status"] == "expired"


def test_session_limit_and_cleanup() -> None:
    mgr = BrowserManager(BrowserOptions(executable_path=EXE, max_sessions=1))
    s = mgr.open()
    with pytest.raises(BrowserUnavailableError):
        mgr.open()
    s.close()
    s.close()  # idempotent
    assert mgr.open_sessions == 0
    mgr.open().close()


def test_crash_is_detected() -> None:
    mgr = BrowserManager(OPTS)
    s = mgr.open()
    s.browser.close()  # simulate the browser going away
    assert not s.alive
    s.close()
    assert mgr.open_sessions == 0


def test_saved_question_wording_and_partial_approval(site: tuple[str, SiteState]) -> None:
    """A fact saved for an earlier wording of the cups question is proposed for this page,
    marked as a similar match. The user ticks only that field, so only it is filled."""
    base, state = site
    before = len(state.submissions)
    facts = [
        *FACTS,
        FactRef(5, "Coffee per day", "2", ("How many cups of coffee do you usually drink a day?",)),
    ]
    store = MemoryRunStore(f"{base}/survey", facts)
    runner = make_runner(store)
    t = threading.Thread(target=runner.run, args=(1,))
    t.start()
    end = time.monotonic() + 15
    while store.pending() is None and time.monotonic() < end:
        time.sleep(0.02)
    pending = store.pending()
    assert pending is not None
    items = {i["field_label"]: i for i in pending["payload"]["items"]}
    cups = items["Question 4: How many cups of coffee do you drink per day?"]
    assert cups["match"] == "similar" and cups["value"] == "2"
    assert items["City"]["match"] == "exact"
    store.decide("approved", selectors=[cups["selector"]])
    t.join(30)
    assert not t.is_alive()

    assert "Filled 1 of 1 field(s)" in messages(store)
    questions = store.run["captured"]["questions"]
    labels = [q["label"] for q in questions]
    assert "City" in labels and "I confirm my answers are honest" not in labels  # checkbox
    assert len(state.submissions) == before
