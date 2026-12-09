"""Security middleware, settings overview, privacy controls, retention and the backup script."""

import importlib.util
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import redact
from app.models import (
    AIInteraction,
    AutomationJob,
    AutomationLog,
    AutomationRun,
    BrowserRun,
    Earning,
    Notification,
    Platform,
    ProfileFact,
    ProfileSettings,
    Survey,
)
from tests.conftest import requires_db

# -- middleware (no database) -------------------------------------------------------------------


@pytest.fixture
def token_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr(get_settings(), "api_token", "s3cret-token")
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c


def test_token_required_when_set(token_client: TestClient) -> None:
    assert token_client.get("/api/v1/health").status_code in (200, 503)  # public
    r = token_client.get("/api/v1/platforms")
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"
    bad = token_client.get("/api/v1/platforms", headers={"Authorization": "Bearer nope"})
    assert bad.status_code == 401
    pre = token_client.options(
        "/api/v1/platforms",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert pre.status_code == 200  # CORS preflight never needs the token


def test_unknown_host_rejected(client: TestClient) -> None:
    r = client.get("/api/v1/health", headers={"Host": "evil.example"})
    assert r.status_code == 400


def test_security_headers(client: TestClient) -> None:
    r = client.get("/api/v1/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"


def test_cors_rejects_other_origins(client: TestClient) -> None:
    r = client.options(
        "/api/v1/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in r.headers


def test_bearer_tokens_redacted_in_logs() -> None:
    assert "abc123" not in redact("Authorization: Bearer abc123")


# -- backup script ----------------------------------------------------------------------------


def _backup_module() -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "scripts" / "backup.py"
    spec = importlib.util.spec_from_file_location("backup_script", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_backup_url_parsing_keeps_password_off_the_command_line() -> None:
    b = _backup_module()
    args, env = b.libpq_args("postgresql+psycopg://user:p%40ss@db.local:5433/survey")
    assert args == ["-h", "db.local", "-p", "5433", "-d", "survey", "-U", "user"]
    assert env["PGPASSWORD"] == "p@ss" and "p@ss" not in " ".join(args)
    with pytest.raises(ValueError):
        b.libpq_args("mysql://x@y/z")


def test_backup_verify_rejects_tampered_file(tmp_path: Path) -> None:
    b = _backup_module()
    f = tmp_path / "x.dump"
    f.write_bytes(b"data")
    with pytest.raises(SystemExit, match="Missing checksum"):
        b.verify(f)
    Path(f"{f}.sha256").write_text(f"{b.sha256(f)}  x.dump\n")
    f.write_bytes(b"changed")
    with pytest.raises(SystemExit, match="Checksum mismatch"):
        b.verify(f)


# -- settings and privacy (database) -----------------------------------------------------------


def _seed(db: Session) -> None:
    pid = db.scalar(select(Platform.id).where(Platform.slug == "yougov"))
    assert pid is not None
    s = Survey(platform_id=pid, title="S", status="completed")
    db.add_all(
        [
            ProfileFact(category="demographics", label="City", value="Hanoi"),
            s,
            AIInteraction(kind="translate", model="m", input_chars=3, succeeded=True),
            Notification(kind="new_survey", title="n"),
            BrowserRun(start_url="http://localhost/", status="completed"),
        ]
    )
    db.flush()
    db.add(
        Earning(
            platform_id=pid,
            survey_id=s.id,
            amount=1,
            currency="USD",
            status="pending",
            earned_at=datetime.now(UTC),
        )
    )
    settings = db.get(ProfileSettings, 1)
    assert settings is not None
    settings.ai_profile_sharing = True
    db.commit()


@requires_db
def test_settings_never_returns_secrets(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "sk-ant-very-secret")
    body = api.get("/api/v1/settings").json()
    assert body["ai"]["configured"] is True
    assert "sk-ant" not in str(body)
    assert body["security"]["api_token_set"] is False
    assert body["database_revision"]


@requires_db
def test_summary_export_and_scoped_delete(api: TestClient, db_session: Session) -> None:
    _seed(db_session)
    summary = api.get("/api/v1/privacy/summary").json()
    assert summary["profile_facts"] == 1 and summary["surveys"] >= 1

    exp = api.get("/api/v1/privacy/export")
    assert "attachment" in exp.headers["content-disposition"]
    data = exp.json()
    assert data["format"] == "survey-hub-export/1"
    assert data["profile_facts"][0]["value"] == "Hanoi"

    assert api.post("/api/v1/privacy/delete", json={"scope": "profile"}).status_code == 422
    res = api.post("/api/v1/privacy/delete", json={"scope": "profile", "confirm": "DELETE"})
    assert res.json()["profile_facts"] == 1
    db_session.expire_all()
    settings = db_session.get(ProfileSettings, 1)
    assert settings is not None and settings.ai_profile_sharing is False
    kept = db_session.scalar(select(func.count()).select_from(Survey))
    assert kept is not None and kept >= 1  # other scopes kept


@requires_db
def test_delete_all(api: TestClient, db_session: Session) -> None:
    _seed(db_session)
    res = api.post("/api/v1/privacy/delete", json={"scope": "all", "confirm": "DELETE"}).json()
    assert res["surveys"] >= 1 and res["earnings"] == 1 and res["ai_interactions"] == 1
    db_session.expire_all()
    for model in (ProfileFact, Survey, Earning, Notification, AIInteraction, BrowserRun):
        assert db_session.scalar(select(func.count()).select_from(model)) == 0
    assert db_session.scalar(select(func.count()).select_from(Platform)) == 3  # config stays


@requires_db
def test_delete_refused_while_browser_run_open(api: TestClient, db_session: Session) -> None:
    db_session.add(BrowserRun(start_url="http://localhost/", status="running"))
    db_session.commit()
    res = api.post("/api/v1/privacy/delete", json={"scope": "browser_history", "confirm": "DELETE"})
    assert res.status_code == 409


@requires_db
def test_retention_purge(api: TestClient, db_session: Session) -> None:
    old = datetime.now(UTC) - timedelta(days=200)
    pid = db_session.scalar(select(Platform.id).where(Platform.slug == "toluna"))
    j = AutomationJob(
        workflow_type="data_sync", platform_id=pid, state="paused", interval_minutes=60
    )
    db_session.add(j)
    db_session.flush()
    old_run = AutomationRun(job_id=j.id, trigger="manual", status="succeeded", started_at=old)
    db_session.add(old_run)
    db_session.flush()
    db_session.add_all(
        [
            AutomationLog(run_id=old_run.id, level="info", message="x", created_at=old),
            AIInteraction(kind="t", model="m", input_chars=1, succeeded=True, created_at=old),
            AIInteraction(kind="t", model="m", input_chars=1, succeeded=True),
            Notification(kind="new_survey", title="old read", created_at=old, read_at=old),
            Notification(kind="new_survey", title="old unread", created_at=old),
        ]
    )
    db_session.commit()
    res = api.post("/api/v1/privacy/purge").json()
    assert res["ai_interactions"] == 1 and res["automation_runs"] == 1
    assert res["notifications"] == 1  # unread notifications are kept
    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(AIInteraction)) == 1
