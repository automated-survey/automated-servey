from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.provider import AIError, get_ai_provider
from app.core.database import get_db
from app.main import create_app
from app.models import AIInteraction
from tests.conftest import requires_db
from tests.fakes import FakeProvider

pytestmark = requires_db
A = "/api/v1/assistant"
P = "/api/v1/profile"


@pytest.fixture
def fake() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def ai(db_session: Session, fake: FakeProvider) -> Iterator[TestClient]:
    app = create_app()

    def _db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_ai_provider] = lambda: fake
    with TestClient(app) as c:
        yield c


@pytest.fixture
def no_ai(db_session: Session) -> Iterator[TestClient]:
    app = create_app()

    def _db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_ai_provider] = lambda: None
    with TestClient(app) as c:
        yield c


def _fact(c: TestClient, **kw: Any) -> dict[str, Any]:
    body = {"category": "household", "label": "Household size", "value": "3 people", **kw}
    res = c.post(f"{P}/facts", json=body)
    assert res.status_code == 201, res.text
    return res.json()  # type: ignore[no-any-return]


def _share_all(c: TestClient, on: bool = True) -> None:
    assert c.patch(f"{P}/settings", json={"ai_profile_sharing": on}).status_code == 200


# ---- configuration ---------------------------------------------------------


def test_not_configured_returns_503(no_ai: TestClient) -> None:
    res = no_ai.post(f"{A}/translate", json={"text": "Hello"})
    assert res.status_code == 503
    assert "ANTHROPIC_API_KEY" in res.json()["detail"]
    assert no_ai.get(f"{A}/status").json()["configured"] is False


def test_status(ai: TestClient) -> None:
    s = ai.get(f"{A}/status").json()
    assert s == {"configured": True, "model": "fake-model", "profile_sharing_enabled": False}


# ---- translate / explain / classify ------------------------------------------


def test_translate_logs_metadata_only(
    ai: TestClient, fake: FakeProvider, db_session: Session
) -> None:
    fake.outputs["TranslationResult"] = {"translation": "Xin chào", "notes": []}
    res = ai.post(f"{A}/translate", json={"text": "Hello secret-ish text"})
    assert res.status_code == 200
    assert res.json()["translation"] == "Xin chào"
    assert fake.calls[0]["effort"] == "low"

    rec = db_session.scalars(select(AIInteraction)).one()
    assert rec.kind == "translate" and rec.succeeded and rec.input_chars > 0
    # No content columns exist; make sure nothing echoes the text.
    assert "secret-ish" not in str(vars(rec))


def test_explain_sends_options(ai: TestClient, fake: FakeProvider) -> None:
    fake.outputs["ExplanationResult"] = {
        "translation": "...",
        "what_is_being_asked": "...",
        "ambiguities": ["'regularly' is vague"],
        "vocabulary": [{"term": "household", "meaning_vi": "hộ gia đình"}],
        "requires_personal_experience": True,
    }
    res = ai.post(f"{A}/explain", json={"question": "How often?", "options": ["Daily", "Never"]})
    assert res.status_code == 200
    assert "- Daily" in fake.calls[0]["user"]


def test_classify_normalizes_flags(ai: TestClient, fake: FakeProvider) -> None:
    fake.outputs["ClassificationResult"] = {
        "primary": "eligibility",
        "categories": ["demographics"],
        "requires_personal_experience": True,
        "is_sensitive": False,
        "is_eligibility": False,
        "reason": "...",
    }
    body = ai.post(f"{A}/classify", json={"question": "Are you 18+?"}).json()
    assert body["categories"] == ["demographics", "eligibility"]
    assert body["is_eligibility"] is True


def test_ai_error_is_502_and_logged(
    ai: TestClient, fake: FakeProvider, db_session: Session
) -> None:
    fake.error = AIError("rate_limit", "The AI service is busy. Try again shortly.")
    res = ai.post(f"{A}/translate", json={"text": "x"})
    assert res.status_code == 502
    rec = db_session.scalars(select(AIInteraction)).one()
    assert rec.succeeded is False and rec.error_type == "rate_limit"


# ---- draft safeguards -----------------------------------------------------------


@pytest.mark.parametrize("cat", ["eligibility", "sensitive"])
def test_draft_blocked_without_ai(ai: TestClient, fake: FakeProvider, cat: str) -> None:
    res = ai.post(f"{A}/draft", json={"question": "q", "categories": [cat]}).json()
    assert res["status"] == "blocked" and res["ai_called"] is False
    assert fake.calls == []


