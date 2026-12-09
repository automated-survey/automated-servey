"""Model-independent AI provider interface and the Anthropic implementation."""

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, Protocol

import anthropic
from pydantic import BaseModel

from app.core.config import get_settings

logger = logging.getLogger(__name__)

Effort = Literal["low", "medium", "high"]


class AIError(Exception):
    """The AI call failed. `kind` is safe to show and log (no content)."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


@dataclass(frozen=True)
class AIResult[T: BaseModel]:
    output: T
    input_tokens: int | None = None
    output_tokens: int | None = None


class AIProvider(Protocol):
    model: str

    def structured(
        self, *, system: str, user: str, schema: type[BaseModel], effort: Effort
    ) -> AIResult[BaseModel]: ...


class AnthropicProvider:
    """Calls Claude with structured outputs. Only the backend holds the API key."""

    def __init__(self, api_key: str, model: str, timeout: float) -> None:
        self.model = model
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=2)

    def structured(
        self, *, system: str, user: str, schema: type[BaseModel], effort: Effort
    ) -> AIResult[BaseModel]:
        try:
            response = self._client.beta.messages.parse(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_format=schema,
                output_config={"effort": effort},
                # Re-run on a fallback model if a safety classifier declines.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as exc:
            raise AIError("auth", "The AI API key was rejected.") from exc
        except anthropic.RateLimitError as exc:
            raise AIError("rate_limit", "The AI service is busy. Try again shortly.") from exc
        except anthropic.APIStatusError as exc:
            raise AIError("api_error", f"The AI service returned HTTP {exc.status_code}.") from exc
        except anthropic.APIConnectionError as exc:
            raise AIError("connection", "Could not reach the AI service.") from exc

        if response.stop_reason == "refusal":
            raise AIError("refusal", "The AI declined this request.")
        if response.stop_reason == "max_tokens":
            raise AIError("truncated", "The AI response was cut off.")
        parsed = response.parsed_output
        if parsed is None:
            raise AIError("invalid_output", "The AI returned an unexpected format.")
        return AIResult(
            output=parsed,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )


@lru_cache
def _default_provider(api_key: str, model: str, timeout: float) -> AnthropicProvider:
    return AnthropicProvider(api_key, model, timeout)


def get_ai_provider() -> AIProvider | None:
    """FastAPI dependency. None when no API key is configured."""
    s = get_settings()
    if not s.anthropic_api_key:
        return None
    return _default_provider(s.anthropic_api_key, s.anthropic_model, s.ai_timeout_seconds)
