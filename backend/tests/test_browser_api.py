"""Browser API and the database-backed run store. No real browser here: runs are queued
into a list instead of a worker thread."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.browser.approval import HumanApprovalService
from app.browser.store import DbRunStore, recover_interrupted_runs
from app.models import BrowserApproval, BrowserRun, ProfileFact
from tests.conftest import requires_db

pytestmark = requires_db


@pytest.fixture
def queued(api: TestClient) -> Iterator[list[int]]:
    from app.api.v1.browser import get_submitter

    runs: list[int] = []
    app = api.app
    app.dependency_overrides[get_submitter] = lambda: runs.append  # type: ignore[attr-defined]
    yield runs


@pytest.fixture
def store(db_session: Session) -> DbRunStore:
    # Same connection as the test transaction, so the store's commits are savepoints.
    return DbRunStore(
        sessionmaker(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        )
    )


def test_status_shows_allowlist(api: TestClient) -> None:
    body = api.get("/api/v1/browser/status").json()
    assert body["enabled"] is True
    assert "localhost" in body["allowed_hosts"]
    assert body["active_runs"] == 0


def test_check_url(api: TestClient) -> None:
    ok = api.get("/api/v1/browser/check-url", params={"url": "http://localhost:8765/survey"})
    assert ok.json()["allowed"] is True
    no = api.get("/api/v1/browser/check-url", params={"url": "https://yougov.com"}).json()
    assert no["allowed"] is False and "allowlist" in no["reason"]


def test_create_queues_run(api: TestClient, queued: list[int]) -> None:
    res = api.post("/api/v1/browser/runs", json={"url": "http://localhost:8765/survey"})
    assert res.status_code == 201
    run = res.json()
    assert run["status"] == "queued" and queued == [run["id"]]
    detail = api.get(f"/api/v1/browser/runs/{run['id']}").json()
    assert detail["logs"] == [] and detail["approvals"] == []
    assert [r["id"] for r in api.get("/api/v1/browser/runs").json()] == [run["id"]]


def test_create_rejects_off_allowlist_and_unknown_survey(
    api: TestClient, queued: list[int]
) -> None:
    res = api.post("/api/v1/browser/runs", json={"url": "https://www.toluna.com/"})
    assert res.status_code == 422 and "allowlist" in res.json()["detail"]
    res = api.post("/api/v1/browser/runs", json={"url": "http://localhost/", "survey_id": 999999})
    assert res.status_code == 422
    assert queued == []


def test_session_limit(api: TestClient, queued: list[int]) -> None:
    for _ in range(2):
        assert (
            api.post("/api/v1/browser/runs", json={"url": "http://localhost/"}).status_code == 201
        )
    res = api.post("/api/v1/browser/runs", json={"url": "http://localhost/"})
    assert res.status_code == 409


def test_cancel_queued_and_delete(api: TestClient, queued: list[int]) -> None:
    run = api.post("/api/v1/browser/runs", json={"url": "http://localhost/"}).json()
    assert api.delete(f"/api/v1/browser/runs/{run['id']}").status_code == 409
    c = api.post(f"/api/v1/browser/runs/{run['id']}/cancel").json()
    assert c["status"] == "cancelled" and c["cancel_requested"] is True
    assert api.post(f"/api/v1/browser/runs/{run['id']}/cancel").status_code == 409
    assert api.delete(f"/api/v1/browser/runs/{run['id']}").status_code == 204
    assert api.get(f"/api/v1/browser/runs/{run['id']}").status_code == 404


def test_disabled(api: TestClient, queued: list[int], monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "browser_enabled", False)
    res = api.post("/api/v1/browser/runs", json={"url": "http://localhost/"})
    assert res.status_code == 503


def _run(db: Session, status: str = "running") -> BrowserRun:
    r = BrowserRun(start_url="http://localhost/", status=status)
    db.add(r)
    db.commit()
    return r


def test_store_approval_flow_and_notifications(
    api: TestClient, db_session: Session, store: DbRunStore
) -> None:
    run = _run(db_session)
    aid = store.request_approval(run.id, "autofill", "Fill 2 fields", {"items": []}, 60)
    pending = api.get("/api/v1/browser/approvals").json()
    assert [a["id"] for a in pending] == [aid]
    kinds = [n["kind"] for n in api.get("/api/v1/notifications").json()]
    assert "approval_required" in kinds

    assert api.post(f"/api/v1/browser/approvals/{aid}/approve").json()["status"] == "approved"
    assert store.approval_status(aid) == "approved"
    assert api.post(f"/api/v1/browser/approvals/{aid}/reject").status_code == 409

    store.log(run.id, "info", "hello", {"k": 1})
    store.update(run.id, status="failed", error="boom")
    db_session.expire_all()  # the API shares this session in tests; real requests do not
    detail = api.get(f"/api/v1/browser/runs/{run.id}").json()
    assert detail["logs"][0]["message"] == "hello"
    assert detail["status"] == "failed"
    assert "workflow_failure" in [n["kind"] for n in api.get("/api/v1/notifications").json()]


def test_expired_approval_cannot_be_approved(api: TestClient, db_session: Session) -> None:
    run = _run(db_session)
    a = BrowserApproval(
        run_id=run.id,
        kind="user_action",
        summary="x",
        status="pending",
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )
    db_session.add(a)
    db_session.commit()
    res = api.post(f"/api/v1/browser/approvals/{a.id}/approve")
    assert res.status_code == 409 and "expired" in res.json()["detail"]


def test_approval_service_sees_cancel(db_session: Session, store: DbRunStore) -> None:
    from app.browser.approval import RunCancelledError

    run = _run(db_session)
    run.cancel_requested = True
    db_session.commit()
    svc = HumanApprovalService(store, 5, poll_seconds=0.01)
    with pytest.raises(RunCancelledError):
        svc.ask(run.id, "user_action", "x", {})


def test_autofill_facts_exclude_sensitive_and_inactive(
    db_session: Session, store: DbRunStore
) -> None:
    db_session.add_all(
        [
            ProfileFact(category="demographics", label="City", value="Hanoi"),
            ProfileFact(category="sensitive", label="Condition", value="x", is_sensitive=True),
            ProfileFact(category="demographics", label="Old city", value="y", is_active=False),
        ]
    )
    db_session.commit()
    assert [f.label for f in store.autofill_facts()] == ["City"]


def test_recover_interrupted_runs(db_session: Session) -> None:
    running = _run(db_session, "running")
    waiting = _run(db_session, "waiting_for_user")
    done = _run(db_session, "completed")
    db_session.add(
        BrowserApproval(
            run_id=waiting.id,
            kind="user_action",
            summary="x",
            status="pending",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
    )
    db_session.commit()
    assert recover_interrupted_runs(db_session) == 2
    for r in (running, waiting, done):
        db_session.refresh(r)
    assert running.status == "failed" and "restarted" in (running.error or "")
    assert waiting.status == "failed"
    assert done.status == "completed"
