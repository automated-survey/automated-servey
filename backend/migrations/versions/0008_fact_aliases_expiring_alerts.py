"""profile fact question aliases, survey_expiring notifications

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-09 09:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_KINDS = (
    "new_survey",
    "connection_issue",
    "workflow_failure",
    "approval_required",
    "survey_unavailable",
    "reward_updated",
    "record_reward",
)
NEW_KINDS = (*OLD_KINDS, "survey_expiring")


def _kinds(kinds: tuple[str, ...]) -> str:
    return "kind IN (" + ",".join(f"'{k}'" for k in kinds) + ")"


def upgrade() -> None:
    op.add_column(
        "profile_facts",
        sa.Column(
            "question_aliases",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )
    op.drop_constraint(op.f("ck_notifications_kind"), "notifications", type_="check")
    op.create_check_constraint("kind", "notifications", _kinds(NEW_KINDS))


def downgrade() -> None:
    op.execute("DELETE FROM notifications WHERE kind = 'survey_expiring'")
    op.drop_constraint(op.f("ck_notifications_kind"), "notifications", type_="check")
    op.create_check_constraint("kind", "notifications", _kinds(OLD_KINDS))
    op.drop_column("profile_facts", "question_aliases")
