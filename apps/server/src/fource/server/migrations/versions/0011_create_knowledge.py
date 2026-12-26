"""Create the collections, their documents and the pages read from them, confined to their
organisation (ADR-0049).

Ledger entries name collections and documents, so neither is ever deleted: the app role has no
DELETE on them, and SQLite, which has no roles, refuses with a trigger, as for `stored_files`.
"""

import sqlalchemy as sa
from alembic import op

from fource.db import UtcDateTime, org_isolation_sql

revision = "0011"
down_revision: str | None = "0010"
branch_labels: str | None = None
depends_on: str | None = None

KEPT = ("collections", "documents")
LEVELS = "'PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'RESTRICTED'"
REASON_CODES = (
    "'unreadable', 'timeout', 'page_limit', 'no_text', 'refused', 'scan_limit', 'no_ocr_model',"
    " 'ocr_refused', 'ocr_failed', 'ocr_too_large', 'ocr_cut', 'ocr_limit', 'retries_exhausted'"
)
LIVE = "removed_at IS NULL AND state <> 'failed'"  # written as the model writes it


def _scoped_columns() -> list[sa.schema.SchemaItem]:
    """The columns every organisation's table has."""
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), sa.ForeignKey("orgs.id"), nullable=False, index=True),
        sa.Column("created_at", UtcDateTime(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "collections",
        *_scoped_columns(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.String(1000), nullable=False),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("classification", sa.String(16), nullable=False),
        sa.UniqueConstraint("org_id", "name"),
        sa.CheckConstraint(f"classification IN ({LEVELS})", name="collections_classification"),
    )
    op.create_table(
        "documents",
        *_scoped_columns(),
        sa.Column("collection_id", sa.Uuid(), sa.ForeignKey("collections.id"), nullable=False),
        sa.Column("file_id", sa.Uuid(), sa.ForeignKey("stored_files.id"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("classification", sa.String(16), nullable=True),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("reason_code", sa.String(32), nullable=True),
        sa.Column("reason", sa.String(1000), nullable=True),
        sa.Column("scan", sa.String(16), nullable=True),
        sa.Column("scanner_version", sa.String(200), nullable=True),
        sa.Column("scan_signature", sa.String(255), nullable=True),
        sa.Column("reader", sa.String(64), nullable=True),
        sa.Column("reader_version", sa.String(64), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("ocr_pages", sa.Integer(), nullable=True),
        sa.Column("ocr_model", sa.String(200), nullable=True),
        sa.Column("text_sha256", sa.String(64), nullable=True),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("added_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("parsed_at", UtcDateTime(), nullable=True),
        sa.Column("removed_at", UtcDateTime(), nullable=True),
        sa.Column("removed_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.CheckConstraint(f"classification IN ({LEVELS})", name="documents_classification"),
        sa.CheckConstraint(
            "state IN ('scanning', 'parsing', 'parsed', 'failed')", name="documents_state"
        ),
        sa.CheckConstraint(f"reason_code IN ({REASON_CODES})", name="documents_reason_code"),
        sa.CheckConstraint("scan IN ('clean', 'flagged', 'not_scanned')", name="documents_scan"),
    )
    op.create_index(
        "documents_live_content",
        "documents",
        ["org_id", "collection_id", "sha256"],
        unique=True,
        sqlite_where=sa.text(LIVE),
        postgresql_where=sa.text(LIVE),
    )
    op.create_table(
        "document_pages",
        *_scoped_columns(),
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("width", sa.Float(), nullable=False),
        sa.Column("height", sa.Float(), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("blocks", sa.JSON(), nullable=False),
        sa.UniqueConstraint("document_id", "number"),
        sa.CheckConstraint("source IN ('text', 'pending', 'ocr')", name="document_pages_source"),
    )
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        statements = [
            *org_isolation_sql("collections", ("SELECT", "INSERT", "UPDATE")),
            *org_isolation_sql("documents", ("SELECT", "INSERT", "UPDATE")),
            *org_isolation_sql("document_pages"),
        ]
        for statement in statements:
            op.execute(statement)
    elif dialect == "sqlite":
        for table in KEPT:
            op.execute(
                f"CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table}"
                f" BEGIN SELECT RAISE(ABORT, '{table} rows are never deleted'); END"
            )


def downgrade() -> None:
    for table in ("document_pages", "documents", "collections"):
        op.drop_table(table)  # its indexes and triggers go with it
