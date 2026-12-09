from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core import database
from app.core.database import get_db
from app.main import create_app


class _OkSession:
    def execute(self, *_: object) -> None:
        return None

    def close(self) -> None:
        return None


class _BrokenSession(_OkSession):
    def execute(self, *_: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("down"))


def _client_with(session: object) -> TestClient:
    app = create_app()

    def _override() -> Iterator[object]:
        yield session

    app.dependency_overrides[get_db] = _override
    return TestClient(app)


def test_health_ok() -> None:
    res = _client_with(_OkSession()).get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["components"]["database"]["status"] == "ok"
    assert body["app"] == "SurveyHub"


def test_health_degraded_when_db_down() -> None:
    res = _client_with(_BrokenSession()).get("/api/v1/health")
    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "degraded"
    assert body["components"]["database"] == {"status": "error", "detail": "database unreachable"}


def test_check_database_is_exported() -> None:
    assert callable(database.check_database)
