"""Workflow activity log: written to the run's log table and to the app log."""

import logging
from typing import Any

from app.browser.store import RunStore
from app.models import LogLevel

_py = logging.getLogger("app.browser")


class AutomationLogger:
    def __init__(self, store: RunStore, run_id: int) -> None:
        self.store = store
        self.run_id = run_id

    def _write(self, level: LogLevel, message: str, data: dict[str, Any] | None) -> None:
        _py.log(
            {"info": logging.INFO, "warning": logging.WARNING, "error": logging.ERROR}[level],
            "run %s: %s",
            self.run_id,
            message,
        )
        try:
            self.store.log(self.run_id, level.value, message, data)
        except Exception:  # noqa: BLE001 - logging must never break the run
            _py.exception("could not store run log")

    def info(self, message: str, data: dict[str, Any] | None = None) -> None:
        self._write(LogLevel.INFO, message, data)

    def warning(self, message: str, data: dict[str, Any] | None = None) -> None:
        self._write(LogLevel.WARNING, message, data)

    def error(self, message: str, data: dict[str, Any] | None = None) -> None:
        self._write(LogLevel.ERROR, message, data)
