"""Reward records and payouts. Only user-confirmed rewards count as income."""

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Earning,
    EarningStatus,
    NotificationKind,
    Platform,
    Survey,
    SurveyStatus,
    Transaction,
    TransactionStatus,
    TransactionType,
)
from app.schemas.earnings import (
    CurrencyTotals,
    EarningCreate,
    EarningsSummary,
    EarningUpdate,
    MonthPoint,
    TransactionCreate,
    TransactionUpdate,
)
from app.services.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.notification_service import add_notification

ZERO = Decimal("0")


def _money(v: Decimal) -> str:
    return f"{v:.2f}"


REWARDABLE_STATUSES = frozenset({SurveyStatus.COMPLETED.value, SurveyStatus.REJECTED.value})


class EarningsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ---- earnings --------------------------------------------------------

    def list_earnings(
        self,
        status: EarningStatus | None = None,
        platform_id: int | None = None,
        survey_id: int | None = None,
    ) -> list[Earning]:
        stmt = select(Earning).order_by(Earning.earned_at.desc(), Earning.id.desc())
        if status:
            stmt = stmt.where(Earning.status == status.value)
        if platform_id:
            stmt = stmt.where(Earning.platform_id == platform_id)
        if survey_id:
            stmt = stmt.where(Earning.survey_id == survey_id)
        return list(self.db.scalars(stmt).unique())

    def create_earning(self, data: EarningCreate) -> Earning:
        platform_id = data.platform_id
        if data.survey_id is not None:
            survey = self.db.get(Survey, data.survey_id)
            if survey is None:
                raise InvalidInputError("Unknown survey_id")
            if platform_id is not None and platform_id != survey.platform_id:
                raise InvalidInputError("platform_id does not match the survey's platform")
            if survey.status not in REWARDABLE_STATUSES:
                raise InvalidInputError(
                    "Record a reward only for a completed (or later rejected) survey"
                )
            platform_id = survey.platform_id
        assert platform_id is not None
        if self.db.get(Platform, platform_id) is None:
            raise InvalidInputError("Unknown platform_id")

        now = datetime.now(UTC)
        e = Earning(
            platform_id=platform_id,
            survey_id=data.survey_id,
            amount=data.amount,
            currency=data.currency,
            status=data.status.value,
            earned_at=data.earned_at or now,
            confirmed_at=now if data.status is EarningStatus.CONFIRMED else None,
            note=data.note,
        )
        self.db.add(e)
        self._commit("This survey already has a reward record")
        self.db.refresh(e)
        return e

    def update_earning(self, earning_id: int, data: EarningUpdate) -> Earning:
        e = self._earning(earning_id)
        for k, v in data.model_dump(exclude_unset=True, exclude_none=True).items():
            setattr(e, k, v)
        self._commit()
        self.db.refresh(e)
        return e

    def set_status(self, earning_id: int, status: EarningStatus) -> Earning:
        e = self._earning(earning_id)
        current = EarningStatus(e.status)
        if current is status:
            raise InvalidInputError(f"Reward is already {status.value}")
        if current is EarningStatus.REVERSED:
            raise ConflictError("A reversed reward cannot change again. Record a new one.")
        e.status = status.value
        e.confirmed_at = datetime.now(UTC) if status is EarningStatus.CONFIRMED else None
        link = f"/surveys/{e.survey_id}" if e.survey_id else "/earnings"
        verb = "confirmed" if status is EarningStatus.CONFIRMED else status.value
        add_notification(
            self.db,
            NotificationKind.REWARD_UPDATED,
            f"Reward {verb}: {_money(e.amount)} {e.currency}",
            f"{e.platform.name} reward marked {verb}.",
            link,
        )
        self._commit()
        self.db.refresh(e)
        return e

    def delete_earning(self, earning_id: int) -> None:
        self.db.delete(self._earning(earning_id))
        self._commit()

    # ---- transactions ----------------------------------------------------

    def list_transactions(self, platform_id: int | None = None) -> list[Transaction]:
        stmt = select(Transaction).order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
        if platform_id:
            stmt = stmt.where(Transaction.platform_id == platform_id)
        return list(self.db.scalars(stmt).unique())

    def create_transaction(self, data: TransactionCreate) -> Transaction:
        if self.db.get(Platform, data.platform_id) is None:
            raise InvalidInputError("Unknown platform_id")
        if data.occurred_at is not None and data.occurred_at.tzinfo is None:
            raise InvalidInputError("occurred_at must include a timezone")
        t = Transaction(
            platform_id=data.platform_id,
            type=data.type.value,
            amount=data.amount,
            currency=data.currency,
            status=data.status.value,
            method=data.method,
            occurred_at=data.occurred_at or datetime.now(UTC),
            note=data.note,
        )
        self.db.add(t)
        self._commit()
        self.db.refresh(t)
        return t

    def update_transaction(self, tx_id: int, data: TransactionUpdate) -> Transaction:
        t = self.db.get(Transaction, tx_id)
        if t is None:
            raise NotFoundError("Transaction not found")
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        if "status" in changes:
            changes["status"] = changes["status"].value
        for k, v in changes.items():
            setattr(t, k, v)
        self._commit()
        self.db.refresh(t)
        return t

    def delete_transaction(self, tx_id: int) -> None:
        t = self.db.get(Transaction, tx_id)
        if t is None:
            raise NotFoundError("Transaction not found")
        self.db.delete(t)
        self._commit()

    # ---- summary -----------------------------------------------------------

    def summary(self, months: int = 12) -> EarningsSummary:
        earnings = list(self.db.scalars(select(Earning)).unique())
        txs = list(self.db.scalars(select(Transaction)).unique())

        sums: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(lambda: ZERO))
        minutes: dict[str, int] = defaultdict(int)
        survey_ids_counted: set[int] = set()
        survey_minutes = self._survey_minutes([e.survey_id for e in earnings if e.survey_id])

        for e in earnings:
            sums[e.currency][e.status] += e.amount
            if (
                e.status == EarningStatus.CONFIRMED.value
                and e.survey_id is not None
                and e.survey_id not in survey_ids_counted
                and survey_minutes.get(e.survey_id) is not None
            ):
                minutes[e.currency] += survey_minutes[e.survey_id] or 0
                survey_ids_counted.add(e.survey_id)
        for t in txs:
            if t.status != TransactionStatus.COMPLETED.value:
                continue
            key = "adjustment" if t.type == TransactionType.ADJUSTMENT.value else "paid_out"
            sums[t.currency][key] += t.amount

        totals: list[CurrencyTotals] = []
        for cur in sorted(sums):
            s = sums[cur]
            mins = minutes.get(cur, 0)
            hours = (Decimal(mins) / 60).quantize(Decimal("0.01")) if mins else None
            confirmed = s[EarningStatus.CONFIRMED.value]
            totals.append(
                CurrencyTotals(
                    currency=cur,
                    pending=s[EarningStatus.PENDING.value],
                    confirmed=confirmed,
                    reversed=s[EarningStatus.REVERSED.value],
                    paid_out=s["paid_out"],
                    adjustments=s["adjustment"],
                    balance=confirmed - s["paid_out"] + s["adjustment"],
                    hours_on_confirmed=hours,
                    per_hour=(confirmed / hours).quantize(Decimal("0.01")) if hours else None,
                )
            )

        # Monthly series: confirmed by confirmation month, pending by earned month.
        buckets: dict[tuple[str, str], dict[str, Decimal]] = defaultdict(
            lambda: {"confirmed": ZERO, "pending": ZERO}
        )
        for e in earnings:
            if e.status == EarningStatus.CONFIRMED.value and e.confirmed_at:
                buckets[(e.confirmed_at.strftime("%Y-%m"), e.currency)]["confirmed"] += e.amount
            elif e.status == EarningStatus.PENDING.value:
                buckets[(e.earned_at.strftime("%Y-%m"), e.currency)]["pending"] += e.amount
        keys = sorted(buckets)
        recent_months = sorted({m for m, _ in keys})[-months:]
        monthly = [
            MonthPoint(month=m, currency=c, **buckets[(m, c)])
            for m, c in keys
            if m in recent_months
        ]
        return EarningsSummary(totals=totals, monthly=monthly)

    # ---- helpers -------------------------------------------------------------

    def _survey_minutes(self, ids: list[int]) -> dict[int, int | None]:
        if not ids:
            return {}
        rows = self.db.execute(
            select(Survey.id, Survey.time_spent_minutes).where(Survey.id.in_(ids))
        )
        return {sid: mins for sid, mins in rows}

    def _earning(self, earning_id: int) -> Earning:
        e = self.db.get(Earning, earning_id)
        if e is None:
            raise NotFoundError("Reward not found")
        return e

    def _commit(self, conflict_message: str = "Conflicts with existing data") -> None:
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(conflict_message) from exc
