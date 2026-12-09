"""Open allowlisted URLs with a timeout and a bounded number of retries."""

import logging
import time
from dataclasses import dataclass

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Request, Route

from app.browser.policy import UrlPolicy

log = logging.getLogger("app.browser")


class NavigationBlockedError(Exception):
    pass


class NavigationFailedError(Exception):
    pass


class NavGuard:
    """Network-level guard on the main frame of one page.

    - Navigation to a host off the allowlist is always aborted (covers redirects and links).
    - While the engine is in control, any non-GET navigation (a form submission) is aborted.
      It is lifted only while the user is acting in the window themselves.
    """

    def __init__(self, page: Page, policy: UrlPolicy) -> None:
        self.page = page
        self.policy = policy
        self.engine_in_control = True
        self.blocked_off_allowlist: list[str] = []
        self.blocked_submissions: list[str] = []
        page.route("**/*", self._handle)
        # Routes do not see redirect hops, so also watch requests. A redirect off the allowlist
        # is caught here and the page is sent to about:blank by NavigationService.open.
        page.on("request", self._watch)

    def _watch(self, req: Request) -> None:
        if (
            req.redirected_from is not None
            and req.is_navigation_request()
            and req.frame == self.page.main_frame
            and not self.policy.check(req.url).allowed
        ):
            self.blocked_off_allowlist.append(req.url)

    def _handle(self, route: Route) -> None:
        req = route.request
        if req.is_navigation_request() and req.frame == self.page.main_frame:
            if not self.policy.check(req.url).allowed:
                self.blocked_off_allowlist.append(req.url)
                route.abort("blockedbyclient")
                return
            if self.engine_in_control and req.method != "GET":
                self.blocked_submissions.append(req.url)
                route.abort("blockedbyclient")
                return
        route.fallback()


@dataclass(frozen=True)
class NavResult:
    url: str
    http_status: int | None
    attempts: int


class NavigationService:
    def __init__(self, policy: UrlPolicy, retries: int = 2, backoff_seconds: float = 0.5) -> None:
        self.policy = policy
        self.retries = retries
        self.backoff_seconds = backoff_seconds

    def guard(self, page: Page) -> NavGuard:
        return NavGuard(page, self.policy)

    def open(self, page: Page, url: str, guard: NavGuard | None = None) -> NavResult:
        decision = self.policy.check(url)
        if not decision.allowed:
            raise NavigationBlockedError(decision.reason)
        last: Exception | None = None
        for attempt in range(1, self.retries + 2):
            try:
                resp = page.goto(url, wait_until="domcontentloaded")
                # A redirect may have left the allowlist.
                final = self.policy.check(page.url)
                if not final.allowed:
                    page.goto("about:blank")
                    raise NavigationBlockedError(f"Redirected off the allowlist. {final.reason}")
                return NavResult(page.url, resp.status if resp else None, attempt)
            except NavigationBlockedError:
                raise
            except PlaywrightError as exc:
                if guard and guard.blocked_off_allowlist:
                    raise NavigationBlockedError(
                        "Redirected off the allowlist to "
                        f"{guard.blocked_off_allowlist[-1]}. Stopped."
                    ) from exc
                last = exc
                log.info("navigation attempt %d failed: %s", attempt, exc)
                if attempt <= self.retries:
                    time.sleep(self.backoff_seconds * attempt)
        raise NavigationFailedError(
            f"Could not open the page after {self.retries + 1} tries: {last}"
        )

    def check_current(self, page: Page) -> None:
        """Call after the user acted in the window: they may have navigated somewhere else."""
        decision = self.policy.check(page.url)
        if not decision.allowed:
            raise NavigationBlockedError(f"The page moved off the allowlist. {decision.reason}")
