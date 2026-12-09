from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.adapters.base import Capability, ConnectionState, IntegrationMode


class IntegrationReportRead(BaseModel):
    summary: str
    official_api: str
    automation_terms: str
    checked_on: str
    sources: list[str]


class PlatformIntegration(BaseModel):
    platform_id: int
    adapter: str
    mode: IntegrationMode
    configured_mode: str
    verified_integration: bool
    capabilities: list[Capability]
    connection_state: ConnectionState | None
    connection_detail: str | None
    connection_checked_at: datetime | None
    report: IntegrationReportRead


class PlatformUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    integration_mode: IntegrationMode | None = None
    is_enabled: bool | None = None
    notes: str | None = None


class DiscoverResult(BaseModel):
    found: int
    created: list[int]
    duplicates: int
    unavailable: int


class ImportFromRun(BaseModel):
    platform_id: int


class ImportOutcome(BaseModel):
    survey_id: int
    status: Literal["created"]
