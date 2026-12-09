import json
from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db, get_engine
from app.models import ProfileSettings
from app.services.errors import InvalidInputError
from app.services.privacy_service import DeleteScope, PrivacyService, vacuum

router = APIRouter(tags=["settings"])


class AppSettingsRead(BaseModel):
    app: dict[str, Any]
    security: dict[str, Any]
    ai: dict[str, Any]
    browser: dict[str, Any]
    scheduler: dict[str, Any]
    retention_days: int
    database_revision: str | None


class DeleteRequest(BaseModel):
    scope: DeleteScope
    confirm: Literal["DELETE"]


@router.get("/settings", response_model=AppSettingsRead)
def read_settings(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> AppSettingsRead:
    """Configuration overview. Says whether secrets are set; never returns them."""
    prefs = db.get(ProfileSettings, 1)
    rev = db.scalar(text("SELECT version_num FROM alembic_version"))
    return AppSettingsRead(
        app={"name": settings.app_name, "version": settings.app_version, "env": settings.app_env},
        security={
            "api_token_set": bool(settings.api_token),
            "secret_key_is_default": settings.secret_key == "change_me",
            "allowed_hosts": settings.trusted_hosts,
            "cors_origins": settings.cors_origins,
        },
        ai={
            "configured": bool(settings.anthropic_api_key),
            "model": settings.anthropic_model,
            "profile_sharing": bool(prefs and prefs.ai_profile_sharing),
        },
        browser={
            "enabled": settings.browser_enabled,
            "headless": settings.browser_headless,
            "allowed_hosts": settings.browser_hosts,
        },
        scheduler={
            "enabled": settings.scheduler_enabled,
            "tick_seconds": settings.scheduler_tick_seconds,
        },
        retention_days=settings.retention_days,
        database_revision=rev,
    )


@router.get("/privacy/summary", response_model=dict[str, int])
def privacy_summary(db: Annotated[Session, Depends(get_db)]) -> dict[str, int]:
    return PrivacyService(db).summary()


@router.get("/privacy/export")
def privacy_export(db: Annotated[Session, Depends(get_db)]) -> Response:
    body = json.dumps(PrivacyService(db).export(), default=str, ensure_ascii=False, indent=2)
    return Response(
        body,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="survey-hub-export.json"'},
    )


@router.post("/privacy/delete", response_model=dict[str, int])
def privacy_delete(
    body: DeleteRequest,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    tasks: BackgroundTasks,
) -> dict[str, int]:
    counts = PrivacyService(db).delete(body.scope)
    if settings.app_env != "test":
        tasks.add_task(vacuum, get_engine())
    return counts


@router.post("/privacy/purge", response_model=dict[str, int])
def privacy_purge(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, int]:
    if settings.retention_days < 1:  # pragma: no cover - guarded by Settings
        raise InvalidInputError("retention_days must be at least 1")
    return PrivacyService(db).purge_expired(settings.retention_days)
