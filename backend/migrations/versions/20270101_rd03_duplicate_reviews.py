"""Duplicate and parent/child review state between destinations (T05). Nothing is merged automatically. Additive."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "rd03"
down_revision = "rd02"


def upgrade() -> None:
    op.create_table(
        "destination_duplicate_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("destination_a", sa.Uuid(), nullable=False),
        sa.Column("destination_b", sa.Uuid(), nullable=False),
        sa.Column("state", sa.String(16), server_default="pending", nullable=False),
        sa.Column("primary_destination_id", sa.Uuid()),
        sa.Column("evidence", postgresql.JSONB(), nullable=False),
        sa.Column("reviewed_by", sa.String(120)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("note", sa.String(1000)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("destination_a < destination_b", name=op.f("ck_destination_duplicate_reviews_pair_order")),
        sa.CheckConstraint(
            "state in ('pending','duplicate','distinct','parent_child')",
            name=op.f("ck_destination_duplicate_reviews_state"),
        ),
        sa.CheckConstraint(
            "primary_destination_id is null or primary_destination_id in (destination_a, destination_b)",
            name=op.f("ck_destination_duplicate_reviews_primary"),
        ),
        sa.ForeignKeyConstraint(
            ["destination_a"],
            ["destinations.id"],
            ondelete="CASCADE",
            name="fk_destination_duplicate_reviews_destination_a_destinations",
        ),
        sa.ForeignKeyConstraint(
            ["destination_b"],
            ["destinations.id"],
            ondelete="CASCADE",
            name="fk_destination_duplicate_reviews_destination_b_destinations",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_destination_duplicate_reviews"),
        sa.UniqueConstraint(
            "destination_a",
            "destination_b",
            name="uq_destination_duplicate_reviews_destination_a_destination_b",
        ),
    )
    op.create_index(
        "ix_destination_duplicate_reviews_destination_b", "destination_duplicate_reviews", ["destination_b"]
    )


def downgrade() -> None:
    op.drop_table("destination_duplicate_reviews")
