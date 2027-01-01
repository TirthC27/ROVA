"""Referral source (Batch 2): how the code of an attribution arrived, `manual` or `install`.

Existing rows stay null: their source was never recorded. Downgrade drops the column."""

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0018"

CONSTRAINT = "ck_referral_attributions_source"


def upgrade() -> None:
    op.add_column("referral_attributions", sa.Column("source", sa.String(length=12), nullable=True))
    op.create_check_constraint(op.f(CONSTRAINT), "referral_attributions", "source in ('manual','install')")


def downgrade() -> None:
    op.drop_constraint(op.f(CONSTRAINT), "referral_attributions", type_="check")
    op.drop_column("referral_attributions", "source")
