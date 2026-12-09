from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.browser import ApprovalKind, ApprovalStatus, LogLevel, RunStatus


class RunCreate(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    survey_id: int | None = None


class RunLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    level: LogLevel
    message: str
    data: dict[str, Any] | None
    created_at: datetime


class ApprovalDecision(BaseModel):
    """For autofill: the fields the user ticked. Omit to approve every proposed field."""

    selectors: list[str] | None = Field(default=None, max_length=200)


class QuestionTranslation(BaseModel):
    index: int = Field(ge=0)
    question_vi: str
    options_vi: list[str] = Field(default_factory=list)
    explanation_vi: str


class PageTranslation(BaseModel):
    items: list[QuestionTranslation]


class ApprovalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: int
    kind: ApprovalKind
    summary: str
    payload: dict[str, Any] | None
    status: ApprovalStatus
    expires_at: datetime
    decided_at: datetime | None
    created_at: datetime


class RunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    start_url: str
    survey_id: int | None
    status: RunStatus
    step: str | None
    page_kind: str | None
    current_url: str | None
    captured: dict[str, Any] | None
    error: str | None
    cancel_requested: bool
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class RunDetail(RunRead):
    logs: list[RunLogRead]
    approvals: list[ApprovalRead]


class BrowserStatus(BaseModel):
    enabled: bool
    headless: bool
    allowed_hosts: list[str]
    max_sessions: int
    active_runs: int


class UrlCheck(BaseModel):
    allowed: bool
    reason: str
