from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.models.profile import QuestionCategory

QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)
]
Option = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


# ---- requests ------------------------------------------------------------


class TranslateRequest(BaseModel):
    text: QuestionText


class QuestionRequest(BaseModel):
    question: QuestionText
    options: list[Option] = Field(default_factory=list, max_length=100)


class DraftRequest(QuestionRequest):
    # Categories from /classify. Used to pick which facts to share.
    categories: list[QuestionCategory] = Field(default_factory=list, max_length=10)
    user_notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] | None = (
        None
    )


# ---- model outputs (structured output schemas) ---------------------------


class TranslationResult(BaseModel):
    translation: str
    notes: list[str] = Field(description="Short notes on ambiguous or untranslatable terms")


class VocabularyItem(BaseModel):
    term: str
    meaning_vi: str


class ExplanationResult(BaseModel):
    translation: str
    what_is_being_asked: str = Field(description="Plain Vietnamese explanation")
    ambiguities: list[str]
    vocabulary: list[VocabularyItem]
    requires_personal_experience: bool


class ClassificationResult(BaseModel):
    primary: QuestionCategory
    categories: list[QuestionCategory]
    requires_personal_experience: bool
    is_sensitive: bool
    is_eligibility: bool
    reason: str = Field(description="One short sentence, in Vietnamese")


class DraftModelOutput(BaseModel):
    status: Literal["draft", "needs_input"]
    suggested_answer: str | None
    selected_options: list[str]
    based_on_fact_ids: list[int]
    missing_information: list[str]


# ---- API responses -------------------------------------------------------


class SharedFact(BaseModel):
    id: int
    label: str


class DraftResponse(BaseModel):
    status: Literal["draft", "needs_input", "blocked"]
    suggested_answer: str | None = None
    selected_options: list[str] = Field(default_factory=list)
    based_on_facts: list[SharedFact] = Field(default_factory=list)
    facts_shared: list[SharedFact] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    message: str
    ai_called: bool


class AssistantStatus(BaseModel):
    configured: bool
    model: str | None
    profile_sharing_enabled: bool
