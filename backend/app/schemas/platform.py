from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PlatformRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    website_url: str | None
    integration_mode: str
    is_enabled: bool
    notes: str | None
    connection_state: str | None
    connection_detail: str | None
    connection_checked_at: datetime | None
