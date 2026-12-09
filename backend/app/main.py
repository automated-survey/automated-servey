"""Survey Hub FastAPI application."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import ApiTokenMiddleware, SecurityHeadersMiddleware
from app.services.errors import ServiceError


def _recover_browser_runs(logger: logging.Logger) -> None:
    """Runs left open by a crash or restart have lost their browser. Mark them failed."""
    from app.browser.store import recover_interrupted_runs
    from app.core.database import get_sessionmaker

    try:
        with get_sessionmaker()() as db:
            n = recover_interrupted_runs(db)
        if n:
            logger.warning("marked %d interrupted browser run(s) as failed", n)
    except Exception as exc:  # noqa: BLE001 - the API must start even if the DB is down
        logger.warning("could not check for interrupted browser runs: %s", exc)


def _start_automation(logger: logging.Logger, enabled: bool) -> None:
    """Recover interrupted runs, make sure every platform has its jobs, then start ticking."""
    from app.automation.runner import recover_interrupted
    from app.core.database import get_sessionmaker
    from app.services.automation_service import ensure_jobs

    try:
        with get_sessionmaker()() as db:
            if n := recover_interrupted(db):
                logger.warning("marked %d interrupted automation run(s) as failed", n)
            ensure_jobs(db)
    except Exception as exc:  # noqa: BLE001 - the API must start even if the DB is down
        logger.warning("automation startup checks skipped: %s", exc)
        return
    if enabled:
        from app.automation.engine import get_scheduler

        get_scheduler().start()


def _stop_automation() -> None:
    from app.automation.engine import get_scheduler

    if get_scheduler.cache_info().currsize:
        get_scheduler().shutdown()


def _stop_browser_executor() -> None:
    from app.browser.executor import get_executor

    if get_executor.cache_info().currsize:
        get_executor().shutdown()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    logger = logging.getLogger("app")

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        logger.info("starting %s (%s)", settings.app_name, settings.app_env)
        if settings.app_env == "production" and settings.secret_key == "change_me":
            logger.warning("SECRET_KEY is the default value; set a random one in .env")
        if not settings.api_token:
            logger.info("API_TOKEN is not set: keep the API bound to localhost")
        if settings.app_env != "test":  # tests manage their own database state
            _recover_browser_runs(logger)
            _start_automation(logger, settings.scheduler_enabled)
        yield
        logger.info("shutting down")
        _stop_browser_executor()
        _stop_automation()

    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        debug=settings.app_debug,
        lifespan=lifespan,
    )
    # Order: the last added runs first. CORS must answer preflights before the token check.
    if settings.api_token:
        app.add_middleware(ApiTokenMiddleware, token=settings.api_token)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(ServiceError)
    async def _service_error(_: Request, exc: ServiceError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    app.include_router(api_router)
    return app


app = create_app()
