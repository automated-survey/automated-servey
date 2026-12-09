"""Runs browser workflows on worker threads, isolated from the API's request handling."""

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from functools import lru_cache

from app.browser.approval import HumanApprovalService
from app.browser.manager import BrowserManager, BrowserOptions
from app.browser.navigation import NavigationService
from app.browser.policy import UrlPolicy
from app.browser.runner import WorkflowRunner
from app.browser.store import DbRunStore
from app.core.config import Settings, get_settings
from app.core.database import get_sessionmaker

log = logging.getLogger("app.browser")


def build_runner(settings: Settings, store: DbRunStore) -> WorkflowRunner:
    manager = BrowserManager(
        BrowserOptions(
            executable_path=settings.browser_executable_path,
            headless=settings.browser_headless,
            nav_timeout_ms=settings.browser_nav_timeout_seconds * 1000,
            max_sessions=settings.browser_max_sessions,
        )
    )
    return WorkflowRunner(
        store,
        manager,
        NavigationService(UrlPolicy(settings.browser_hosts), retries=settings.browser_nav_retries),
        HumanApprovalService(store, settings.browser_approval_timeout_seconds),
        headless=settings.browser_headless,
        run_timeout_seconds=settings.browser_run_timeout_seconds,
    )


class RunExecutor:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = DbRunStore(get_sessionmaker())
        self.runner = build_runner(settings, self.store)
        self.pool = ThreadPoolExecutor(
            max_workers=settings.browser_max_sessions, thread_name_prefix="browser-run"
        )

    def submit(self, run_id: int) -> Future[None]:
        def job() -> None:
            try:
                self.runner.run(run_id)
            except Exception:  # noqa: BLE001 - the runner already records failures
                log.exception("browser run %s crashed the worker", run_id)

        return self.pool.submit(job)

    def shutdown(self) -> None:
        self.pool.shutdown(wait=False, cancel_futures=True)


@lru_cache
def get_executor() -> RunExecutor:
    return RunExecutor(get_settings())
