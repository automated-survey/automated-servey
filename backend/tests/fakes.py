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


class MemoryRunStore:
    """In-memory RunStore for engine tests. `decide` lets a test act as the user."""

    def __init__(self, url: str, facts: list[Any] | None = None) -> None:
        import threading

        from app.browser.store import RunInfo

        self._RunInfo = RunInfo
        self.lock = threading.Lock()
        self.run: dict[str, Any] = {"id": 1, "start_url": url, "status": "queued"}
        self.cancel_requested = False
        self.logs: list[tuple[str, str, dict[str, Any] | None]] = []
        self.approvals: list[dict[str, Any]] = []
        self.facts = facts or []
        self.history: list[dict[str, Any]] = []

    def run_info(self, run_id: int) -> Any:
        with self.lock:
            return self._RunInfo(
                1, self.run["start_url"], self.run["status"], self.cancel_requested
            )

    def update(self, run_id: int, **fields: Any) -> None:
        with self.lock:
            self.run.update(fields)
            self.history.append(dict(fields))

    def log(self, run_id: int, level: str, message: str, data: dict[str, Any] | None) -> None:
        with self.lock:
            self.logs.append((level, message, data))

    def request_approval(
        self, run_id: int, kind: str, summary: str, payload: dict[str, Any], timeout_s: float
    ) -> int:
        with self.lock:
            self.approvals.append(
                {
                    "id": len(self.approvals) + 1,
                    "kind": kind,
                    "summary": summary,
                    "payload": payload,
                    "status": "pending",
                }
            )
            return len(self.approvals)

    def approval_status(self, approval_id: int) -> str:
        with self.lock:
            return str(self.approvals[approval_id - 1]["status"])

    def approval_payload(self, approval_id: int) -> dict[str, Any]:
        with self.lock:
            return dict(self.approvals[approval_id - 1]["payload"])

    def expire_approval(self, approval_id: int) -> None:
        with self.lock:
            a = self.approvals[approval_id - 1]
            if a["status"] == "pending":
                a["status"] = "expired"

    def autofill_facts(self) -> list[Any]:
        return list(self.facts)

    def pending(self) -> dict[str, Any] | None:
        with self.lock:
            return next((a for a in self.approvals if a["status"] == "pending"), None)

    def decide(self, status: str, selectors: list[str] | None = None) -> dict[str, Any]:
        with self.lock:
            a = next(a for a in self.approvals if a["status"] == "pending")
            if selectors is not None:
                a["payload"] = {**a["payload"], "approved_selectors": selectors}
            a["status"] = status
            return a
