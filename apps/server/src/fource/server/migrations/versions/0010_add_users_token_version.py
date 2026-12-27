"""Give each user a token version, which their tokens carry: raising it ends every session of
the account at once (ADR-0048, point 11)."""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision: str | None = "0009"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    # The server default fills the existing users. SQLite adds the column in place, and the
    # users table's grant and row-level security policy on PostgreSQL cover it without change.
    column = sa.Column("token_version", sa.Integer(), nullable=False, server_default="0")
    op.add_column("users", column)


def downgrade() -> None:
    op.drop_column("users", "token_version")  # SQLite 3.35 or later drops it in place
