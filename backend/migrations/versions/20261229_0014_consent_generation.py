"""Consent generation: presence events made under a withdrawn authorization stay rejected after a new grant.

Additive only: one column on `user_consents`. Accounts that are withdrawn when this runs start at generation 2, so an
event from before that withdrawal cannot count after they grant again. Downgrade drops the column.
"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"


def upgrade() -> None:
    op.add_column("user_consents", sa.Column("generation", sa.Integer(), server_default=sa.text("1"), nullable=False))
    op.execute("UPDATE user_consents SET generation = 2 WHERE purpose = 'location' AND NOT granted")


def downgrade() -> None:
    op.drop_column("user_consents", "generation")
