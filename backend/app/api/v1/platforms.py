from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.repositories.survey_repository import SurveyRepository
from app.schemas.platform import PlatformRead

router = APIRouter(prefix="/platforms", tags=["platforms"])


@router.get("", response_model=list[PlatformRead])
def list_platforms(db: Annotated[Session, Depends(get_db)]) -> list[PlatformRead]:
    return [PlatformRead.model_validate(p) for p in SurveyRepository(db).list_platforms()]