def test_opinion_needs_user_notes(ai: TestClient, fake: FakeProvider) -> None:
    res = ai.post(f"{A}/draft", json={"question": "q", "categories": ["personal_opinions"]}).json()
    assert res["status"] == "needs_input" and res["ai_called"] is False
    assert fake.calls == []


def test_no_shared_facts_no_notes_skips_ai(ai: TestClient, fake: FakeProvider) -> None:
    _fact(ai, share_with_ai=True)  # master switch still off
    res = ai.post(f"{A}/draft", json={"question": "q", "categories": ["household"]}).json()
    assert res["status"] == "needs_input" and res["ai_called"] is False
    assert res["facts_shared"] == []
    assert fake.calls == []


def test_only_consented_facts_in_category_are_sent(ai: TestClient, fake: FakeProvider) -> None:
    _share_all(ai)
    shared = _fact(ai, share_with_ai=True)
    _fact(ai, label="Kids", value="1 child", share_with_ai=False)
    _fact(ai, category="employment", label="Job", value="Nurse", share_with_ai=True)
    inactive = _fact(ai, label="Old address", value="Hanoi", share_with_ai=True)
    ai.patch(f"{P}/facts/{inactive['id']}", json={"is_active": False})

    fake.outputs["DraftModelOutput"] = {
        "status": "draft",
        "suggested_answer": "3",
        "selected_options": ["3", "made-up"],
        "based_on_fact_ids": [shared["id"], 99999],
        "missing_information": [],
    }
    res = ai.post(
        f"{A}/draft",
        json={
            "question": "How many people live in your home?",
            "options": ["1", "2", "3"],
            "categories": ["household"],
        },
    ).json()

    sent = fake.calls[0]["user"]
    assert "3 people" in sent
    assert "1 child" not in sent and "Nurse" not in sent and "Hanoi" not in sent
    assert res["status"] == "draft"
    assert res["selected_options"] == ["3"]  # invented option dropped
    assert res["based_on_facts"] == [{"id": shared["id"], "label": "Household size"}]
    assert "submit it yourself" in res["message"]


def test_ungrounded_draft_becomes_needs_input(ai: TestClient, fake: FakeProvider) -> None:
    _share_all(ai)
    _fact(ai, share_with_ai=True)
    fake.outputs["DraftModelOutput"] = {
        "status": "draft",
        "suggested_answer": "I love coffee",
        "selected_options": [],
        "based_on_fact_ids": [],
        "missing_information": [],
    }
    res = ai.post(f"{A}/draft", json={"question": "q", "categories": ["household"]}).json()
    assert res["status"] == "needs_input"
    assert res["suggested_answer"] is None


def test_notes_allow_opinion_draft(ai: TestClient, fake: FakeProvider) -> None:
    fake.outputs["DraftModelOutput"] = {
        "status": "draft",
        "suggested_answer": "Somewhat agree",
        "selected_options": ["Somewhat agree"],
        "based_on_fact_ids": [],
        "missing_information": [],
    }
    res = ai.post(
        f"{A}/draft",
        json={
            "question": "Prices are fair",
            "options": ["Agree", "Somewhat agree"],
            "categories": ["personal_opinions"],
            "user_notes": "kinda agree, a bit pricey",
        },
    ).json()
    assert res["status"] == "draft"
    assert "kinda agree" in fake.calls[0]["user"]


# ---- profile CRUD ------------------------------------------------------------------


def test_profile_fact_crud(ai: TestClient) -> None:
    f = _fact(ai, is_sensitive=True)
    assert f["share_with_ai"] is False and f["source"] == "user"
    upd = ai.patch(f"{P}/facts/{f['id']}", json={"value": "4 people"}).json()
    assert upd["value"] == "4 people"
    assert upd["last_confirmed_at"] >= f["last_confirmed_at"]
    assert ai.post(f"{P}/facts/{f['id']}/confirm").status_code == 200
    assert len(ai.get(f"{P}/facts", params={"category": "household"}).json()) == 1
    assert ai.get(f"{P}/facts", params={"category": "employment"}).json() == []
    assert ai.delete(f"{P}/facts/{f['id']}").status_code == 204
    assert ai.patch(f"{P}/facts/{f['id']}", json={"value": "x"}).status_code == 404


def test_fact_validation(ai: TestClient) -> None:
    assert (
        ai.post(f"{P}/facts", json={"category": "pets", "label": "a", "value": "b"}).status_code
        == 422
    )
    assert (
        ai.post(
            f"{P}/facts", json={"category": "household", "label": " ", "value": "b"}
        ).status_code
        == 422
    )
