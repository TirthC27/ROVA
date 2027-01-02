"""Fix time on retained coordinate observations, so that a delayed fix cannot replace a newer one (FIX C).

One nullable column on `sensitive.crowd_observations`. It lives and dies with its row: same retention and same purge
on withdrawal. Existing rows stay NULL.
"""

import sqlalchemy as sa
from alembic import op

revision = "rd05"
down_revision = "rd04"


def upgrade() -> None:
    op.add_column("crowd_observations", sa.Column("observed_at", sa.DateTime(timezone=True)), schema="sensitive")


def downgrade() -> None:
    op.drop_column("crowd_observations", "observed_at", schema="sensitive")
