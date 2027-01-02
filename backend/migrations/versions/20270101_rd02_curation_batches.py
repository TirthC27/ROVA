"""Editorial import batches with per-row recovery information (pre and post images) for verify and rollback.

Written in the same transaction as the import, so recovery information exists exactly for committed changes.
It stays in the database (never in files under Git). Additive only.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "rd02"
down_revision = "rd01"


def upgrade() -> None:
    op.create_table(
        "curation_batches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), server_default="applied", nullable=False),
        sa.Column("actor", sa.String(120), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("summary", postgresql.JSONB(), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("rolled_back_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status in ('applied','rolled_back')", name=op.f("ck_curation_batches_status")),
        sa.PrimaryKeyConstraint("id", name="pk_curation_batches"),
    )
    op.create_index("ix_curation_batches_file_sha256", "curation_batches", ["file_sha256"])
    op.create_table(
        "curation_changes",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("table_name", sa.String(40), nullable=False),
        sa.Column("row_key", sa.Uuid(), nullable=False),
        sa.Column("pre_image", postgresql.JSONB()),
        sa.Column("post_image", postgresql.JSONB(), nullable=False),
        sa.CheckConstraint(
            "table_name in ('destinations','destination_publication','destination_photos',"
            "'destination_duplicate_reviews')",
            name=op.f("ck_curation_changes_table_name"),
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["curation_batches.id"],
            ondelete="CASCADE",
            name="fk_curation_changes_batch_id_curation_batches",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_curation_changes"),
        sa.UniqueConstraint("batch_id", "seq", name="uq_curation_changes_batch_id_seq"),
    )
    op.create_index("ix_curation_changes_row_key", "curation_changes", ["row_key"])


def downgrade() -> None:
    op.drop_table("curation_changes")
    op.drop_table("curation_batches")
