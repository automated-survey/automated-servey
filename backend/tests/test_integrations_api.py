from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.fixture import FixtureApiAdapter
from app.adapters.registry import AdapterRegistry
from app.models import BrowserRun, Platform
from tests.conftest import requires_db

pytestmark = requires_db

FIXTURE = Path(__file__).parent / "fixtures" / "fixture_api.json"


@pytest.fixture
def pid(db_session: Session) -> dict[str, int]:
    return {p.slug: p.id for p in db_session.scalars(select(Platform))}


@pytest.fixture
def fixture_platform(api: TestClient, db_session: Session) -> Iterator[int]:
    """A test-only platform backed by the JSON fixture, registered as a verified adapter."""
    from app.api.v1.integrations import get_registry

    reg = AdapterRegistry()
    reg.register("fixture", lambda i, name: FixtureApiAdapter(i, name, FIXTURE))
    api.app.dependency_overrides[get_registry] = lambda: reg  # type: ignore[attr-defined]
    p = Platform(slug="fixture", name="Fixture Panel", integration_mode="official_api")
    db_session.add(p)
    db_session.commit()
    yield p.id


def test_seeded_platforms_are_manual(api: TestClient, pid: dict[str, int]) -> None:
    body = api.get(f"/api/v1/platforms/{pid['yougov']}/integration").json()
    assert body["adapter"] == "ManualAdapter"
    assert body["capabilities"] == ["manual_entry"]
    assert body["verified_integration"] is False
    assert "Profiles API" in body["report"]["official_api"]
    assert body["report"]["sources"]


def test_validate_persists_status(api: TestClient, pid: dict[str, int]) -> None:
    body = api.post(f"/api/v1/platforms/{pid['toluna']}/validate").json()
    assert body["connection_state"] == "manual"
    listed = {p["slug"]: p for p in api.get("/api/v1/platforms").json()}
    assert listed["toluna"]["connection_state"] == "manual"
    assert listed["toluna"]["connection_checked_at"] is not None


def test_discover_refused_without_integration(api: TestClient, pid: dict[str, int]) -> None:
    res = api.post(f"/api/v1/platforms/{pid['ysense']}/discover")
    assert res.status_code == 422 and "no verified integration" in res.json()["detail"]


def test_cannot_claim_official_api(api: TestClient, pid: dict[str, int]) -> None:
    res = api.patch(f"/api/v1/platforms/{pid['yougov']}", json={"integration_mode": "official_api"})
    assert res.status_code == 422
    ok = api.patch(f"/api/v1/platforms/{pid['yougov']}", json={"integration_mode": "user_assisted"})
    assert ok.json()["integration_mode"] == "user_assisted"
    caps = api.get(f"/api/v1/platforms/{pid['yougov']}/integration").json()["capabilities"]
    assert caps == ["browser_assist", "manual_entry"]


def test_discover_with_fixture_adapter(api: TestClient, fixture_platform: int) -> None:
    v = api.post(f"/api/v1/platforms/{fixture_platform}/validate").json()
    assert v["connection_state"] == "connected" and v["verified_integration"] is True
    r = api.post(f"/api/v1/platforms/{fixture_platform}/discover").json()
    # A1, A2, A3, A7 created; A4 closed and A5 expired skipped; A6 has no title.
    assert r["found"] == 6 and len(r["created"]) == 4 and r["unavailable"] == 2
    again = api.post(f"/api/v1/platforms/{fixture_platform}/discover").json()
    assert again["created"] == [] and again["duplicates"] == 4

    surveys = api.get("/api/v1/surveys", params={"platform_id": fixture_platform}).json()
    by_ext = {s["external_id"]: s for s in surveys["items"]}
    assert by_ext["A1"]["estimated_reward"] == "1.25" and by_ext["A1"]["source"] == "adapter"
    assert by_ext["A3"]["estimated_reward"] is None  # "3" with no unit stays unknown
    assert by_ext["A1"]["status"] == "discovered"


def test_disabled_platform_cannot_discover(api: TestClient, fixture_platform: int) -> None:
    api.patch(f"/api/v1/platforms/{fixture_platform}", json={"is_enabled": False})
    assert api.post(f"/api/v1/platforms/{fixture_platform}/discover").status_code == 409


def _run(db: Session, captured: dict[str, Any] | None) -> int:
    r = BrowserRun(
        start_url="http://127.0.0.1:8765/survey",
        current_url="http://127.0.0.1:8765/survey",
        status="completed",
        captured=captured,
    )
    db.add(r)
    db.commit()
    return r.id


def test_import_browser_run(api: TestClient, db_session: Session, pid: dict[str, int]) -> None:
    run_id = _run(
        db_session,
        {
            "title": "Coffee habits",
            "external_id": "T-100",
            "estimated_reward": "0.75",
            "reward_currency": "USD",
            "estimated_duration_minutes": "8",
        },
    )
    url = f"/api/v1/browser/runs/{run_id}/import"
    res = api.post(url, json={"platform_id": pid["ysense"]})
    assert res.status_code == 422 and "user_assisted" in res.json()["detail"]

    api.patch(f"/api/v1/platforms/{pid['ysense']}", json={"integration_mode": "user_assisted"})
    res = api.post(url, json={"platform_id": pid["ysense"]})
    assert res.status_code == 201
    s = api.get(f"/api/v1/surveys/{res.json()['survey_id']}").json()
    assert (s["title"], s["external_id"], s["estimated_reward"], s["source"]) == (
        "Coffee habits",
        "T-100",
        "0.75",
        "import",
    )
    assert api.post(url, json={"platform_id": pid["ysense"]}).status_code == 409
    db_session.expire_all()
    assert api.get(f"/api/v1/browser/runs/{run_id}").json()["survey_id"] == s["id"]


def test_import_needs_captured_data(
    api: TestClient, db_session: Session, pid: dict[str, int]
) -> None:
    run_id = _run(db_session, None)
    res = api.post(f"/api/v1/browser/runs/{run_id}/import", json={"platform_id": pid["ysense"]})
    assert res.status_code == 422
