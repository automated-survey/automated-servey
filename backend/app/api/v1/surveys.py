from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import SurveyStatus
from app.repositories.survey_repository import SurveyFilters
from app.schemas.common import ErrorDetail, Page
from app.schemas.survey import (
    RecentSurveyEvent,
    SortOrder,
    StatusChange,
    SurveyCreate,
    SurveyEventRead,
    SurveyRead,
    SurveySort,
    SurveySummary,
    SurveyUpdate,
)
from app.services.survey_service import SurveyService

router = APIRouter(prefix="/surveys", tags=["surveys"])
ERRORS: dict[int | str, dict[str, object]] = {
    404: {"model": ErrorDetail},
    409: {"model": ErrorDetail},
    422: {"model": ErrorDetail},
}


def get_service(db: Annotated[Session, Depends(get_db)]) -> SurveyService:
    return SurveyService(db)


Service = Annotated[SurveyService, Depends(get_service)]


@router.get("", response_model=Page[SurveyRead])
def list_surveys(
    service: Service,
    q: Annotated[str | None, Query(max_length=200)] = None,
    platform_id: Annotated[list[int], Query()] = [],  # noqa: B006
    status_: Annotated[list[SurveyStatus], Query(alias="status")] = [],  # noqa: B006
    min_reward: Annotated[Decimal | None, Query(ge=0)] = None,
    max_duration: Annotated[int | None, Query(gt=0)] = None,
    sort: SurveySort = SurveySort.DISCOVERED_AT,
    order: SortOrder = SortOrder.DESC,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[SurveyRead]:
    filters = SurveyFilters(
        q=q,
        platform_ids=platform_id,
        statuses=status_,
        min_reward=min_reward,
        max_duration=max_duration,
    )
    return service.search(filters, sort, order, page, page_size)


@router.get("/best", response_model=list[SurveyRead])
def best_surveys(
    service: Service, limit: Annotated[int, Query(ge=1, le=50)] = 5
) -> list[SurveyRead]:
    """Open surveys ranked by reward per estimated minute (each in its own currency)."""
    return service.best(limit)


@router.get("/summary", response_model=SurveySummary)
def survey_summary(service: Service) -> SurveySummary:
    return service.summary()


@router.get("/events/recent", response_model=list[RecentSurveyEvent])
def recent_events(
    service: Service, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> list[RecentSurveyEvent]:
    return service.recent_events(limit)


@router.post("", response_model=SurveyRead, status_code=status.HTTP_201_CREATED, responses=ERRORS)
def create_survey(service: Service, body: SurveyCreate) -> SurveyRead:
    return service.create(body)


@router.get("/{survey_id}", response_model=SurveyRead, responses=ERRORS)
def get_survey(service: Service, survey_id: int) -> SurveyRead:
    return service.get(survey_id)


@router.patch("/{survey_id}", response_model=SurveyRead, responses=ERRORS)
def update_survey(service: Service, survey_id: int, body: SurveyUpdate) -> SurveyRead:
    return service.update(survey_id, body)


@router.post("/{survey_id}/status", response_model=SurveyRead, responses=ERRORS)
def change_status(service: Service, survey_id: int, body: StatusChange) -> SurveyRead:
    return service.change_status(survey_id, body)


@router.get("/{survey_id}/events", response_model=list[SurveyEventRead], responses=ERRORS)
def survey_events(service: Service, survey_id: int) -> list[SurveyEventRead]:
    return service.events(survey_id)


@router.delete("/{survey_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS)
def delete_survey(service: Service, survey_id: int) -> None:
    service.delete(survey_id)
