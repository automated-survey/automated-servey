"""Saved answers with per-field approval, page translation, and survey ranking."""

from collections.abc import Iterator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.browser.autofill import FactRef, fillable_questions, plan_autofill
from app.browser.snapshot import FieldInfo, PageSnapshot
from app.models import BrowserApproval, BrowserRun, Platform, Survey
from tests.conftest import requires_db
from tests.fakes import FakeProvider


def snap(*fields: FieldInfo) -> PageSnapshot:
    return PageSnapshot(
        url="http://localhost/s",
        http_status=200,
        title="t",
        headings=[],
        text_excerpt="",
        fields=list(fields),
        buttons=[],
        iframe_srcs=[],
        meta={},
        data_attrs={},
    )


def text_field(label: str, sel: str = "#a") -> FieldInfo:
    return FieldInfo(
        selector=sel, tag="input", type="text", name=None, label=label, profile_key=None
    )


# -- matching (no DB) ---------------------------------------------------------------------------


def test_alias_is_an_exact_match() -> None:
    fact = FactRef(1, "Job", "Teacher", ("What is your current occupation?",))
    plan = plan_autofill(snap(text_field("What is your current occupation?")), [fact])
    assert [(p.value, p.match) for p in plan] == [("Teacher", "exact")]


def test_similar_wording_matches_but_unrelated_does_not() -> None:
    fact = FactRef(1, "Job", "Teacher", ("What is your current occupation?",))
    close = plan_autofill(snap(text_field("Please tell us your current occupation")), [fact])
    assert [(p.value, p.match) for p in close] == [("Teacher", "similar")]
    far = plan_autofill(snap(text_field("What is your favourite occupation game?")), [fact])
    assert far == []


def test_two_equally_close_facts_mean_no_match() -> None:
    facts = [
        FactRef(1, "A", "x", ("current occupation title",)),
        FactRef(2, "B", "y", ("occupation title current",)),
    ]
    assert plan_autofill(snap(text_field("Your current occupation title")), facts) == []


def test_eligibility_wording_is_never_matched() -> None:
    fact = FactRef(1, "Age check", "yes", ("I am over 18 years old",))
    assert plan_autofill(snap(text_field("I am over 18 years old")), [fact]) == []


def test_fillable_questions_skip_checkboxes_and_flag_declarations() -> None:
    cb = FieldInfo(
        selector="#c", tag="input", type="checkbox", name="c", label="Agree", profile_key=None
    )
    qs = fillable_questions(snap(text_field("City"), cb, text_field("I confirm I live here", "#d")))
    assert [(q["label"], q["answer_yourself"]) for q in qs] == [
        ("City", False),
        ("I confirm I live here", True),
    ]


# -- API ----------------------------------------------------------------------------------------


@pytest.fixture
def ai(api: TestClient) -> Iterator[FakeProvider]:
    from app.ai.provider import get_ai_provider

    fake = FakeProvider()
    api.app.dependency_overrides[get_ai_provider] = lambda: fake  # type: ignore[attr-defined]
    yield fake


def _run_with_questions(db: Session) -> BrowserRun:
    r = BrowserRun(
        start_url="http://localhost/s",
        status="completed",
        captured={
            "title": "Coffee",
            "questions": [
                {"selector": "#city", "label": "City", "type": "text", "options": []},
                {
                    "selector": "#hh",
                    "label": "How many people live in your household?",
                    "type": "radio",
                    "options": ["1", "2", "3"],
                },
            ],
        },
    )
    db.add(r)
    db.commit()
    return r


