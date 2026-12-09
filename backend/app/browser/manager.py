"""Launch and close isolated browser sessions.

Each run gets its own Playwright instance, browser process and fresh context (no shared
cookies, storage or cache between runs). Everything is closed in `close()`, which is safe to
call more than once and after a crash.
"""

import contextlib
import logging
import threading
from dataclasses import dataclass
from typing import Any

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

log = logging.getLogger("app.browser")


class BrowserUnavailableError(RuntimeError):
    """Playwright or the browser binary is missing, or too many sessions are open."""


@dataclass(frozen=True)
class BrowserOptions:
    executable_path: str = ""
    headless: bool = True
    nav_timeout_ms: float = 20_000
    max_sessions: int = 2


class BrowserSession:
    def __init__(self, manager: "BrowserManager", pw: Playwright, browser: Browser) -> None:
        self._manager = manager
        self._pw = pw
        self.browser = browser
        self.context: BrowserContext = browser.new_context(
            accept_downloads=False, java_script_enabled=True, service_workers="block"
        )
        self.context.set_default_timeout(manager.options.nav_timeout_ms)
        self.context.set_default_navigation_timeout(manager.options.nav_timeout_ms)
        self.page: Page = self.context.new_page()
        self.crashed = False
        self.page.on("crash", self._on_crash)
        browser.on("disconnected", self._on_crash)
        # Popups and new tabs are closed at once: the engine works in one tab only.
        self.context.on("page", self._close_popup)
        self._closed = False

    def _on_crash(self, *_: Any) -> None:
        self.crashed = True

    def _close_popup(self, page: Page) -> None:
        if page is not self.page:
            with contextlib.suppress(Exception):
                page.close()

    @property
    def alive(self) -> bool:
        return not self._closed and not self.crashed and self.browser.is_connected()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for step in (self.context.close, self.browser.close, self._pw.stop):
            try:
                step()
            except Exception as exc:  # noqa: BLE001 - cleanup must not raise
                log.debug("browser cleanup step failed: %s", exc)
        self._manager._release()

    def __enter__(self) -> "BrowserSession":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


class BrowserManager:
    def __init__(self, options: BrowserOptions) -> None:
        self.options = options
        self._lock = threading.Lock()
        self._open = 0

    @property
    def open_sessions(self) -> int:
        return self._open

    def _release(self) -> None:
        with self._lock:
            self._open = max(0, self._open - 1)

    def open(self) -> BrowserSession:
        with self._lock:
            if self._open >= self.options.max_sessions:
                raise BrowserUnavailableError(
                    f"{self._open} browser sessions are already open (limit "
                    f"{self.options.max_sessions})."
                )
            self._open += 1
        pw: Playwright | None = None
        try:
            pw = sync_playwright().start()
            browser = pw.chromium.launch(
                executable_path=self.options.executable_path or None,
                headless=self.options.headless,
            )
            return BrowserSession(self, pw, browser)
        except Exception as exc:
            if pw is not None:
                with contextlib.suppress(Exception):
                    pw.stop()
            self._release()
            raise BrowserUnavailableError(f"Could not start the browser: {exc}") from exc
