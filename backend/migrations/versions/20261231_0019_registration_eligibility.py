"""Registration eligibility and policy records (Batch 2).

Both tables start empty: accounts that already exist are left unresolved. No Terms acceptance or age eligibility is
backfilled, and no date of birth is stored."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0019"
down_revision = "0018"


def upgrade() -> None:
    op.create_table(
        "account_eligibility",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("minimum_age", sa.Integer(), nullable=False),
        sa.Column("reference_time_zone", sa.String(64), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_account_eligibility_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_account_eligibility")),
    )
    op.create_table(
        "policy_records",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document", sa.String(16), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("flow", sa.String(32), nullable=False),
        sa.Column("mechanism", sa.String(32), nullable=False),
        sa.Column("policy_url", sa.String(500), nullable=False),
        sa.CheckConstraint(
            "(document = 'terms' and action = 'accepted') or (document = 'privacy' and action = 'presented')",
            name=op.f("ck_policy_records_document_action"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_policy_records_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "document", "version", name=op.f("pk_policy_records")),
    )


def downgrade() -> None:
    op.drop_table("policy_records")
    op.drop_table("account_eligibility")
