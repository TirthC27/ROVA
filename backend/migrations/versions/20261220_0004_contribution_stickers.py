"""Optional artwork for existing and new contributions."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    for table in ("local_awareness_reports", "footprints"):
        op.add_column(table, sa.Column("sticker_id", sa.String(32), nullable=True))


def downgrade() -> None:
    for table in ("local_awareness_reports", "footprints"):
        op.drop_column(table, "sticker_id")
