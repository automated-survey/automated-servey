"""The process-wide scheduler instance, built lazily from settings."""

from functools import lru_cache

from app.adapters.registry import registry
from app.automation.runner import JobRunner
from app.automation.scheduler import AutomationScheduler
from app.core.config import get_settings
from app.core.database import get_sessionmaker


@lru_cache
def get_scheduler() -> AutomationScheduler:
    s = get_settings()
    sched = AutomationScheduler(
        get_sessionmaker(),
        JobRunner(get_sessionmaker(), registry),
        tick_seconds=s.scheduler_tick_seconds,
        workers=s.scheduler_workers,
    )
    sched.retention_days = s.retention_days
    return sched
