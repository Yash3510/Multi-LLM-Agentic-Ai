"""Create the tables of installed packs, each version and its files, confined to their
organisation.

Ledger entries name a version by its pack id, version and hash, so neither a version nor a file
is ever deleted, and a file, which the hash covers, is never changed. The app role has no DELETE
on either table and no UPDATE on `pack_files`; SQLite, which has no roles, refuses those with
triggers.
"""

import sqlalchemy as sa
from alembic import op

from fource.db import UtcDateTime, org_isolation_sql

revision = "0012"
down_revision: str | None = "0011"
branch_labels: str | None = None
depends_on: str | None = None


def _scoped_columns() -> list[sa.schema.SchemaItem]:
    """The columns every organisation's table has."""
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), sa.ForeignKey("orgs.id"), nullable=False, index=True),
        sa.Column("created_at", UtcDateTime(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "pack_versions",
        *_scoped_columns(),
        sa.Column("pack_id", sa.String(64), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("risk_tier", sa.Integer(), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("signatures", sa.JSON(), nullable=False),
        sa.Column("rule_packs", sa.JSON(), nullable=False),
        sa.Column("file_count", sa.Integer(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("installed_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("install_seq", sa.BigInteger(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("activated_at", UtcDateTime(), nullable=True),
        sa.Column("activated_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.UniqueConstraint("org_id", "pack_id", "version"),
        sa.CheckConstraint("kind IN ('sector', 'cross')", name="pack_versions_kind"),
        sa.CheckConstraint("risk_tier BETWEEN 1 AND 3", name="pack_versions_risk_tier"),
    )
    op.create_index(
        "pack_versions_one_active",
        "pack_versions",
        ["org_id", "pack_id"],
        unique=True,
        sqlite_where=sa.text("active"),
        postgresql_where=sa.text("active"),
    )
    op.create_table(
        "pack_files",
        *_scoped_columns(),
        sa.Column("version_id", sa.Uuid(), sa.ForeignKey("pack_versions.id"), nullable=False),
        sa.Column("path", sa.String(255), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.UniqueConstraint("version_id", "path"),
    )
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        statements = [
            *org_isolation_sql("pack_versions", ("SELECT", "INSERT", "UPDATE")),
            *org_isolation_sql("pack_files", ("SELECT", "INSERT")),
        ]
        for statement in statements:
            op.execute(statement)
    elif dialect == "sqlite":
        for table, event, refused in (
            ("pack_versions", "DELETE", "deleted"),
            ("pack_files", "DELETE", "deleted"),
            ("pack_files", "UPDATE", "changed"),
        ):
            op.execute(
                f"CREATE TRIGGER {table}_no_{event.lower()} BEFORE {event} ON {table}"
                f" BEGIN SELECT RAISE(ABORT, '{table} rows are never {refused}'); END"
            )


def downgrade() -> None:
    for table in ("pack_files", "pack_versions"):
        op.drop_table(table)  # its indexes and triggers go with it
