"""Manual and user-assisted adapters: honest stand-ins where no verified integration exists."""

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


class ManualAdapter(PlatformAdapter):
    """The user enters surveys. Nothing is fetched."""

    mode = IntegrationMode.MANUAL
    capabilities = frozenset({Capability.MANUAL_ENTRY})
    source = "manual"

    def validate_connection(self) -> ConnectionStatus:
        self._status = ConnectionStatus(
            ConnectionState.MANUAL,
            f"No verified integration for {self.platform_name}. Add surveys manually.",
        )
        return self._status

    def discover_surveys(self) -> list[NormalizedSurvey]:
        self._require(Capability.DISCOVER_SURVEYS)
        return []  # pragma: no cover - _require raises

    def get_survey_details(self, external_id: str) -> NormalizedSurvey:
        self._require(Capability.SURVEY_DETAILS)
        raise AssertionError  # pragma: no cover

    def normalize_survey_data(self, raw: dict[str, Any]) -> NormalizedSurvey:
        title = n.text(raw.get("title"))
        if not title:
            raise ValueError("A survey needs a title")
        amount, cur = n.reward(raw.get("reward"), raw.get("currency"))
        fields = {
            "external_id": n.text(raw.get("external_id"), 255),
            "url": n.url(raw.get("url")),
            "reward": amount,
            "currency": cur,
            "duration_minutes": n.duration(raw.get("duration_minutes")),
            "expires_at": n.timestamp(raw.get("expires_at")),
        }
        prov = {k: self.source for k, v in fields.items() if v is not None}
        prov["title"] = self.source
        return NormalizedSurvey(
            title=title,
            source=self.source,
            availability=n.availability(raw.get("availability")),
            provenance=prov,
            **fields,  # type: ignore[arg-type]
        )


class UserAssistedAdapter(ManualAdapter):
    """Manual entry plus pages the user opens with the browser assistant. Reads only the
    metadata a page publishes about itself (see app/browser/inspector.capture_metadata)."""

    mode = IntegrationMode.USER_ASSISTED
    capabilities = frozenset({Capability.MANUAL_ENTRY, Capability.BROWSER_ASSIST})
    source = "import"

    def validate_connection(self) -> ConnectionStatus:
        self._status = ConnectionStatus(
            ConnectionState.MANUAL,
            f"User-assisted: open {self.platform_name} pages yourself with the browser assistant "
            "(the host must be on its allowlist). Nothing is fetched in the background.",
        )
        return self._status

    def from_browser_capture(self, captured: dict[str, Any], page_url: str) -> NormalizedSurvey:
        return self.normalize_survey_data(
            {
                "title": captured.get("title"),
                "external_id": captured.get("external_id"),
                "url": page_url,
                "reward": captured.get("estimated_reward"),
                "currency": captured.get("reward_currency"),
                "duration_minutes": captured.get("estimated_duration_minutes"),
                "availability": "available",
            }
        )
