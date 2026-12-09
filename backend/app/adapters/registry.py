"""Which adapter each platform gets, and the documented status of each real integration."""

from collections.abc import Callable
from dataclasses import dataclass

from app.adapters.base import IntegrationMode, PlatformAdapter
from app.adapters.manual import ManualAdapter, UserAssistedAdapter

AdapterFactory = Callable[[int, str], PlatformAdapter]


@dataclass(frozen=True)
class IntegrationReport:
    """What is actually known about integrating with a platform. Shown in the UI."""

    summary: str
    official_api: str
    automation_terms: str
    checked_on: str
    sources: tuple[str, ...]


REPORTS: dict[str, IntegrationReport] = {
    "yougov": IntegrationReport(
        summary="Manual or user-assisted only.",
        official_api="No API for panel members found. YouGov's published APIs (Profiles API, "
        "BrandIndex API) are paid data products for business clients, not panel access.",
        automation_terms="No written permission for third-party tools on panel accounts found. "
        "Check the panel terms before allowlisting its host.",
        checked_on="2026-12-09",
        sources=(
            "https://yougov.com/business/products/profiles/profiles-api",
            "https://yougov.com/about/terms/website",
            "https://today.yougov.com/about/panel",
        ),
    ),
    "toluna": IntegrationReport(
        summary="Manual or user-assisted only.",
        official_api="No API for Toluna Influencers members found. Toluna's business products "
        "are for research buyers.",
        automation_terms="No written permission for third-party tools on member accounts found. "
        "Check the member terms before allowlisting its host.",
        checked_on="2026-12-09",
        sources=("https://us.toluna.com/Privacy", "https://tolunacorporate.com/privacy-policy/"),
    ),
    "ysense": IntegrationReport(
        summary="Manual or user-assisted only.",
        official_api="No API for ySense members found.",
        automation_terms="No written permission for third-party tools on member accounts found. "
        "Check the member terms before allowlisting its host.",
        checked_on="2026-12-09",
        sources=("https://www.ysense.com/",),
    ),
}

UNKNOWN_REPORT = IntegrationReport(
    summary="No integration research recorded for this platform.",
    official_api="Unknown.",
    automation_terms="Unknown. Treat as manual until checked.",
    checked_on="",
    sources=(),
)


class AdapterRegistry:
    """Verified implementations are registered per platform slug. Without one, a platform gets
    the manual or user-assisted adapter, whatever its integration_mode says."""

    def __init__(self) -> None:
        self._verified: dict[str, AdapterFactory] = {}

    def register(self, slug: str, factory: AdapterFactory) -> None:
        self._verified[slug] = factory

    def unregister(self, slug: str) -> None:
        self._verified.pop(slug, None)

    def has_verified(self, slug: str) -> bool:
        return slug in self._verified

    def adapter_for(self, platform_id: int, slug: str, name: str, mode: str) -> PlatformAdapter:
        if mode in (IntegrationMode.OFFICIAL_API, IntegrationMode.AUTHORIZED_WEB):
            factory = self._verified.get(slug)
            if factory is not None:
                return factory(platform_id, name)
            return ManualAdapter(platform_id, name)  # claimed mode, but no verified code
        if mode == IntegrationMode.USER_ASSISTED:
            return UserAssistedAdapter(platform_id, name)
        return ManualAdapter(platform_id, name)

    def report(self, slug: str) -> IntegrationReport:
        return REPORTS.get(slug, UNKNOWN_REPORT)


registry = AdapterRegistry()
