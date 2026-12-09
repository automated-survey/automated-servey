"""Adapter interface and the normalized survey shape."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any


class IntegrationMode(StrEnum):
    OFFICIAL_API = "official_api"
    AUTHORIZED_WEB = "authorized_web"
    USER_ASSISTED = "user_assisted"
    MANUAL = "manual"


class Capability(StrEnum):
    MANUAL_ENTRY = "manual_entry"  # the user types surveys in
    BROWSER_ASSIST = "browser_assist"  # the browser assistant may read pages the user opens
    VALIDATE_CONNECTION = "validate_connection"  # a real connection check exists
    DISCOVER_SURVEYS = "discover_surveys"  # list available surveys automatically
    SURVEY_DETAILS = "survey_details"  # fetch one survey's details automatically


class ConnectionState(StrEnum):
    MANUAL = "manual"  # nothing to connect to: manual or user-assisted
    CONNECTED = "connected"
    NOT_CONNECTED = "not_connected"
    ERROR = "error"


class Availability(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ConnectionStatus:
    state: ConnectionState
    detail: str
    checked_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class NormalizedSurvey:
    """Only fields a source actually provided. Missing stays None, never a guess or a zero."""

    title: str
    source: str  # manual | adapter | import (SurveySource)
    external_id: str | None = None
    url: str | None = None
    reward: Decimal | None = None
    currency: str | None = None
    duration_minutes: int | None = None
    availability: Availability = Availability.UNKNOWN
    expires_at: datetime | None = None
    # Which fields came from where, for the survey's metadata.
    provenance: dict[str, str] = field(default_factory=dict)


class UnsupportedCapabilityError(Exception):
    def __init__(self, platform_name: str, capability: Capability) -> None:
        super().__init__(
            f"{platform_name} has no verified integration for '{capability.value}'. "
            "Add surveys manually or with the browser assistant."
        )
        self.capability = capability


class PlatformAdapter(ABC):
    """One platform. Subclasses declare capabilities and must refuse everything else."""

    mode: IntegrationMode
    capabilities: frozenset[Capability]

    def __init__(self, platform_id: int, platform_name: str) -> None:
        self.platform_id = platform_id
        self.platform_name = platform_name
        self._status = ConnectionStatus(ConnectionState.NOT_CONNECTED, "Not checked yet.")

    @property
    def connection_status(self) -> ConnectionStatus:
        return self._status

    def supports(self, capability: Capability) -> bool:
        return capability in self.capabilities

    def _require(self, capability: Capability) -> None:
        if not self.supports(capability):
            raise UnsupportedCapabilityError(self.platform_name, capability)

    @abstractmethod
    def validate_connection(self) -> ConnectionStatus: ...

    @abstractmethod
    def discover_surveys(self) -> list[NormalizedSurvey]: ...

    @abstractmethod
    def get_survey_details(self, external_id: str) -> NormalizedSurvey: ...

    @abstractmethod
    def normalize_survey_data(self, raw: dict[str, Any]) -> NormalizedSurvey: ...

    def disconnect(self) -> None:
        self._status = ConnectionStatus(ConnectionState.NOT_CONNECTED, "Disconnected.")
