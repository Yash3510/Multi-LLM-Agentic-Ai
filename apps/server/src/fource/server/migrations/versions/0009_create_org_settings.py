"""Create each organisation's settings, which its Admins change; the first is the sign-up
switch (ADR-0048, point 5)."""

import sqlalchemy as sa
from alembic import op

from fource.db import UtcDateTime, org_isolation_sql

revision = "0009"
down_revision: str | None = "0008"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "org_settings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), sa.ForeignKey("orgs.id"), nullable=False, index=True),
        sa.Column("created_at", UtcDateTime(), nullable=False),
        sa.Column("signup", sa.String(16), nullable=False),
        sa.UniqueConstraint("org_id"),
        sa.CheckConstraint("signup IN ('approval', 'off')", name="org_settings_signup"),
    )
    if op.get_bind().dialect.name == "postgresql":
        # No DELETE: a setting changes, and its row stays.
        for statement in org_isolation_sql("org_settings", ("SELECT", "INSERT", "UPDATE")):
            op.execute(statement)


def downgrade() -> None:
    op.drop_table("org_settings")  # its index goes with it