@requires_db
def test_fact_aliases_round_trip(api: TestClient) -> None:
    res = api.post(
        "/api/v1/profile/facts",
        json={
            "category": "demographics",
            "label": "Job",
            "value": "Teacher",
            "question_aliases": [" What is your job? ", "what is your job?", "Occupation"],
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["question_aliases"] == ["What is your job?", "Occupation"]
    upd = api.patch(
        f"/api/v1/profile/facts/{body['id']}", json={"question_aliases": ["Your occupation"]}
    )
    assert upd.json()["question_aliases"] == ["Your occupation"]


@requires_db
def test_partial_autofill_approval(api: TestClient, db_session: Session) -> None:
    run = _run_with_questions(db_session)
    items = [{"selector": "#city", "value": "Hanoi"}, {"selector": "#hh", "value": "3"}]
    a = BrowserApproval(
        run_id=run.id,
        kind="autofill",
        summary="Fill 2",
        payload={"items": items},
        status="pending",
        expires_at=run.created_at.replace(year=2099),
    )
    other = BrowserApproval(
        run_id=run.id,
        kind="user_action",
        summary="Your turn",
        payload={},
        status="pending",
        expires_at=run.created_at.replace(year=2099),
    )
    db_session.add_all([a, other])
    db_session.commit()

    url = f"/api/v1/browser/approvals/{a.id}/approve"
    assert api.post(url, json={"selectors": ["#nope"]}).status_code == 422
    assert (
        api.post(
            f"/api/v1/browser/approvals/{other.id}/approve", json={"selectors": []}
        ).status_code
        == 422
    )
    res = api.post(url, json={"selectors": ["#hh"]})
    assert res.status_code == 200
    assert res.json()["payload"]["approved_selectors"] == ["#hh"]


@requires_db
def test_translate_page_calls_ai_once_and_keeps_the_result(
    api: TestClient, db_session: Session, ai: FakeProvider
) -> None:
    run = _run_with_questions(db_session)
    ai.outputs["PageTranslation"] = {
        "items": [
            {
                "index": 1,
                "question_vi": "Nhà bạn có mấy người?",
                "options_vi": ["1", "2", "3"],
                "explanation_vi": "Hỏi số người sống cùng.",
            },
            {"index": 0, "question_vi": "Thành phố", "explanation_vi": "Nơi bạn sống."},
            {"index": 7, "question_vi": "bogus", "explanation_vi": "x"},
        ]
    }
    res = api.post(f"/api/v1/browser/runs/{run.id}/translate")
    assert res.status_code == 200, res.text
    assert [i["index"] for i in res.json()["items"]] == [0, 1]
    assert "[1] How many people live in your household?\n  - 1" in ai.calls[0]["user"]

    again = api.post(f"/api/v1/browser/runs/{run.id}/translate")
    assert again.json() == res.json() and len(ai.calls) == 1


@requires_db
def test_translate_needs_questions_and_ai(api: TestClient, db_session: Session) -> None:
    from app.ai.provider import get_ai_provider

    empty = BrowserRun(start_url="http://localhost/", status="completed", captured={})
    db_session.add(empty)
    db_session.commit()
    api.app.dependency_overrides[get_ai_provider] = lambda: None  # type: ignore[attr-defined]
    assert api.post(f"/api/v1/browser/runs/{empty.id}/translate").status_code == 422
    run = _run_with_questions(db_session)
    assert api.post(f"/api/v1/browser/runs/{run.id}/translate").status_code == 503


@requires_db
def test_best_surveys_rank_by_reward_per_minute(api: TestClient, db_session: Session) -> None:
    pid = db_session.scalar(select(Platform.id).where(Platform.slug == "toluna"))
    assert pid is not None

    def add(title: str, reward: str | None, minutes: int | None, status: str = "available") -> None:
        db_session.add(
            Survey(
                platform_id=pid,
                title=title,
                status=status,
                estimated_reward=Decimal(reward) if reward else None,
                reward_currency="USD" if reward else None,
                estimated_duration_minutes=minutes,
            )
        )

    add("Slow", "1.00", 20)  # 0.05/min
    add("Quick", "0.50", 5)  # 0.10/min
    add("Unknown time", "2.00", None)
    add("Done", "9.00", 1, status="completed")
    db_session.commit()

    best = api.get("/api/v1/surveys/best").json()
    assert [s["title"] for s in best] == ["Quick", "Slow"]
    assert Decimal(best[0]["reward_per_minute"]) == Decimal("0.1")

    page = api.get(
        "/api/v1/surveys",
        params={"sort": "reward_per_minute", "order": "desc", "status": "available"},
    ).json()
    titles = [s["title"] for s in page["items"]]
    assert titles.index("Quick") < titles.index("Slow") < titles.index("Unknown time")
