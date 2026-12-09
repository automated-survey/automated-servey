from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.ai.provider import AIProvider, get_ai_provider
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.browser import (
    ApprovalDecision,
    ApprovalRead,
    BrowserStatus,
    PageTranslation,
    RunCreate,
    RunDetail,
    RunLogRead,
    RunRead,
    UrlCheck,
)
from app.services.assistant_service import AssistantService
from app.services.browser_service import BrowserService, Submit

router = APIRouter(prefix="/browser", tags=["browser"])


def get_submitter() -> Submit:
    # Imported lazily so the API works (and tests run) without starting worker threads.
    from app.browser.executor import get_executor

    return get_executor().submit


def get_service(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    submit: Annotated[Submit, Depends(get_submitter)],
) -> BrowserService:
    return BrowserService(db, settings, submit)


Service = Annotated[BrowserService, Depends(get_service)]


def _detail(service: BrowserService, run_id: int) -> RunDetail:
    run = service.get(run_id)
    return RunDetail(
        **RunRead.model_validate(run).model_dump(),
        logs=[RunLogRead.model_validate(x) for x in service.logs(run_id)],
        approvals=[ApprovalRead.model_validate(x) for x in service.approvals(run_id)],
    )


@router.get("/status", response_model=BrowserStatus)
def browser_status(service: Service) -> BrowserStatus:
    s = service.settings
    return BrowserStatus(
        enabled=s.browser_enabled,
        headless=s.browser_headless,
        allowed_hosts=s.browser_hosts,
        max_sessions=s.browser_max_sessions,
        active_runs=service.active_count(),
    )


@router.get("/check-url", response_model=UrlCheck)
def check_url(service: Service, url: str) -> UrlCheck:
    d = service.check_url(url)
    return UrlCheck(allowed=d.allowed, reason=d.reason)


@router.get("/runs", response_model=list[RunRead])
def list_runs(service: Service, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> list[RunRead]:
    return [RunRead.model_validate(r) for r in service.search(limit)]


@router.post("/runs", response_model=RunRead, status_code=status.HTTP_201_CREATED)
def create_run(service: Service, body: RunCreate) -> RunRead:
    return RunRead.model_validate(service.create(body.url, body.survey_id))


@router.get("/runs/{run_id}", response_model=RunDetail)
def get_run(service: Service, run_id: int) -> RunDetail:
    return _detail(service, run_id)


@router.post("/runs/{run_id}/cancel", response_model=RunRead)
def cancel_run(service: Service, run_id: int) -> RunRead:
    return RunRead.model_validate(service.cancel(run_id))


@router.delete("/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_run(service: Service, run_id: int) -> None:
    service.delete(run_id)


@router.get("/approvals", response_model=list[ApprovalRead])
def pending_approvals(service: Service) -> list[ApprovalRead]:
    return [ApprovalRead.model_validate(a) for a in service.pending_approvals()]


@router.post("/approvals/{approval_id}/approve", response_model=ApprovalRead)
def approve(
    service: Service, approval_id: int, body: ApprovalDecision | None = None
) -> ApprovalRead:
    selectors = body.selectors if body else None
    return ApprovalRead.model_validate(
        service.decide(approval_id, approve=True, selectors=selectors)
    )


@router.post("/approvals/{approval_id}/reject", response_model=ApprovalRead)
def reject(service: Service, approval_id: int) -> ApprovalRead:
    return ApprovalRead.model_validate(service.decide(approval_id, approve=False))


@router.post("/runs/{run_id}/translate", response_model=PageTranslation)
def translate_run_page(
    service: Service,
    run_id: int,
    db: Annotated[Session, Depends(get_db)],
    provider: Annotated[AIProvider | None, Depends(get_ai_provider)],
) -> PageTranslation:
    """Vietnamese translation and explanation of the questions on the run's survey page.
    Kept with the run, so asking again costs nothing."""
    return service.translate_page(run_id, AssistantService(db, provider))
