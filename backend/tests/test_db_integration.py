"""Runs only when TEST_DATABASE_URL points at a migrated Postgres database."""

import os

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import Platform

DB_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DB_URL, reason="TEST_DATABASE_URL not set")


def test_seeded_platforms_present() -> None:
    assert DB_URL is not None
    engine = create_engine(DB_URL)
    with Session(engine) as s:
        slugs = set(s.scalars(select(Platform.slug)))
    assert {"yougov", "toluna", "ysense"} <= slugs
