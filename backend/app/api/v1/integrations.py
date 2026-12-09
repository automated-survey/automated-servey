from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.adapters.registry import AdapterRegistry, registry
from app.core.database import get_db
from app.schemas.adapters import (
    DiscoverResult,
    ImportFromRun,
    ImportOutcome,
    PlatformIntegration,
    PlatformUpdate,
)
from app.schemas.platform import PlatformRead
from app.services.adapter_service import AdapterService

router = APIRouter(tags=["integrations"])


def get_registry() -> AdapterRegistry:
    return registry


def get_service(
    db: Annotated[Session, Depends(get_db)],
    reg: Annotated[AdapterRegistry, Depends(get_registry)],
) -> AdapterService:
    return AdapterService(db, reg)


Service = Annotated[AdapterService, Depends(get_service)]


@router.patch("/platforms/{platform_id}", response_model=PlatformRead)
def update_platform(service: Service, platform_id: int, body: PlatformUpdate) -> PlatformRead:
    return PlatformRead.model_validate(service.update(platform_id, body))


@router.get("/platforms/{platform_id}/integration", response_model=PlatformIntegration)
def integration(service: Service, platform_id: int) -> PlatformIntegration:
    return service.integration(platform_id)


@router.post("/platforms/{platform_id}/validate", response_model=PlatformIntegration)
def validate(service: Service, platform_id: int) -> PlatformIntegration:
    return service.validate(platform_id)


@router.post("/platforms/{platform_id}/discover", response_model=DiscoverResult)
def discover(service: Service, platform_id: int) -> DiscoverResult:
    return service.discover(platform_id)


@router.post(
    "/browser/runs/{run_id}/import",
    response_model=ImportOutcome,
    status_code=status.HTTP_201_CREATED,
)
def import_run(service: Service, run_id: int, body: ImportFromRun) -> ImportOutcome:
    return ImportOutcome(
        survey_id=service.import_browser_run(run_id, body.platform_id), status="created"
    )
