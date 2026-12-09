from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Platform
from tests.conftest import requires_db

pytestmark = requires_db


def test_seeded_platforms_present(db_session: Session) -> None:
    slugs = set(db_session.scalars(select(Platform.slug)))
    assert {"yougov", "toluna", "ysense"} <= slugs
