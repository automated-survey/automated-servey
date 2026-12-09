from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import EarningStatus
from app.schemas.earnings import (
    EarningCreate,
    EarningRead,
    EarningsSummary,
    EarningUpdate,
    TransactionCreate,
    TransactionRead,
    TransactionUpdate,
)
from app.services.earnings_service import EarningsService

router = APIRouter(tags=["earnings"])


def get_service(db: Annotated[Session, Depends(get_db)]) -> EarningsService:
    return EarningsService(db)


Service = Annotated[EarningsService, Depends(get_service)]


@router.get("/earnings", response_model=list[EarningRead])
def list_earnings(
    service: Service,
    status_: Annotated[EarningStatus | None, Query(alias="status")] = None,
    platform_id: int | None = None,
    survey_id: int | None = None,
) -> list[EarningRead]:
    return [
        EarningRead.model_validate(e)
        for e in service.list_earnings(status_, platform_id, survey_id)
    ]


@router.get("/earnings/summary", response_model=EarningsSummary)
def earnings_summary(
    service: Service, months: Annotated[int, Query(ge=1, le=36)] = 12
) -> EarningsSummary:
    return service.summary(months)


@router.post("/earnings", response_model=EarningRead, status_code=status.HTTP_201_CREATED)
def create_earning(service: Service, body: EarningCreate) -> EarningRead:
    return EarningRead.model_validate(service.create_earning(body))


@router.patch("/earnings/{earning_id}", response_model=EarningRead)
def update_earning(service: Service, earning_id: int, body: EarningUpdate) -> EarningRead:
    return EarningRead.model_validate(service.update_earning(earning_id, body))


@router.post("/earnings/{earning_id}/confirm", response_model=EarningRead)
def confirm_earning(service: Service, earning_id: int) -> EarningRead:
    return EarningRead.model_validate(service.set_status(earning_id, EarningStatus.CONFIRMED))


@router.post("/earnings/{earning_id}/reverse", response_model=EarningRead)
def reverse_earning(service: Service, earning_id: int) -> EarningRead:
    return EarningRead.model_validate(service.set_status(earning_id, EarningStatus.REVERSED))


@router.delete("/earnings/{earning_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_earning(service: Service, earning_id: int) -> None:
    service.delete_earning(earning_id)


@router.get("/transactions", response_model=list[TransactionRead])
def list_transactions(service: Service, platform_id: int | None = None) -> list[TransactionRead]:
    return [TransactionRead.model_validate(t) for t in service.list_transactions(platform_id)]


@router.post("/transactions", response_model=TransactionRead, status_code=status.HTTP_201_CREATED)
def create_transaction(service: Service, body: TransactionCreate) -> TransactionRead:
    return TransactionRead.model_validate(service.create_transaction(body))


@router.patch("/transactions/{tx_id}", response_model=TransactionRead)
def update_transaction(service: Service, tx_id: int, body: TransactionUpdate) -> TransactionRead:
    return TransactionRead.model_validate(service.update_transaction(tx_id, body))


@router.delete("/transactions/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(service: Service, tx_id: int) -> None:
    service.delete_transaction(tx_id)
