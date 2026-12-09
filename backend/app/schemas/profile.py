from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.models.profile import QuestionCategory

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Value = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Alias = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Aliases = Annotated[list[Alias], Field(max_length=20)]


def _dedupe(v: list[str] | None) -> list[str] | None:
    if v is None:
        return None
    seen: dict[str, str] = {}
    for a in v:
        seen.setdefault(a.casefold(), a)
    return list(seen.values())


class ProfileSettingsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ai_profile_sharing: bool
    preferred_language: str
    updated_at: datetime


class ProfileSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ai_profile_sharing: bool | None = None
    preferred_language: Annotated[str, StringConstraints(min_length=2, max_length=16)] | None = None


class FactCreate(BaseModel):
    category: QuestionCategory
    label: Label
    value: Value
    share_with_ai: bool = False
    is_sensitive: bool = False
    # Question wordings this answer is for, as surveys phrase them.
    question_aliases: Aliases = Field(default_factory=list)

    _aliases = field_validator("question_aliases")(_dedupe)


class FactUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: QuestionCategory | None = None
    label: Label | None = None
    value: Value | None = None
    share_with_ai: bool | None = None
    is_sensitive: bool | None = None
    is_active: bool | None = None
    question_aliases: Aliases | None = None

    _aliases = field_validator("question_aliases")(_dedupe)


class FactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: QuestionCategory
    label: str
    value: str
    share_with_ai: bool
    is_sensitive: bool
    is_active: bool
    question_aliases: list[str]
    source: str
    last_confirmed_at: datetime
    created_at: datetime
    updated_at: datetime
