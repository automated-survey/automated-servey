# Platform integrations

## Framework

`backend/app/adapters/`

- `base.py`: `PlatformAdapter` (platform_id, platform_name, capabilities, connection_status,
  validate_connection, discover_surveys, get_survey_details, normalize_survey_data, disconnect),
  `IntegrationMode`, `Capability`, `ConnectionState`, `NormalizedSurvey`.
- `normalize.py`: verified fields only (title, URL, reward, currency, duration, availability,
  expiration, source). A value that does not parse cleanly becomes `None`; an amount without a
  currency or unit is not a reward; a time without a zone is dropped; only http(s) URLs.
- `manual.py`: `ManualAdapter` (manual entry, refuses discovery and details) and
  `UserAssistedAdapter` (adds browser-assistant imports from metadata the page publishes).
- `fixture.py`: `FixtureApiAdapter`, a JSON-backed stand-in for an official API. Used in tests only.
- `registry.py`: maps platforms to adapters and holds the research behind each platform's status.

A platform set to `official_api` or `authorized_web` only gets an automatic adapter when verified
code is registered for its slug. Otherwise it falls back to manual, and the API refuses to switch a
platform to those modes. Discovered surveys are stored as `discovered`, with source `adapter`, the
same duplicate checks as manual entry, and provenance per field in the survey's metadata.
Unavailable and expired surveys are counted but not stored.

## Status per platform (researched 2026-12-09)

| Platform | Mode | Official API for members | Automation permission |
|---|---|---|---|
| YouGov | Manual (user-assisted optional) | None found. The [Profiles API](https://yougov.com/business/products/profiles/profiles-api) and BrandIndex API are paid data products for business clients. | None found. Check the [terms](https://yougov.com/about/terms/website) before allowlisting. |
| Toluna | Manual (user-assisted optional) | None found for Toluna Influencers members. | None found. |
| ySense | Manual (user-assisted optional) | None found. | None found. |

"User-assisted" means you open the pages yourself through the browser assistant, after you have
added the host to `BROWSER_ALLOWED_HOSTS` and accepted responsibility for following the platform's
terms. Survey Hub never logs in for you and never fetches anything in the background.

## Adding a real integration

1. Get the provider's official API documentation or written permission.
2. Implement a `PlatformAdapter` subclass that declares only what it really supports.
3. Test it against recorded fixtures, then `registry.register("<slug>", factory)`.
4. Update the platform's `IntegrationReport` and this file.
