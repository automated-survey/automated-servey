"""Pure tests: URL policy, page detection and autofill planning. No browser, no database."""

import pytest

from app.browser.autofill import FactRef, plan_autofill
from app.browser.detector import PageKind, SurveyPageDetector
from app.browser.inspector import capture_metadata
from app.browser.policy import UrlPolicy
from app.browser.snapshot import FieldInfo, PageSnapshot


def snap(**kw: object) -> PageSnapshot:
    base: dict[str, object] = {
        "url": "http://localhost/x",
        "http_status": 200,
        "title": "",
        "headings": [],
        "text_excerpt": "",
        "fields": [],
        "buttons": [],
        "iframe_srcs": [],
        "meta": {},
        "data_attrs": {},
    }
    base.update(kw)
    return PageSnapshot(**base)  # type: ignore[arg-type]


def field(type_: str = "text", label: str | None = "City", **kw: object) -> FieldInfo:
    return FieldInfo(
        selector=kw.pop("selector", "#f"),  # type: ignore[arg-type]
        tag="input",
        type=type_,
        name=kw.pop("name", None),  # type: ignore[arg-type]
        label=label,
        profile_key=kw.pop("profile_key", None),  # type: ignore[arg-type]
        options=kw.pop("options", []),  # type: ignore[arg-type]
    )


# -- URL policy -------------------------------------------------------------------------------

POLICY = UrlPolicy(["localhost", "127.0.0.1", "example.org"])


@pytest.mark.parametrize(
    "url",
    ["http://localhost:8765/survey", "https://example.org/a", "https://sub.example.org/b"],
)
def test_policy_allows_listed_hosts(url: str) -> None:
    assert POLICY.check(url).allowed


@pytest.mark.parametrize(
    ("url", "why"),
    [
        ("https://yougov.com/", "not on the browser allowlist"),
        ("https://evilexample.org/", "not on the browser allowlist"),
        ("https://example.org.evil.com/", "not on the browser allowlist"),
        ("file:///etc/passwd", "Only http and https"),
        ("javascript:alert(1)", "Only http and https"),
        ("http://user:pw@localhost/", "username or password"),
        ("http://localhost:99999/", "not a valid URL"),
        ("http:///nohost", "no host"),
    ],
)
def test_policy_blocks(url: str, why: str) -> None:
    d = POLICY.check(url)
    assert not d.allowed and why in d.reason


def test_empty_allowlist_blocks_everything() -> None:
    assert not UrlPolicy([]).check("http://localhost/").allowed


# -- detector --------------------------------------------------------------------------------

D = SurveyPageDetector()


@pytest.mark.parametrize("status", [401, 403, 429, 451])
def test_restricted_status(status: int) -> None:
    assert D.detect(snap(http_status=status)).kind is PageKind.RESTRICTED


def test_restricted_text_beats_survey() -> None:
    s = snap(
        text_excerpt="Automated access is not allowed", fields=[field()], data_attrs={"a": "1"}
    )
    assert D.detect(s).kind is PageKind.RESTRICTED


def test_captcha_iframe_and_text() -> None:
    assert D.detect(snap(iframe_srcs=["https://www.google.com/recaptcha/api2"])).kind is (
        PageKind.CAPTCHA
    )
    assert D.detect(snap(title="Please verify you are human")).kind is PageKind.CAPTCHA
    assert D.detect(snap(iframe_srcs=["https://hcaptcha.com/x"], fields=[field()])).needs_user


def test_login() -> None:
    d = D.detect(snap(fields=[field("email", "Email"), field("password", "Password")]))
    assert d.kind is PageKind.LOGIN and d.needs_user


def test_declaration_only_page() -> None:
    s = snap(
        fields=[
            field("checkbox", "I am at least 18 years old"),
            field("checkbox", "I agree to the terms and conditions"),
        ]
    )
    assert D.detect(s).kind is PageKind.ELIGIBILITY


def test_survey_with_declaration_is_survey() -> None:
    s = snap(
        title="Coffee survey",
        fields=[field("text", "City"), field("checkbox", "I confirm my answers are honest")],
    )
    d = D.detect(s)
    assert d.kind is PageKind.SURVEY
    assert any("never filled" in r for r in d.reasons)


def test_complete_and_unknown() -> None:
    assert D.detect(snap(title="Thank you for completing")).kind is PageKind.COMPLETE
    assert D.detect(snap(title="Blog")).kind is PageKind.UNKNOWN


# -- autofill planning -----------------------------------------------------------------------

FACTS = [
    FactRef(1, "City", "Hanoi"),
    FactRef(2, "Country", "Vietnam"),
    FactRef(3, "Household size", "3"),
    FactRef(4, "I confirm my answers are honest", "yes"),
]


def test_plan_matches_labels_and_profile_keys() -> None:
    s = snap(
        fields=[
            field("text", "City", selector="#city"),
            field("select", "Country", selector="#country", options=["", "Vietnam", "Germany"]),
            field(
                "radio",
                "How many people live in your household?",
                selector="input[name=hh]",
                profile_key="Household size",
                options=["1", "2", "3", "4+"],
            ),
            field("number", "Question 4: cups per day", selector="#cups"),
        ]
    )
    plan = {i.selector: i.value for i in plan_autofill(s, FACTS)}
    assert plan == {"#city": "Hanoi", "#country": "Vietnam", "input[name=hh]": "3"}


def test_plan_never_fills_declarations_or_secrets() -> None:
    s = snap(
        fields=[
            field("checkbox", "I confirm my answers are honest"),
            field("password", "City"),
            field("hidden", "City"),
            field("text", "I agree to the terms and conditions"),
        ]
    )
    assert plan_autofill(s, FACTS + [FactRef(9, "I agree to the terms and conditions", "x")]) == []


def test_plan_skips_ambiguous_or_missing_options() -> None:
    s = snap(fields=[field("select", "Country", options=["Germany", "France"])])
    assert plan_autofill(s, FACTS) == []
    s2 = snap(fields=[field("select", "Country", options=["Vietnam", "vietnam"])])
    assert plan_autofill(s2, FACTS) == []


def test_capture_metadata_uses_explicit_signals_only() -> None:
    s = snap(
        title="Page title",
        data_attrs={"surveyId": "T-1", "surveyDuration": "8"},
        meta={"survey:reward": "0.75", "survey:currency": "USD"},
        fields=[field()],
    )
    assert capture_metadata(s) == {
        "title": "Page title",
        "external_id": "T-1",
        "estimated_reward": "0.75",
        "reward_currency": "USD",
        "estimated_duration_minutes": "8",
        "question_count": 1,
    }
