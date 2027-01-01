"""Persistent fixed-window counters for paid provider triggers (DEF-02), shared by every API process.

Additive only: one new table. Subjects are keyed hashes; rows expire with their window. Downgrade drops the table.
"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"


def upgrade() -> None:
    op.create_table(
        "trigger_counters",
        sa.Column("subject_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("subject_hash", "window_start", name=op.f("pk_trigger_counters")),
    )
    op.create_index("ix_trigger_counters_expires", "trigger_counters", ["expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_trigger_counters_expires", table_name="trigger_counters")
    op.drop_table("trigger_counters")
