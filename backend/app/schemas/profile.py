from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models.profile import QuestionCategory

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Value = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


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


class FactUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: QuestionCategory | None = None
    label: Label | None = None
    value: Value | None = None
    share_with_ai: bool | None = None
    is_sensitive: bool | None = None
    is_active: bool | None = None


class FactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: QuestionCategory
    label: str
    value: str
    share_with_ai: bool
    is_sensitive: bool
    is_active: bool
    source: str
    last_confirmed_at: datetime
    created_at: datetime
    updated_at: datetime
