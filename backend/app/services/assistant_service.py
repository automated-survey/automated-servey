"""AI assistant use cases. Human stays in control: nothing is ever submitted from here."""

import json
import logging
from typing import Any, TypeVar

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai import prompts
from app.ai.provider import AIError, AIProvider, Effort
from app.models import AIInteraction, QuestionCategory
from app.schemas.assistant import (
    ClassificationResult,
    DraftModelOutput,
    DraftRequest,
    DraftResponse,
    ExplanationResult,
    QuestionRequest,
    SharedFact,
    TranslationResult,
)
from app.schemas.browser import PageTranslation
from app.services.errors import ServiceError
from app.services.profile_service import ProfileService

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

REVIEW_REMINDER = "Review this yourself. Change anything that isn't true, then submit it yourself."
BLOCKED_CATEGORIES = {QuestionCategory.ELIGIBILITY, QuestionCategory.SENSITIVE}


class AINotConfiguredError(ServiceError):
    status_code = 503


class AIUnavailableError(ServiceError):
    status_code = 502


def _question_block(question: str, options: list[str]) -> str:
    text = f"Question:\n{question}"
    if options:
        text += "\n\nAnswer options:\n" + "\n".join(f"- {o}" for o in options)
    return text


class AssistantService:
    def __init__(self, db: Session, provider: AIProvider | None) -> None:
        self.db = db
        self.provider = provider
        self.profile = ProfileService(db)

    # ---- public use cases ------------------------------------------------

    def translate(self, text: str) -> TranslationResult:
        return self._call("translate", prompts.TRANSLATE, text, TranslationResult, "low")

    def translate_page(self, questions: list[dict[str, Any]]) -> PageTranslation:
        """Translate and explain every question on a survey page in one call."""
        blocks = []
        for i, q in enumerate(questions):
            text = f"[{i}] {q['label']}"
            if q.get("options"):
                text += "\n" + "\n".join(f"  - {o}" for o in q["options"])
            blocks.append(text)
        out = self._call(
            "translate_page", prompts.TRANSLATE_PAGE, "\n\n".join(blocks), PageTranslation, "low"
        )
        # Keep only items that point at a real question, one per question.
        seen: dict[int, Any] = {}
        for item in out.items:
            if 0 <= item.index < len(questions) and item.index not in seen:
                seen[item.index] = item
        out.items = [seen[i] for i in sorted(seen)]
        return out

    def explain(self, req: QuestionRequest) -> ExplanationResult:
        user = _question_block(req.question, req.options)
        return self._call("explain", prompts.EXPLAIN, user, ExplanationResult, "low")

    def classify(self, req: QuestionRequest) -> ClassificationResult:
        user = _question_block(req.question, req.options)
        result = self._call("classify", prompts.CLASSIFY, user, ClassificationResult, "low")
        # Keep flags consistent with categories, whatever the model said.
        cats = set(result.categories) | {result.primary}
        result.categories = sorted(cats, key=list(QuestionCategory).index)
        result.is_sensitive = result.is_sensitive or QuestionCategory.SENSITIVE in cats
        result.is_eligibility = result.is_eligibility or QuestionCategory.ELIGIBILITY in cats
        return result

    def draft(self, req: DraftRequest) -> DraftResponse:
        cats = set(req.categories)

        # Hard stops that never reach the model.
        if cats & BLOCKED_CATEGORIES:
            return DraftResponse(
                status="blocked",
                message=(
                    "Eligibility and sensitive questions must be answered by you directly. "
                    "Survey Hub will not suggest an answer."
                ),
                ai_called=False,
            )
        if QuestionCategory.PERSONAL_OPINIONS in cats and not req.user_notes:
            return DraftResponse(
                status="needs_input",
                missing_information=["Your own opinion, in your words"],
                message="Opinions must come from you. Write your view in the notes first.",
                ai_called=False,
            )

        facts = self.profile.shareable_facts(sorted(cats, key=list(QuestionCategory).index))
        shared = [SharedFact(id=f.id, label=f.label) for f in facts]
        if not facts and not req.user_notes:
            return DraftResponse(
                status="needs_input",
                facts_shared=[],
                missing_information=[
                    "No profile facts are shared for this kind of question, and no notes were given"
                ],
                message=(
                    "Add verified facts in My Profile and allow sharing, or write notes, "
                    "so a suggestion can be based on real information."
                ),
                ai_called=False,
            )

        payload = {
            "facts": [{"id": f.id, "label": f.label, "value": f.value} for f in facts],
            "user_notes": req.user_notes,
        }
        user = (
            _question_block(req.question, req.options)
            + "\n\nVerified information (JSON):\n"
            + json.dumps(payload, ensure_ascii=False)
        )
        out = self._call(
            "draft", prompts.DRAFT, user, DraftModelOutput, "medium", facts_shared=len(facts)
        )

        # Guard against invented content.
        by_id = {f.id: f for f in shared}
        used = [by_id[i] for i in dict.fromkeys(out.based_on_fact_ids) if i in by_id]
        valid_opts = set(req.options)
        selected = [o for o in out.selected_options if o in valid_opts] if req.options else []
        grounded = bool(used) or bool(req.user_notes)

        if out.status == "draft" and out.suggested_answer and grounded:
            return DraftResponse(
                status="draft",
                suggested_answer=out.suggested_answer,
                selected_options=selected,
                based_on_facts=used,
                facts_shared=shared,
                missing_information=out.missing_information,
                message=REVIEW_REMINDER,
                ai_called=True,
            )
        return DraftResponse(
            status="needs_input",
            facts_shared=shared,
            missing_information=out.missing_information
            or ["More information about you is needed to answer this"],
            message="Not enough verified information to suggest an answer.",
            ai_called=True,
        )

    # ---- helpers -----------------------------------------------------------

    def _call(
        self,
        kind: str,
        system: str,
        user: str,
        schema: type[T],
        effort: Effort,
        facts_shared: int = 0,
    ) -> T:
        if self.provider is None:
            raise AINotConfiguredError(
                "AI is not configured. Set ANTHROPIC_API_KEY on the backend."
            )
        record = AIInteraction(
            kind=kind,
            model=self.provider.model,
            input_chars=len(user),
            facts_shared=facts_shared,
            succeeded=False,
        )
        try:
            result = self.provider.structured(
                system=system, user=user, schema=schema, effort=effort
            )
        except AIError as exc:
            record.error_type = exc.kind
            self._save(record)
            logger.warning(
                "ai call failed", extra={"extra_fields": {"kind": kind, "error": exc.kind}}
            )
            raise AIUnavailableError(exc.message) from exc
        record.succeeded = True
        record.input_tokens = result.input_tokens
        record.output_tokens = result.output_tokens
        self._save(record)
        if not isinstance(result.output, schema):
            raise AIUnavailableError("The AI returned an unexpected format.")
        return result.output

    def _save(self, record: AIInteraction) -> None:
        try:
            self.db.add(record)
            self.db.commit()
        except Exception:  # metadata logging must never break the feature
            self.db.rollback()
            logger.exception("could not record ai interaction")
