from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.provider import AIProvider, get_ai_provider
from app.core.database import get_db
from app.schemas.assistant import (
    AssistantStatus,
    ClassificationResult,
    DraftRequest,
    DraftResponse,
    ExplanationResult,
    QuestionRequest,
    TranslateRequest,
    TranslationResult,
)
from app.services.assistant_service import AssistantService
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/assistant", tags=["assistant"])


def get_service(
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[AIProvider | None, Depends(get_ai_provider)],
) -> AssistantService:
    return AssistantService(db, provider)


Service = Annotated[AssistantService, Depends(get_service)]


@router.get("/status", response_model=AssistantStatus)
def status(
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[AIProvider | None, Depends(get_ai_provider)],
) -> AssistantStatus:
    return AssistantStatus(
        configured=provider is not None,
        model=provider.model if provider else None,
        profile_sharing_enabled=ProfileService(db).settings().ai_profile_sharing,
    )


@router.post("/translate", response_model=TranslationResult)
def translate(service: Service, body: TranslateRequest) -> TranslationResult:
    return service.translate(body.text)


@router.post("/explain", response_model=ExplanationResult)
def explain(service: Service, body: QuestionRequest) -> ExplanationResult:
    return service.explain(body)


@router.post("/classify", response_model=ClassificationResult)
def classify(service: Service, body: QuestionRequest) -> ClassificationResult:
    return service.classify(body)


@router.post("/draft", response_model=DraftResponse)
def draft(service: Service, body: DraftRequest) -> DraftResponse:
    return service.draft(body)
