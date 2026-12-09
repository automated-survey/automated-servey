"""An adapter backed by a local JSON fixture. Simulates an official API for tests and demos.
Never registered for a real platform."""

import json
from pathlib import Path
from typing import Any

from app.adapters import normalize as n
from app.adapters.base import (
    Capability,
    ConnectionState,
    ConnectionStatus,
    IntegrationMode,
    NormalizedSurvey,
    PlatformAdapter,
)


class FixtureApiAdapter(PlatformAdapter):
    mode = IntegrationMode.OFFICIAL_API
    capabilities = frozenset(
        {Capability.VALIDATE_CONNECTION, Capability.DISCOVER_SURVEYS, Capability.SURVEY_DETAILS}
    )

    def __init__(self, platform_id: int, platform_name: str, path: Path) -> None:
        super().__init__(platform_id, platform_name)
        self.path = path

    def _load(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self.path.read_text())
        return data

    def validate_connection(self) -> ConnectionStatus:
        try:
            ok = bool(self._load().get("ok"))
        except (OSError, ValueError) as exc:
            self._status = ConnectionStatus(ConnectionState.ERROR, f"Fixture unreadable: {exc}")
            return self._status
        self._status = ConnectionStatus(
            ConnectionState.CONNECTED if ok else ConnectionState.ERROR,
            "Fixture API reachable." if ok else "Fixture API reports an error.",
        )
        return self._status

    def discover_surveys(self) -> list[NormalizedSurvey]:
        out: list[NormalizedSurvey] = []
        for raw in self._load().get("surveys", []):
            try:
                out.append(self.normalize_survey_data(raw))
            except ValueError:
                continue  # a record without a title is dropped, not patched
        return out

    def get_survey_details(self, external_id: str) -> NormalizedSurvey:
        for raw in self._load().get("surveys", []):
            if str(raw.get("id")) == external_id:
                return self.normalize_survey_data(raw)
        raise LookupError(external_id)

    def normalize_survey_data(self, raw: dict[str, Any]) -> NormalizedSurvey:
        title = n.text(raw.get("name"))
        if not title:
            raise ValueError("record has no name")
        amount, cur = n.reward(raw.get("payout"), raw.get("payout_currency"))
        fields = {
            "external_id": n.text(raw.get("id"), 255),
            "url": n.url(raw.get("link")),
            "reward": amount,
            "currency": cur,
            "duration_minutes": n.duration(raw.get("loi")),
            "expires_at": n.timestamp(raw.get("closes_at")),
        }
        prov = {k: "fixture_api" for k, v in fields.items() if v is not None}
        prov["title"] = "fixture_api"
        return NormalizedSurvey(
            title=title,
            source="adapter",
            availability=n.availability(raw.get("status")),
            provenance=prov,
            **fields,  # type: ignore[arg-type]
        )
