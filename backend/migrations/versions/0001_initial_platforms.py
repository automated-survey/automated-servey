"""initial platforms table with seed registry

Revision ID: 0001
Revises:
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    platforms = op.create_table(
        "platforms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("website_url", sa.String(512), nullable=True),
        sa.Column("integration_mode", sa.String(32), nullable=False, server_default="manual"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_platforms"),
        sa.UniqueConstraint("slug", name="uq_platforms_slug"),
        sa.CheckConstraint(
            "integration_mode IN ('official_api','authorized_web','user_assisted','manual')",
            name="ck_platforms_integration_mode",
        ),
    )
    # Seed registry. All start in manual mode: no integration is verified yet.
    op.bulk_insert(
        platforms,
        [
            {
                "slug": "yougov",
                "name": "YouGov",
                "website_url": "https://today.yougov.com",
                "integration_mode": "manual",
                "notes": "Integration not verified. Manual entry only.",
            },
            {
                "slug": "toluna",
                "name": "Toluna",
                "website_url": "https://www.toluna.com",
                "integration_mode": "manual",
                "notes": "Integration not verified. Manual entry only.",
            },
            {
                "slug": "ysense",
                "name": "ySense",
                "website_url": "https://www.ysense.com",
                "integration_mode": "manual",
                "notes": "Integration not verified. Manual entry only.",
            },
        ],
    )


def downgrade() -> None:
    op.drop_table("platforms")
