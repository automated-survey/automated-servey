"""Platform integrations through adapters: status, connection checks, discovery and imports."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.adapters.base import (
    Availability,
    Capability,
    IntegrationMode,
    NormalizedSurvey,
    PlatformAdapter,
    UnsupportedCapabilityError,
)
from app.adapters.manual import UserAssistedAdapter
from app.adapters.registry import AdapterRegistry
from app.models import BrowserRun, Platform, SurveySource, SurveyStatus
from app.schemas.adapters import (
    DiscoverResult,
    IntegrationReportRead,
    PlatformIntegration,
    PlatformUpdate,
)
from app.schemas.survey import SurveyCreate
from app.services.errors import ConflictError, InvalidInputError, NotFoundError
from app.services.survey_service import SurveyService


class AdapterService:
    def __init__(self, db: Session, registry: AdapterRegistry) -> None:
        self.db = db
        self.registry = registry

    def _platform(self, platform_id: int) -> Platform:
        p = self.db.get(Platform, platform_id)
        if p is None:
            raise NotFoundError("Platform not found")
        return p

    def adapter(self, p: Platform) -> PlatformAdapter:
        return self.registry.adapter_for(p.id, p.slug, p.name, p.integration_mode)

    def integration(self, platform_id: int) -> PlatformIntegration:
        p = self._platform(platform_id)
        a = self.adapter(p)
        r = self.registry.report(p.slug)
        return PlatformIntegration(
            platform_id=p.id,
            adapter=type(a).__name__,
            mode=a.mode,
            configured_mode=p.integration_mode,
            verified_integration=self.registry.has_verified(p.slug),
            capabilities=sorted(a.capabilities),
            connection_state=p.connection_state,
            connection_detail=p.connection_detail,
            connection_checked_at=p.connection_checked_at,
            report=IntegrationReportRead(
                summary=r.summary,
                official_api=r.official_api,
                automation_terms=r.automation_terms,
                checked_on=r.checked_on,
                sources=list(r.sources),
            ),
        )

    def update(self, platform_id: int, data: PlatformUpdate) -> Platform:
        p = self._platform(platform_id)
        if data.integration_mode is not None:
            needs_code = data.integration_mode in (
                IntegrationMode.OFFICIAL_API,
                IntegrationMode.AUTHORIZED_WEB,
            )
            if needs_code and not self.registry.has_verified(p.slug):
                raise InvalidInputError(
                    f"{p.name} has no verified {data.integration_mode.value} integration. "
                    "Use manual or user_assisted."
                )
            p.integration_mode = data.integration_mode.value
            p.connection_state = None
            p.connection_detail = None
            p.connection_checked_at = None
        if data.is_enabled is not None:
            p.is_enabled = data.is_enabled
        if "notes" in data.model_fields_set:
            p.notes = data.notes
        self.db.commit()
        self.db.refresh(p)
        return p

    def validate(self, platform_id: int) -> PlatformIntegration:
        p = self._platform(platform_id)
        status = self.adapter(p).validate_connection()
        p.connection_state = status.state.value
        p.connection_detail = status.detail
        p.connection_checked_at = status.checked_at
        self.db.commit()
        return self.integration(platform_id)

    def _create(self, p: Platform, s: NormalizedSurvey, source: SurveySource) -> int:
        result = SurveyService(self.db).create(
            SurveyCreate(
                platform_id=p.id,
                title=s.title,
                external_id=s.external_id,
                survey_url=s.url,
                estimated_reward=s.reward,
                reward_currency=s.currency,
                estimated_duration_minutes=s.duration_minutes,
                expires_at=s.expires_at,
                status=SurveyStatus.DISCOVERED,
                source=source,
                metadata={"provenance": s.provenance, "availability": s.availability.value},
            )
        )
        return result.id

    def discover(self, platform_id: int) -> DiscoverResult:
        p = self._platform(platform_id)
        if not p.is_enabled:
            raise ConflictError(f"{p.name} is disabled.")
        a = self.adapter(p)
        try:
            found = a.discover_surveys()
        except UnsupportedCapabilityError as exc:
            raise InvalidInputError(str(exc)) from exc
        created: list[int] = []
        dup = unavailable = 0
        now = datetime.now(UTC)
        for s in found:
            if s.availability is Availability.UNAVAILABLE or (s.expires_at and s.expires_at < now):
                unavailable += 1
                continue
            try:
                created.append(self._create(p, s, SurveySource.ADAPTER))
            except ConflictError:
                dup += 1
        return DiscoverResult(
            found=len(found), created=created, duplicates=dup, unavailable=unavailable
        )

    def import_browser_run(self, run_id: int, platform_id: int) -> int:
        run = self.db.get(BrowserRun, run_id)
        if run is None:
            raise NotFoundError("Browser run not found")
        if not run.captured or not run.captured.get("title"):
            raise InvalidInputError("This run did not capture any survey details.")
        p = self._platform(platform_id)
        a = self.adapter(p)
        if not isinstance(a, UserAssistedAdapter) or not a.supports(Capability.BROWSER_ASSIST):
            raise InvalidInputError(
                f"{p.name} is set to {p.integration_mode}. Switch it to user_assisted to import "
                "pages from the browser assistant."
            )
        survey = a.from_browser_capture(run.captured, run.current_url or run.start_url)
        survey_id = self._create(p, survey, SurveySource.IMPORT)
        run.survey_id = survey_id
        self.db.commit()
        return survey_id
