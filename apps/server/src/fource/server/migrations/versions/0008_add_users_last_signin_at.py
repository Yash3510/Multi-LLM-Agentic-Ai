"""Keep each person's last successful sign-in, for the people list."""

import sqlalchemy as sa
from alembic import op

from fource.db import UtcDateTime

revision = "0008"
down_revision: str | None = "0007"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    # A nullable column: SQLite adds it in place, and the users table's grant and row-level
    # security policy on PostgreSQL cover it without change.
    op.add_column("users", sa.Column("last_signin_at", UtcDateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "last_signin_at")  # SQLite 3.35 or later drops it in place
