"""Turn raw values into verified fields. Anything that does not parse cleanly becomes None."""

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit

from app.adapters.base import Availability

_MONEY = re.compile(r"^\s*([A-Za-z$€£¥₫]{0,4})\s*(\d+(?:[.,]\d{1,2})?)\s*([A-Za-z]{0,10})\s*$")
_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY", "₫": "VND"}
_DURATION = re.compile(r"^\s*(\d{1,4})\s*(m|min|mins|minutes?)?\s*$", re.I)


def text(v: Any, max_len: int = 300) -> str | None:
    if not isinstance(v, str | int):
        return None
    s = " ".join(str(v).split())
    return s[:max_len] if s else None


def url(v: Any) -> str | None:
    s = text(v, 2000)
    if not s:
        return None
    try:
        parts = urlsplit(s)
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return None
    return s


def currency(v: Any) -> str | None:
    s = text(v, 16)
    if not s:
        return None
    s = _SYMBOLS.get(s, s).upper()
    return s if re.fullmatch(r"[A-Z]{2,16}", s) else None


def reward(amount: Any, cur: Any = None) -> tuple[Decimal | None, str | None]:
    """Accepts 1.5, "1.50", "$1.50", "250 points". Currency is required for a reward to count."""
    c = currency(cur)
    if isinstance(amount, bool) or amount is None:
        return None, c
    if isinstance(amount, int | float | Decimal):
        raw_num, prefix, suffix = str(amount), "", ""
    elif isinstance(amount, str):
        m = _MONEY.match(amount)
        if not m:
            return None, c
        prefix, raw_num, suffix = m.group(1), m.group(2), m.group(3)
    else:
        return None, c
    try:
        value = Decimal(raw_num.replace(",", "."))
    except InvalidOperation:
        return None, c
    if value < 0 or value.as_tuple().exponent < -2:  # type: ignore[operator]
        return None, c
    c = c or currency(prefix) or currency(suffix)
    if c is None:
        return None, None  # an amount without a unit is not a verified reward
    return value.quantize(Decimal("0.01")), c


def duration(v: Any) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        n = v
    elif isinstance(v, str) and (m := _DURATION.match(v)):
        n = int(m.group(1))
    else:
        return None
    return n if 0 < n <= 24 * 60 else None


def timestamp(v: Any) -> datetime | None:
    if isinstance(v, datetime):
        d = v
    elif isinstance(v, str):
        try:
            d = datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    return d if d.tzinfo is not None else None  # a time without a zone is ambiguous


def availability(v: Any) -> Availability:
    if isinstance(v, bool):
        return Availability.AVAILABLE if v else Availability.UNAVAILABLE
    s = (text(v) or "").lower()
    if s in ("available", "open", "active"):
        return Availability.AVAILABLE
    if s in ("unavailable", "closed", "full", "expired", "inactive"):
        return Availability.UNAVAILABLE
    return Availability.UNKNOWN
