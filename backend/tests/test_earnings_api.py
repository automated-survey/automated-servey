from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Platform
from tests.conftest import requires_db

pytestmark = requires_db


@pytest.fixture
def pid(db_session: Session) -> dict[str, int]:
    return {p.slug: p.id for p in db_session.scalars(select(Platform))}


def _survey(api: TestClient, platform_id: int, **kw: Any) -> dict[str, Any]:
    res = api.post("/api/v1/surveys", json={"platform_id": platform_id, "title": "S", **kw})
    assert res.status_code == 201, res.text
    return res.json()  # type: ignore[no-any-return]


def _completed(api: TestClient, platform_id: int, **kw: Any) -> dict[str, Any]:
    s = _survey(api, platform_id, **kw)
    for st in ["in_progress", "awaiting_user_review", "completed"]:
        res = api.post(f"/api/v1/surveys/{s['id']}/status", json={"status": st})
        assert res.status_code == 200, res.text
    return res.json()  # type: ignore[no-any-return]


def _earn(api: TestClient, **kw: Any) -> dict[str, Any]:
    res = api.post("/api/v1/earnings", json={"amount": "1.00", "currency": "usd", **kw})
    assert res.status_code == 201, res.text
    return res.json()  # type: ignore[no-any-return]


def test_earning_defaults_to_pending(api: TestClient, pid: dict[str, int]) -> None:
    s = _completed(api, pid["yougov"])
    e = _earn(api, survey_id=s["id"])
    assert e["status"] == "pending"
    assert e["confirmed_at"] is None
    assert e["platform_id"] == pid["yougov"]  # taken from the survey
    assert e["currency"] == "USD"


def test_one_reward_per_survey(api: TestClient, pid: dict[str, int]) -> None:
    s = _completed(api, pid["yougov"])
    _earn(api, survey_id=s["id"])
    res = api.post(
        "/api/v1/earnings", json={"survey_id": s["id"], "amount": "2", "currency": "USD"}
    )
    assert res.status_code == 409


def test_reward_needs_completed_survey(api: TestClient, pid: dict[str, int]) -> None:
    s = _survey(api, pid["yougov"])
    res = api.post(
        "/api/v1/earnings", json={"survey_id": s["id"], "amount": "1", "currency": "USD"}
    )
    assert res.status_code == 422
    assert "completed" in res.json()["detail"]


def test_platform_mismatch_rejected(api: TestClient, pid: dict[str, int]) -> None:
    s = _completed(api, pid["yougov"])
    res = api.post(
        "/api/v1/earnings",
        json={"survey_id": s["id"], "platform_id": pid["toluna"], "amount": "1", "currency": "USD"},
    )
    assert res.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {"amount": "1", "currency": "USD"},  # no platform or survey
        {"platform_id": 1, "amount": "-1", "currency": "USD"},
        {"platform_id": 1, "amount": "1.234", "currency": "USD"},
        {"platform_id": 1, "amount": "1", "currency": ""},
    ],
)
def test_earning_validation(api: TestClient, body: dict[str, Any]) -> None:
    assert api.post("/api/v1/earnings", json=body).status_code == 422


def test_confirm_and_reverse_flow_with_notifications(api: TestClient, pid: dict[str, int]) -> None:
    e = _earn(api, platform_id=pid["ysense"])
    c = api.post(f"/api/v1/earnings/{e['id']}/confirm").json()
    assert c["status"] == "confirmed" and c["confirmed_at"] is not None
    assert api.post(f"/api/v1/earnings/{e['id']}/confirm").status_code == 422
    r = api.post(f"/api/v1/earnings/{e['id']}/reverse").json()
    assert r["status"] == "reversed" and r["confirmed_at"] is None
    assert api.post(f"/api/v1/earnings/{e['id']}/confirm").status_code == 409

    notes = api.get("/api/v1/notifications").json()
    assert [n["kind"] for n in notes] == ["reward_updated", "reward_updated"]
    assert "confirmed" in notes[1]["title"]


