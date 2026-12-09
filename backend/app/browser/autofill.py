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
    aliases: tuple[str, ...] = ()

    def wordings(self) -> list[str]:
        return [self.label, *self.aliases]


@dataclass(frozen=True)
class FillItem:
    selector: str
    field_label: str
    field_type: str
    fact_id: int
    fact_label: str
    value: str  # for select/radio: the exact option text that will be chosen
    match: str = "exact"  # exact: same wording as a saved question; similar: close wording

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


# Words that carry no meaning for matching one question to another.
_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "do",
        "does",
        "for",
        "how",
        "i",
        "in",
        "is",
        "it",
        "many",
        "much",
        "of",
        "on",
        "or",
        "the",
        "to",
        "what",
        "which",
        "who",
        "your",
        "you",
        "yours",
        "please",
        "select",
        "choose",
        "enter",
        "tell",
        "us",
        "per",
        "usually",
        "typically",
        "normally",
        "generally",
    ]
)
# "Question 4:", "Q4.", "4)" at the start of a label are numbering, not wording.
_NUMBERING = re.compile(r"^\s*(?:(?:question|q)\s*\d+|\d+)\s*[:.)-]?\s*", re.I)
SIMILAR_THRESHOLD = 0.8


def _words(s: str) -> frozenset[str]:
    return frozenset(w for w in _norm(_NUMBERING.sub("", s)).split() if w not in _STOP)


def _similarity(a: str, b: str) -> float:
    wa, wb = _words(a), _words(b)
    if len(wa) < 2 or len(wb) < 2:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def _match_fact(f: FieldInfo, facts: list[FactRef]) -> tuple[FactRef, str] | None:
    """Exact wording first (site key, question label, field name). Otherwise the one saved
    question whose wording is clearly close to this one. A tie means no match."""
    keys = [k for k in (f.profile_key, f.label, f.name) if k]
    for key in keys:
        nk = _norm(key)
        for fact in facts:
            if any(_norm(k) == nk for k in fact.wordings()):
                return fact, "exact"
    if not f.label:
        return None
    scored = sorted(
        ((max(_similarity(f.label, k) for k in fact.wordings()), fact) for fact in facts),
        key=lambda t: t[0],
        reverse=True,
    )
    if not scored or scored[0][0] < SIMILAR_THRESHOLD:
        return None
    if len(scored) > 1 and scored[1][0] >= SIMILAR_THRESHOLD and scored[1][1] != scored[0][1]:
        return None
    return scored[0][1], "similar"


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
        found = _match_fact(f, facts)
        if found is None:
            continue
        fact, how = found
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
                match=how,
            )
        )
    return plan


def fillable_questions(snapshot: PageSnapshot) -> list[dict[str, Any]]:
    """The questions on the page, for translation and for saving answers. Labels and options
    only; never what is typed in them."""
    out: list[dict[str, Any]] = []
    for f in snapshot.fields:
        if f.type in NEVER_FILL_TYPES or not f.label:
            continue
        out.append(
            {
                "selector": f.selector,
                "label": f.label,
                "type": f.type,
                "options": [o for o in f.options if o.strip()],
                "required": f.required,
                "answer_yourself": bool(ELIGIBILITY_TEXT.search(f.label)),
            }
        )
    return out
