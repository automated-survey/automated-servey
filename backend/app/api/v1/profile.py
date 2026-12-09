from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import QuestionCategory
from app.schemas.profile import (
    FactCreate,
    FactRead,
    FactUpdate,
    ProfileSettingsRead,
    ProfileSettingsUpdate,
)
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/profile", tags=["profile"])


def get_service(db: Annotated[Session, Depends(get_db)]) -> ProfileService:
    return ProfileService(db)


Service = Annotated[ProfileService, Depends(get_service)]


@router.get("/settings", response_model=ProfileSettingsRead)
def get_settings(service: Service) -> ProfileSettingsRead:
    return ProfileSettingsRead.model_validate(service.settings())


@router.patch("/settings", response_model=ProfileSettingsRead)
def update_settings(service: Service, body: ProfileSettingsUpdate) -> ProfileSettingsRead:
    return ProfileSettingsRead.model_validate(service.update_settings(body))


@router.get("/facts", response_model=list[FactRead])
def list_facts(service: Service, category: QuestionCategory | None = None) -> list[FactRead]:
    return [FactRead.model_validate(f) for f in service.list_facts(category)]


@router.post("/facts", response_model=FactRead, status_code=status.HTTP_201_CREATED)
def create_fact(service: Service, body: FactCreate) -> FactRead:
    return FactRead.model_validate(service.create_fact(body))


@router.patch("/facts/{fact_id}", response_model=FactRead)
def update_fact(service: Service, fact_id: int, body: FactUpdate) -> FactRead:
    return FactRead.model_validate(service.update_fact(fact_id, body))


@router.post("/facts/{fact_id}/confirm", response_model=FactRead)
def confirm_fact(service: Service, fact_id: int) -> FactRead:
    return FactRead.model_validate(service.confirm_fact(fact_id))


@router.delete("/facts/{fact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_fact(service: Service, fact_id: int) -> None:
    service.delete_fact(fact_id)
