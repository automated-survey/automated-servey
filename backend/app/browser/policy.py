"""Which URLs the browser assistant may open."""

from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str


class UrlPolicy:
    """Allowlist by exact host or parent domain. http(s) only. No credentials in URLs."""

    def __init__(self, allowed_hosts: list[str]) -> None:
        self.allowed_hosts = [h.lower().strip(".") for h in allowed_hosts if h.strip()]

    def check(self, url: str) -> PolicyDecision:
        try:
            parts = urlsplit(url.strip())
            host = (parts.hostname or "").lower().strip(".")
            _ = parts.port  # raises on a malformed port
        except ValueError:
            return PolicyDecision(False, "The address is not a valid URL.")
        if parts.scheme not in ("http", "https"):
            return PolicyDecision(False, "Only http and https addresses can be opened.")
        if not host:
            return PolicyDecision(False, "The address has no host.")
        if parts.username or parts.password:
            return PolicyDecision(False, "Addresses with a username or password are not allowed.")
        for allowed in self.allowed_hosts:
            if host == allowed or host.endswith("." + allowed):
                return PolicyDecision(True, f"{host} is on the allowlist.")
        return PolicyDecision(
            False,
            f"{host} is not on the browser allowlist. Add it to BROWSER_ALLOWED_HOSTS only after "
            "you have checked that the site's terms allow this kind of assistance.",
        )
