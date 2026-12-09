"""Adapter framework: normalization, honest capabilities, registry rules. No network."""

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app.adapters import normalize as n
from app.adapters.base import (
    Availability,
    Capability,
    ConnectionState,
    IntegrationMode,
    UnsupportedCapabilityError,
)
from app.adapters.fixture import FixtureApiAdapter
from app.adapters.manual import ManualAdapter, UserAssistedAdapter
from app.adapters.registry import REPORTS, AdapterRegistry

FIXTURE = Path(__file__).parent / "fixtures" / "fixture_api.json"


@pytest.mark.parametrize(
    ("amount", "cur", "expected"),
    [
        ("1.50", "usd", (Decimal("1.50"), "USD")),
        ("$1.5", None, (Decimal("1.50"), "USD")),
        ("250 points", None, (Decimal("250.00"), "POINTS")),
        (2, "EUR", (Decimal("2.00"), "EUR")),
        ("3", None, (None, None)),  # no unit: not a verified reward
        ("1.234", "USD", (None, "USD")),
        ("-1", "USD", (None, "USD")),
        ("free", "USD", (None, "USD")),
        (True, "USD", (None, "USD")),
        (None, None, (None, None)),
    ],
)
def test_reward(amount: Any, cur: Any, expected: tuple[Any, Any]) -> None:
    assert n.reward(amount, cur) == expected


def test_other_fields() -> None:
    assert n.duration("12 min") == 12 and n.duration(5) == 5
    assert n.duration("abc") is None and n.duration(0) is None and n.duration(5000) is None
    assert n.timestamp("2026-12-09T10:00:00Z") == datetime(2026, 12, 9, 10, tzinfo=UTC)
    assert n.timestamp("2026-12-09T10:00:00") is None  # no zone: ambiguous
    assert n.url("https://a.example/x") == "https://a.example/x"
    assert n.url("javascript:alert(1)") is None and n.url("ftp://x") is None
    assert n.availability("open") is Availability.AVAILABLE
    assert n.availability("full") is Availability.UNAVAILABLE
    assert n.availability("weird") is Availability.UNKNOWN
    assert n.text("  a \n b ") == "a b" and n.text("") is None


def test_manual_adapter_refuses_automation() -> None:
    a = ManualAdapter(1, "YouGov")
    assert a.capabilities == {Capability.MANUAL_ENTRY}
    st = a.validate_connection()
    assert st.state is ConnectionState.MANUAL and "No verified integration" in st.detail
    with pytest.raises(UnsupportedCapabilityError, match="no verified integration"):
        a.discover_surveys()
    with pytest.raises(UnsupportedCapabilityError):
        a.get_survey_details("x")


def test_manual_normalize_keeps_unknowns_empty() -> None:
    s = ManualAdapter(1, "Toluna").normalize_survey_data({"title": "  Coffee  ", "reward": "1"})
    assert s.title == "Coffee" and s.reward is None and s.currency is None
    assert s.provenance == {"title": "manual"}
    with pytest.raises(ValueError):
        ManualAdapter(1, "Toluna").normalize_survey_data({"title": " "})


def test_user_assisted_from_browser_capture() -> None:
    a = UserAssistedAdapter(1, "ySense")
    assert Capability.BROWSER_ASSIST in a.capabilities
    assert Capability.DISCOVER_SURVEYS not in a.capabilities
    s = a.from_browser_capture(
        {
            "title": "Coffee habits",
            "external_id": "T-100",
            "estimated_reward": "0.75",
            "reward_currency": "USD",
            "estimated_duration_minutes": "8",
            "question_count": 5,
        },
        "http://127.0.0.1:8765/survey",
    )
    assert (s.external_id, s.reward, s.currency, s.duration_minutes) == (
        "T-100",
        Decimal("0.75"),
        "USD",
        8,
    )
    assert s.source == "import" and s.url == "http://127.0.0.1:8765/survey"


def test_fixture_adapter_normalizes_only_verified_fields() -> None:
    a = FixtureApiAdapter(9, "Fixture", FIXTURE)
    assert a.validate_connection().state is ConnectionState.CONNECTED
    got = {s.external_id: s for s in a.discover_surveys()}
    assert "A6" not in got  # no title: dropped, not patched
    a1 = got["A1"]
    assert (a1.reward, a1.currency, a1.duration_minutes) == (Decimal("1.25"), "USD", 12)
    assert a1.availability is Availability.AVAILABLE and a1.source == "adapter"
    assert got["A2"].currency == "POINTS"
    assert got["A3"].reward is None and got["A3"].duration_minutes is None
    assert got["A4"].availability is Availability.UNAVAILABLE
    a7 = got["A7"]
    assert a7.url is None and a7.expires_at is None and a7.availability is Availability.UNKNOWN
    assert a.get_survey_details("A2").title == "Points survey"


def test_fixture_adapter_errors(tmp_path: Path) -> None:
    bad = tmp_path / "x.json"
    bad.write_text("{not json")
    assert FixtureApiAdapter(1, "F", bad).validate_connection().state is ConnectionState.ERROR
    down = tmp_path / "down.json"
    down.write_text('{"ok": false}')
    assert FixtureApiAdapter(1, "F", down).validate_connection().state is ConnectionState.ERROR


def test_registry_never_trusts_a_claimed_mode() -> None:
    reg = AdapterRegistry()
    a = reg.adapter_for(1, "yougov", "YouGov", IntegrationMode.OFFICIAL_API)
    assert isinstance(a, ManualAdapter) and a.mode is IntegrationMode.MANUAL
    assert isinstance(reg.adapter_for(1, "x", "X", "user_assisted"), UserAssistedAdapter)
    reg.register("fixture", lambda pid, name: FixtureApiAdapter(pid, name, FIXTURE))
    assert isinstance(reg.adapter_for(2, "fixture", "F", "official_api"), FixtureApiAdapter)
    # A verified adapter is used only when the platform is set to that mode.
    assert isinstance(reg.adapter_for(2, "fixture", "F", "manual"), ManualAdapter)


def test_initial_registry_documents_each_platform() -> None:
    assert set(REPORTS) == {"yougov", "toluna", "ysense"}
    for r in REPORTS.values():
        assert r.checked_on and r.sources and "Manual" in r.summary
