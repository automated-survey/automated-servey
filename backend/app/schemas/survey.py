from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any, Self

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models.survey import SurveySource, SurveyStatus
from app.schemas.platform import PlatformRead

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Currency = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=16, to_upper=True)
]
ExternalId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class _SurveyFields(BaseModel):
    description: str | None = None
    estimated_reward: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)] | None = None
    reward_currency: Currency | None = None
    estimated_duration_minutes: Annotated[int, Field(gt=0, le=24 * 60)] | None = None
    survey_url: AnyHttpUrl | None = None
    expires_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("expires_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("expires_at must include a timezone")
        return v


class SurveyCreate(_SurveyFields):
    platform_id: int
    title: Title
    external_id: ExternalId | None = None
    status: SurveyStatus = SurveyStatus.DISCOVERED
    source: SurveySource = SurveySource.MANUAL

    @model_validator(mode="after")
    def _reward_needs_currency(self) -> Self:
        if self.estimated_reward is not None and self.reward_currency is None:
            raise ValueError("reward_currency is required when estimated_reward is set")
        return self


class SurveyUpdate(BaseModel):
    """Partial update. Status changes go through the status endpoint, not here."""

    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    description: str | None = None
    external_id: ExternalId | None = None
    estimated_reward: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)] | None = None
    reward_currency: Currency | None = None
    estimated_duration_minutes: Annotated[int, Field(gt=0, le=24 * 60)] | None = None
    time_spent_minutes: Annotated[int, Field(ge=0, le=24 * 60)] | None = None
    survey_url: AnyHttpUrl | None = None
    expires_at: datetime | None = None
    metadata: dict[str, Any] | None = None


class StatusChange(BaseModel):
    status: SurveyStatus
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None


class SurveyEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: SurveyStatus | None
    to_status: SurveyStatus
    note: str | None
    actor: str
    created_at: datetime


class SurveyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform_id: int
    platform: PlatformRead
    external_id: str | None
    title: str
    description: str | None
    estimated_reward: Decimal | None
    reward_currency: str | None
    estimated_duration_minutes: int | None
    # Reward per estimated minute, in the survey's own currency. None when either is unknown.
    reward_per_minute: Decimal | None = None
    time_spent_minutes: int | None
    survey_url: str | None
    status: SurveyStatus
    allowed_next_statuses: list[SurveyStatus]
    discovered_at: datetime
    expires_at: datetime | None
    last_checked_at: datetime | None
    source: SurveySource
    metadata: dict[str, Any] = Field(validation_alias="extra")
    created_at: datetime
    updated_at: datetime


class SurveySort(StrEnum):
    DISCOVERED_AT = "discovered_at"
    REWARD = "estimated_reward"
    DURATION = "estimated_duration_minutes"
    REWARD_PER_MINUTE = "reward_per_minute"
    EXPIRES_AT = "expires_at"
    TITLE = "title"
    UPDATED_AT = "updated_at"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


class CurrencyAmount(BaseModel):
    currency: str
    amount: Decimal


class SurveySummary(BaseModel):
    total: int
    by_status: dict[SurveyStatus, int]
    platforms: int
    # Sum of estimated rewards for surveys that are open (not yet done or dead).
    # Estimates only; never confirmed income.
    open_estimated_rewards: list[CurrencyAmount]
    completed_estimated_rewards: list[CurrencyAmount]


class RecentSurveyEvent(SurveyEventRead):
    survey_id: int
    survey_title: str
    platform_name: str
