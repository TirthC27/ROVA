"""Automated classifications of the processed catalogue release, kept apart from the human review record
(`destination_publication`), with the recommendation hold and the processing version. Written and rolled back through
`curation_batches`/`curation_changes`. Additive only; no rows are inserted.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "rd06"
down_revision = "rd05"

_TABLES = "'destinations','destination_publication','destination_photos','destination_duplicate_reviews'"


def _check_change_tables(tables: str) -> None:
    op.drop_constraint(op.f("ck_curation_changes_table_name"), "curation_changes")
    op.create_check_constraint(op.f("ck_curation_changes_table_name"), "curation_changes", f"table_name in ({tables})")


def upgrade() -> None:
    op.create_table(
        "destination_classifications",
        sa.Column("destination_id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.String(80), nullable=False),
        sa.Column("rule_version", sa.String(32), nullable=False),
        sa.Column("content_hash", sa.String(32)),
        sa.Column("processing_status", sa.String(32), nullable=False),
        sa.Column("publication_recommendation", sa.String(48), nullable=False),
        sa.Column("visitor_suitability", sa.String(32), nullable=False),
        sa.Column("access_restriction", sa.String(32), nullable=False),
        sa.Column("residential_class", sa.String(48)),
        sa.Column("confidence", sa.String(32)),
        sa.Column("rule_id", sa.String(64)),
        sa.Column("proposed_category", sa.String(32)),
        sa.Column("secondary_flags", postgresql.ARRAY(sa.String(64)), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("hold_reason", sa.String(32)),
        sa.CheckConstraint(
            "hold_reason is null or hold_reason in ('suspected_residence','suspected_restricted')",
            name=op.f("ck_destination_classifications_hold_reason"),
        ),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            ondelete="CASCADE",
            name="fk_destination_classifications_destination_id_destinations",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"], ["curation_batches.id"], name="fk_destination_classifications_batch_id_curation_batches"
        ),
        sa.PrimaryKeyConstraint("destination_id", name="pk_destination_classifications"),
    )
    op.create_index(
        "ix_destination_classifications_held",
        "destination_classifications",
        ["destination_id"],
        postgresql_where=sa.text("hold_reason is not null"),
    )
    _check_change_tables(f"{_TABLES},'destination_classifications'")


def downgrade() -> None:
    op.execute("DELETE FROM curation_changes WHERE table_name = 'destination_classifications'")
    _check_change_tables(_TABLES)
    op.drop_table("destination_classifications")
