"""Fingerprint of the contributor secret that presence rows are keyed under (secret rotation guard).

Additive only: one single-row table. Downgrade drops it.
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"


def upgrade() -> None:
    op.create_table(
        "contributor_secret_epoch",
        sa.Column("id", sa.SmallInteger(), primary_key=True, autoincrement=False),
        sa.Column("fingerprint", sa.LargeBinary(32), nullable=False),
        sa.Column("registered_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("id = 1", name=op.f("ck_contributor_secret_epoch_single_row")),
        schema="sensitive",
    )


def downgrade() -> None:
    op.drop_table("contributor_secret_epoch", schema="sensitive")
