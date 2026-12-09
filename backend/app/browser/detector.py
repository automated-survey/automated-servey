"""Classify a page from supported, visible signals. No guessing past what the page shows."""

import re
from dataclasses import dataclass, field
from enum import StrEnum

from app.browser.snapshot import PageSnapshot


class PageKind(StrEnum):
    CAPTCHA = "captcha"  # human verification. Never solved or bypassed by the engine.
    LOGIN = "login"  # sign-in or authentication. The user signs in themselves.
    RESTRICTED = "restricted"  # access denied, rate limited, or automation not welcome
    ELIGIBILITY = "eligibility"  # declarations or consent the user must make personally
    SURVEY = "survey"  # survey questions
    COMPLETE = "complete"  # thank-you / end page
    UNKNOWN = "unknown"


CAPTCHA_IFRAME = re.compile(
    r"recaptcha|hcaptcha|challenges\.cloudflare|turnstile|arkoselabs|funcaptcha", re.I
)
CAPTCHA_TEXT = re.compile(
    r"verify (that )?you are (a )?human|i'?m not a robot|complete the captcha|security check|"
    r"are you a robot",
    re.I,
)
RESTRICTED_TEXT = re.compile(
    r"access denied|forbidden|too many requests|automated (access|traffic|browsing) (is )?"
    r"(not allowed|prohibited|detected)|unusual traffic",
    re.I,
)
ELIGIBILITY_TEXT = re.compile(
    r"\bi (confirm|certify|declare|agree|consent|acknowledge)\b|\bi am (eligible|over|at least)\b|"
    r"terms (and|&) conditions|privacy (policy|notice)",
    re.I,
)
COMPLETE_TEXT = re.compile(r"thank you for (completing|taking|your (time|participation))", re.I)
SURVEY_TEXT = re.compile(
    r"\bquestion\b|\bsurvey\b|\bwhich of the following\b|\bhow (often|many|much)\b", re.I
)


@dataclass(frozen=True)
class Detection:
    kind: PageKind
    reasons: list[str] = field(default_factory=list)

    @property
    def needs_user(self) -> bool:
        return self.kind in (PageKind.CAPTCHA, PageKind.LOGIN, PageKind.ELIGIBILITY)

    @property
    def must_stop(self) -> bool:
        return self.kind is PageKind.RESTRICTED


class SurveyPageDetector:
    """Order matters: anything that blocks automation wins over survey signals."""

    def detect(self, s: PageSnapshot) -> Detection:
        text = f"{s.title}\n{' '.join(s.headings)}\n{s.text_excerpt}"

        # 1. Restricted: HTTP status, explicit robots meta, or access-denied text.
        if s.http_status in (401, 403, 429, 451):
            return Detection(PageKind.RESTRICTED, [f"HTTP {s.http_status}"])
        robots = s.meta.get("robots", "").lower()
        if "noai" in robots or "noautomation" in robots:
            return Detection(PageKind.RESTRICTED, [f"robots meta: {robots}"])
        if RESTRICTED_TEXT.search(text):
            return Detection(PageKind.RESTRICTED, ["page says access is denied or limited"])

        # 2. CAPTCHA / human verification.
        reasons = [f"iframe {src}" for src in s.iframe_srcs if CAPTCHA_IFRAME.search(src)]
        if any("captcha" in (f.name or "").lower() for f in s.fields):
            reasons.append("captcha form field")
        if CAPTCHA_TEXT.search(text):
            reasons.append("human verification text")
        if reasons:
            return Detection(PageKind.CAPTCHA, reasons)

        # 3. Sign-in.
        if any(f.type == "password" for f in s.fields):
            return Detection(PageKind.LOGIN, ["password field"])

        if COMPLETE_TEXT.search(text):
            return Detection(PageKind.COMPLETE, ["completion text"])

        # 4. Declarations: consent checkboxes or declaration wording next to form fields.
        declaration_fields = [
            f
            for f in s.fields
            if f.type == "checkbox" and f.label and ELIGIBILITY_TEXT.search(f.label)
        ]
        questions = [f for f in s.fields if f.type not in ("hidden", "submit", "button")]
        if (
            declaration_fields
            and len(declaration_fields) == len([f for f in questions if f.type == "checkbox"])
            and len(questions) == len(declaration_fields)
        ):
            return Detection(PageKind.ELIGIBILITY, ["only declaration checkboxes on the page"])

        # 5. Survey questions.
        if questions and (
            s.data_attrs or SURVEY_TEXT.search(text) or any(f.profile_key for f in questions)
        ):
            why = ["form fields"]
            if s.data_attrs:
                why.append("data-survey attributes")
            if declaration_fields:
                why.append("also has declarations (never filled)")
            return Detection(PageKind.SURVEY, why)

        if declaration_fields:
            return Detection(PageKind.ELIGIBILITY, ["declaration checkbox"])
        return Detection(PageKind.UNKNOWN, ["no supported survey signals"])
