from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.earnings import EarningStatus, TransactionStatus, TransactionType
from app.schemas.platform import PlatformRead

Currency = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=16, to_upper=True)
]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class EarningCreate(BaseModel):
    platform_id: int | None = None  # taken from the survey when survey_id is given
    survey_id: int | None = None
    amount: Money
    currency: Currency
    status: EarningStatus = EarningStatus.PENDING
    earned_at: datetime | None = None
    note: Note | None = None

    @model_validator(mode="after")
    def _needs_platform_or_survey(self) -> Self:
        if self.platform_id is None and self.survey_id is None:
            raise ValueError("Give platform_id or survey_id")
        if self.earned_at is not None and self.earned_at.tzinfo is None:
            raise ValueError("earned_at must include a timezone")
        return self


class EarningUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Money | None = None
    currency: Currency | None = None
    earned_at: datetime | None = None
    note: Note | None = None


class EarningRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform_id: int
    platform: PlatformRead
    survey_id: int | None
    amount: Decimal
    currency: str
    status: EarningStatus
    earned_at: datetime
    confirmed_at: datetime | None
    note: str | None
    created_at: datetime
    updated_at: datetime


class TransactionCreate(BaseModel):
    platform_id: int
    type: TransactionType
    amount: Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
    currency: Currency
    status: TransactionStatus = TransactionStatus.COMPLETED
    method: Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)] | None = None
    occurred_at: datetime | None = None
    note: Note | None = None

    @model_validator(mode="after")
    def _amount_rules(self) -> Self:
        if self.type is not TransactionType.ADJUSTMENT and self.amount <= 0:
            raise ValueError("amount must be greater than 0")
        if self.amount == 0:
            raise ValueError("amount cannot be 0")
        return self


class TransactionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TransactionStatus | None = None
    method: Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)] | None = None
    note: Note | None = None


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform_id: int
    platform: PlatformRead
    type: TransactionType
    amount: Decimal
    currency: str
    status: TransactionStatus
    method: str | None
    occurred_at: datetime
    note: str | None
    created_at: datetime


class CurrencyTotals(BaseModel):
    currency: str
    pending: Decimal
    confirmed: Decimal
    reversed: Decimal
    paid_out: Decimal = Field(description="Completed redemptions and withdrawals")
    adjustments: Decimal
    balance: Decimal = Field(description="confirmed - paid_out + adjustments")
    hours_on_confirmed: Decimal | None = Field(
        description="Hours logged on surveys with confirmed rewards; null if none logged"
    )
    per_hour: Decimal | None = Field(description="confirmed / hours; null if hours unknown")


class MonthPoint(BaseModel):
    month: str  # YYYY-MM
    currency: str
    confirmed: Decimal
    pending: Decimal


class EarningsSummary(BaseModel):
    totals: list[CurrencyTotals]
    monthly: list[MonthPoint]
