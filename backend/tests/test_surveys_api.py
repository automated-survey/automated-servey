from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Platform
from tests.conftest import requires_db

pytestmark = requires_db
URL = "/api/v1/surveys"


@pytest.fixture
def platforms(db_session: Session) -> dict[str, int]:
    return {p.slug: p.id for p in db_session.scalars(select(Platform))}


def _make(api: TestClient, platform_id: int, **kw: Any) -> dict[str, Any]:
    body = {"platform_id": platform_id, "title": "Shopping habits", **kw}
    res = api.post(URL, json=body)
    assert res.status_code == 201, res.text
    return res.json()  # type: ignore[no-any-return]


# ---- create / read ------------------------------------------------------


def test_create_and_get(api: TestClient, platforms: dict[str, int]) -> None:
    s = _make(
        api,
        platforms["yougov"],
        external_id="abc-1",
        estimated_reward="1.50",
        reward_currency="usd",
        estimated_duration_minutes=12,
        survey_url="https://example.com/s/1",
        metadata={"note": "from email"},
    )
    assert s["status"] == "discovered"
    assert s["source"] == "manual"
    assert s["reward_currency"] == "USD"
    assert s["estimated_reward"] == "1.50"
    assert s["platform"]["slug"] == "yougov"
    assert s["metadata"] == {"note": "from email"}
    assert "available" in s["allowed_next_statuses"]

    got = api.get(f"{URL}/{s['id']}").json()
    assert got["title"] == "Shopping habits"


def test_missing_values_stay_null(api: TestClient, platforms: dict[str, int]) -> None:
    s = _make(api, platforms["toluna"])
    assert s["estimated_reward"] is None
    assert s["estimated_duration_minutes"] is None
    assert s["reward_currency"] is None


def test_reward_requires_currency(api: TestClient, platforms: dict[str, int]) -> None:
    res = api.post(
        URL, json={"platform_id": platforms["yougov"], "title": "x", "estimated_reward": 2}
    )
    assert res.status_code == 422


@pytest.mark.parametrize(
    "bad",
    [
        {"title": "   "},
        {"estimated_reward": -1, "reward_currency": "USD"},
        {"estimated_duration_minutes": 0},
        {"survey_url": "not a url"},
        {"expires_at": "2027-01-01T00:00:00"},  # no timezone
        {"status": "paid"},
    ],
)
def test_create_validation(api: TestClient, platforms: dict[str, int], bad: dict[str, Any]) -> None:
    body = {"platform_id": platforms["yougov"], "title": "ok", **bad}
    assert api.post(URL, json=body).status_code == 422


def test_unknown_platform(api: TestClient) -> None:
    res = api.post(URL, json={"platform_id": 999999, "title": "x"})
    assert res.status_code == 422
    assert res.json()["detail"] == "Unknown platform_id"


def test_get_missing_is_404(api: TestClient) -> None:
    assert api.get(f"{URL}/999999").status_code == 404


# ---- duplicates ---------------------------------------------------------


def test_duplicate_external_id_same_platform(api: TestClient, platforms: dict[str, int]) -> None:
    _make(api, platforms["yougov"], external_id="dup")
    res = api.post(
        URL, json={"platform_id": platforms["yougov"], "title": "y", "external_id": "dup"}
    )
    assert res.status_code == 409
    assert "external ID" in res.json()["detail"]


def test_same_external_id_other_platform_ok(api: TestClient, platforms: dict[str, int]) -> None:
    _make(api, platforms["yougov"], external_id="same")
    _make(api, platforms["toluna"], external_id="same")


def test_duplicate_url_same_platform(api: TestClient, platforms: dict[str, int]) -> None:
    _make(api, platforms["ysense"], survey_url="https://example.com/x")
    res = api.post(
        URL,
        json={
            "platform_id": platforms["ysense"],
            "title": "y",
            "survey_url": "https://example.com/x",
        },
    )
    assert res.status_code == 409


def test_update_into_duplicate_rejected(api: TestClient, platforms: dict[str, int]) -> None:
    _make(api, platforms["yougov"], external_id="a")
    b = _make(api, platforms["yougov"], external_id="b")
    res = api.patch(f"{URL}/{b['id']}", json={"external_id": "a"})
    assert res.status_code == 409


# ---- update / delete ----------------------------------------------------


def test_patch_partial(api: TestClient, platforms: dict[str, int]) -> None:
    s = _make(api, platforms["yougov"], estimated_duration_minutes=10)
    res = api.patch(f"{URL}/{s['id']}", json={"title": "Renamed"})
    assert res.status_code == 200
    assert res.json()["title"] == "Renamed"
    assert res.json()["estimated_duration_minutes"] == 10


def test_patch_cannot_change_status(api: TestClient, platforms: dict[str, int]) -> None:
    s = _make(api, platforms["yougov"])
    assert api.patch(f"{URL}/{s['id']}", json={"status": "completed"}).status_code == 422


def test_patch_reward_without_currency(api: TestClient, platforms: dict[str, int]) -> None:
    s = _make(api, platforms["yougov"])
    assert api.patch(f"{URL}/{s['id']}", json={"estimated_reward": "3"}).status_code == 422


def test_delete(api: TestClient, platforms: dict[str, int]) -> None:
    s = _make(api, platforms["yougov"])
    assert api.delete(f"{URL}/{s['id']}").status_code == 204
    assert api.get(f"{URL}/{s['id']}").status_code == 404