def test_summary_separates_pending_confirmed_and_payouts(
    api: TestClient, pid: dict[str, int]
) -> None:
    s1 = _completed(api, pid["yougov"])
    api.patch(f"/api/v1/surveys/{s1['id']}", json={"time_spent_minutes": 30})
    s2 = _completed(api, pid["yougov"])  # no time logged
    e1 = _earn(api, survey_id=s1["id"], amount="3.00")
    e2 = _earn(api, survey_id=s2["id"], amount="2.00")
    _earn(api, platform_id=pid["toluna"], amount="5.00")  # stays pending
    _earn(api, platform_id=pid["toluna"], amount="100", currency="points")
    api.post(f"/api/v1/earnings/{e1['id']}/confirm")
    api.post(f"/api/v1/earnings/{e2['id']}/confirm")
    api.post(
        "/api/v1/transactions",
        json={"platform_id": pid["yougov"], "type": "withdrawal", "amount": "4", "currency": "USD"},
    )
    api.post(
        "/api/v1/transactions",
        json={
            "platform_id": pid["yougov"],
            "type": "withdrawal",
            "amount": "50",
            "currency": "USD",
            "status": "failed",
        },
    )
    api.post(
        "/api/v1/transactions",
        json={
            "platform_id": pid["yougov"],
            "type": "adjustment",
            "amount": "-0.50",
            "currency": "USD",
        },
    )

    summary = api.get("/api/v1/earnings/summary").json()
    usd = next(t for t in summary["totals"] if t["currency"] == "USD")
    assert usd["pending"] == "5.00"
    assert usd["confirmed"] == "5.00"
    assert usd["paid_out"] == "4.00"  # failed withdrawal ignored
    assert usd["adjustments"] == "-0.50"
    assert usd["balance"] == "0.50"
    assert usd["hours_on_confirmed"] == "0.50"  # only s1 had time logged
    assert usd["per_hour"] == "10.00"
    pts = next(t for t in summary["totals"] if t["currency"] == "POINTS")
    assert pts["pending"] == "100.00" and pts["per_hour"] is None
    assert {(m["currency"]) for m in summary["monthly"]} == {"USD", "POINTS"}


def test_empty_summary(api: TestClient) -> None:
    assert api.get("/api/v1/earnings/summary").json() == {"totals": [], "monthly": []}


def test_transaction_validation(api: TestClient, pid: dict[str, int]) -> None:
    base = {"platform_id": pid["yougov"], "currency": "USD"}
    assert (
        api.post(
            "/api/v1/transactions", json={**base, "type": "withdrawal", "amount": "-1"}
        ).status_code
        == 422
    )
    assert (
        api.post(
            "/api/v1/transactions", json={**base, "type": "adjustment", "amount": "0"}
        ).status_code
        == 422
    )
    t = api.post(
        "/api/v1/transactions",
        json={
            **base,
            "type": "redemption",
            "amount": "10",
            "status": "pending",
            "method": "Gift card",
        },
    ).json()
    upd = api.patch(f"/api/v1/transactions/{t['id']}", json={"status": "completed"}).json()
    assert upd["status"] == "completed"
    assert api.delete(f"/api/v1/transactions/{t['id']}").status_code == 204


def test_survey_status_notifications_and_read(api: TestClient, pid: dict[str, int]) -> None:
    s = _survey(api, pid["yougov"])
    for st in ["in_progress", "awaiting_user_review", "completed"]:
        api.post(f"/api/v1/surveys/{s['id']}/status", json={"status": st})
    kinds = [n["kind"] for n in api.get("/api/v1/notifications").json()]
    assert kinds == ["record_reward", "approval_required"]
    assert api.get("/api/v1/notifications/unread-count").json() == {"unread": 2}

    first = api.get("/api/v1/notifications").json()[0]
    assert first["link"] == f"/surveys/{s['id']}"
    api.post(f"/api/v1/notifications/{first['id']}/read")
    assert api.get("/api/v1/notifications/unread-count").json() == {"unread": 1}
    assert len(api.get("/api/v1/notifications", params={"unread": True}).json()) == 1
    api.post("/api/v1/notifications/read-all")
    assert api.get("/api/v1/notifications/unread-count").json() == {"unread": 0}
    assert api.post("/api/v1/notifications/999999/read").status_code == 404


def test_recent_events(api: TestClient, pid: dict[str, int]) -> None:
    s = _survey(api, pid["toluna"], title="Recent one")
    api.post(f"/api/v1/surveys/{s['id']}/status", json={"status": "available"})
    ev = api.get("/api/v1/surveys/events/recent", params={"limit": 2}).json()
    assert ev[0]["to_status"] == "available" and ev[0]["survey_title"] == "Recent one"
    assert ev[0]["platform_name"] == "Toluna"


def test_deleting_survey_keeps_earning(api: TestClient, pid: dict[str, int]) -> None:
    s = _completed(api, pid["yougov"])
    e = _earn(api, survey_id=s["id"])
    api.delete(f"/api/v1/surveys/{s['id']}")
    got = api.get("/api/v1/earnings").json()
    assert got[0]["id"] == e["id"] and got[0]["survey_id"] is None
