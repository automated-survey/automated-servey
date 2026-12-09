"""Plain data the inspector reads from a page. No Playwright types, so it is easy to test."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class FieldInfo:
    """One form control. `selector` is a CSS selector the engine can use to find it again."""

    selector: str
    tag: str  # input, select, textarea
    type: str  # text, number, radio, checkbox, select, email, password, hidden, ...
    name: str | None
    label: str | None
    profile_key: str | None  # value of a data-profile-field attribute, if the site provides one
    options: list[str] = field(default_factory=list)
    required: bool = False
    value: str | None = None


@dataclass(frozen=True)
class PageSnapshot:
    url: str
    http_status: int | None
    title: str
    headings: list[str]
    text_excerpt: str  # first ~2000 characters of visible text
    fields: list[FieldInfo]
    buttons: list[str]
    iframe_srcs: list[str]
    meta: dict[str, str]  # selected <meta> tags (name/property -> content)
    data_attrs: dict[str, str]  # data-survey-* attributes on <body> or [data-survey]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