# ---- status history -----------------------------------------------------


def test_status_flow_records_history(api: TestClient, platforms: dict[str, int]) -> None:
    s = _make(api, platforms["yougov"])
    for target in ["available", "in_progress", "awaiting_user_review", "completed"]:
        res = api.post(f"{URL}/{s['id']}/status", json={"status": target, "note": f"to {target}"})
        assert res.status_code == 200, res.text
        assert res.json()["status"] == target

    events = api.get(f"{URL}/{s['id']}/events").json()
    assert [e["to_status"] for e in events] == [
        "discovered",
        "available",
        "in_progress",
        "awaiting_user_review",
        "completed",
    ]
    assert events[0]["from_status"] is None
    assert events[-1]["from_status"] == "awaiting_user_review"
    assert events[-1]["note"] == "to completed"


def test_invalid_transition_is_409(api: TestClient, platforms: dict[str, int]) -> None:
    s = _make(api, platforms["yougov"])
    res = api.post(f"{URL}/{s['id']}/status", json={"status": "completed"})
    assert res.status_code == 409
    assert len(api.get(f"{URL}/{s['id']}/events").json()) == 1


def test_same_status_rejected(api: TestClient, platforms: dict[str, int]) -> None:
    s = _make(api, platforms["yougov"])
    assert api.post(f"{URL}/{s['id']}/status", json={"status": "discovered"}).status_code == 422


# ---- list / filter / sort / paginate -------------------------------------


@pytest.fixture
def seeded(api: TestClient, platforms: dict[str, int]) -> dict[str, int]:
    _make(
        api,
        platforms["yougov"],
        title="Coffee brands",
        estimated_reward="2.00",
        reward_currency="USD",
        estimated_duration_minutes=10,
    )
    _make(
        api,
        platforms["yougov"],
        title="Phone usage",
        estimated_reward="0.50",
        reward_currency="USD",
        estimated_duration_minutes=25,
    )
    _make(api, platforms["toluna"], title="Coffee shops", estimated_duration_minutes=5)
    s = _make(
        api,
        platforms["ysense"],
        title="Travel plans",
        estimated_reward="1.00",
        reward_currency="USD",
    )
    api.post(f"{URL}/{s['id']}/status", json={"status": "available"})
    return platforms


def _titles(res: Any) -> list[str]:
    return [i["title"] for i in res.json()["items"]]


def test_search(api: TestClient, seeded: dict[str, int]) -> None:
    assert sorted(_titles(api.get(URL, params={"q": "coffee"}))) == [
        "Coffee brands",
        "Coffee shops",
    ]


def test_search_escapes_wildcards(api: TestClient, seeded: dict[str, int]) -> None:
    assert api.get(URL, params={"q": "%"}).json()["total"] == 0


def test_filter_platform_and_status(api: TestClient, seeded: dict[str, int]) -> None:
    res = api.get(URL, params={"platform_id": seeded["yougov"]})
    assert res.json()["total"] == 2
    res = api.get(URL, params={"status": ["available"]})
    assert _titles(res) == ["Travel plans"]
    res = api.get(URL, params={"status": ["available", "discovered"]})
    assert res.json()["total"] == 4


def test_filter_reward_and_duration(api: TestClient, seeded: dict[str, int]) -> None:
    assert sorted(_titles(api.get(URL, params={"min_reward": "1"}))) == [
        "Coffee brands",
        "Travel plans",
    ]
    assert sorted(_titles(api.get(URL, params={"max_duration": 10}))) == [
        "Coffee brands",
        "Coffee shops",
    ]


def test_sort_by_reward_nulls_last(api: TestClient, seeded: dict[str, int]) -> None:
    desc = _titles(api.get(URL, params={"sort": "estimated_reward", "order": "desc"}))
    assert desc == ["Coffee brands", "Travel plans", "Phone usage", "Coffee shops"]
    asc = _titles(api.get(URL, params={"sort": "estimated_reward", "order": "asc"}))
    assert asc[-1] == "Coffee shops"


def test_pagination(api: TestClient, seeded: dict[str, int]) -> None:
    p1 = api.get(URL, params={"page_size": 3, "sort": "title", "order": "asc"}).json()
    p2 = api.get(URL, params={"page_size": 3, "page": 2, "sort": "title", "order": "asc"}).json()
    assert p1["total"] == 4 and p1["pages"] == 2
    assert len(p1["items"]) == 3 and len(p2["items"]) == 1
    assert {i["id"] for i in p1["items"]}.isdisjoint({i["id"] for i in p2["items"]})


def test_page_size_capped(api: TestClient) -> None:
    assert api.get(URL, params={"page_size": 500}).status_code == 422


# ---- summary / platforms -------------------------------------------------


def test_summary(api: TestClient, seeded: dict[str, int]) -> None:
    s = api.get(f"{URL}/summary").json()
    assert s["total"] == 4
    assert s["by_status"]["discovered"] == 3
    assert s["by_status"]["available"] == 1
    assert s["by_status"]["completed"] == 0
    assert s["platforms"] >= 3
    assert s["open_estimated_rewards"] == [{"currency": "USD", "amount": "3.50"}]
    assert s["completed_estimated_rewards"] == []


def test_platforms_list(api: TestClient) -> None:
    res = api.get("/api/v1/platforms")
    assert res.status_code == 200
    names = [p["name"] for p in res.json()]
    assert names == sorted(names)
    assert {"YouGov", "Toluna", "ySense"} <= set(names)
