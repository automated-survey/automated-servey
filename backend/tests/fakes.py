from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from app.ai.provider import AIError, AIResult


@dataclass
class FakeProvider:
    """Returns queued outputs by schema name and records every call."""

    model: str = "fake-model"
    outputs: dict[str, Any] = field(default_factory=dict)
    error: AIError | None = None
    calls: list[dict[str, Any]] = field(default_factory=list)

    def structured(
        self, *, system: str, user: str, schema: type[BaseModel], effort: str
    ) -> AIResult[BaseModel]:
        self.calls.append({"system": system, "user": user, "schema": schema, "effort": effort})
        if self.error:
            raise self.error
        data = self.outputs[schema.__name__]
        return AIResult(output=schema.model_validate(data), input_tokens=10, output_tokens=5)
