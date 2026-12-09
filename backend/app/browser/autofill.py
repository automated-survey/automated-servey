"""Plan which fields may be filled from My Profile. The plan is shown to the user to approve."""

import re
from dataclasses import asdict, dataclass
from typing import Any

from app.browser.detector import ELIGIBILITY_TEXT
from app.browser.snapshot import FieldInfo, PageSnapshot

# Never filled, whatever the page says: declarations, secrets, uploads, hidden inputs.
NEVER_FILL_TYPES = {"checkbox", "password", "file", "hidden", "submit", "button", "reset", "image"}


@dataclass(frozen=True)
class FactRef:
    id: int
    label: str
    value: str


@dataclass(frozen=True)
class FillItem:
    selector: str
    field_label: str
    field_type: str
    fact_id: int
    fact_label: str
    value: str  # for select/radio: the exact option text that will be chosen

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _match_fact(f: FieldInfo, facts: list[FactRef]) -> FactRef | None:
    keys = [k for k in (f.profile_key, f.label, f.name) if k]
    for key in keys:
        nk = _norm(key)
        for fact in facts:
            if _norm(fact.label) == nk:
                return fact
    return None


def _option_for(value: str, options: list[str]) -> str | None:
    nv = _norm(value)
    exact = [o for o in options if _norm(o) == nv]
    return exact[0] if len(exact) == 1 else None


def plan_autofill(snapshot: PageSnapshot, facts: list[FactRef]) -> list[FillItem]:
    """Only fields with an exact label match to a user-stated fact. Choice fields need an exact,
    unambiguous option match; otherwise the field is left for the user."""
    plan: list[FillItem] = []
    for f in snapshot.fields:
        if f.type in NEVER_FILL_TYPES:
            continue
        if f.label and ELIGIBILITY_TEXT.search(f.label):
            continue
        fact = _match_fact(f, facts)
        if fact is None:
            continue
        value: str | None = fact.value
        if f.type in ("select", "radio"):
            value = _option_for(fact.value, f.options)
        if value is None or not value.strip():
            continue
        plan.append(
            FillItem(
                selector=f.selector,
                field_label=f.label or f.name or f.selector,
                field_type=f.type,
                fact_id=fact.id,
                fact_label=fact.label,
                value=value,
            )
        )
    return plan
