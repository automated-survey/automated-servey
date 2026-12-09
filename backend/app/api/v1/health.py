import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import check_database, get_db
from app.schemas.health import ComponentStatus, HealthResponse

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/health", response_model=HealthResponse)
def health(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> HealthResponse:
    try:
        check_database(db)
        db_status = ComponentStatus(status="ok")
    except SQLAlchemyError as exc:
        logger.warning("database health check failed: %s", exc.__class__.__name__)
        db_status = ComponentStatus(status="error", detail="database unreachable")

    overall = "ok" if db_status.status == "ok" else "degraded"
    if overall != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status=overall,
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        components={"api": ComponentStatus(status="ok"), "database": db_status},
    )
