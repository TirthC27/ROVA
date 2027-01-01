"""Account deletion requests: recovery deadline, previous status and the completed-deletion tombstone.

Downgrade drops the requests. Accounts still scheduled for deletion become `suspended` first, as in 0018: without
their deadline they could neither be restored nor cleaned up."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0020"
down_revision = "0019"


def upgrade() -> None:
    op.create_table(
        "account_deletions",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("previous_status", sa.String(16), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("attempts", sa.Integer, server_default="0", nullable=False),
        sa.Column("last_error", sa.String(80)),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_account_deletions")),
        sa.CheckConstraint(
            "previous_status in ('active','suspended')", name=op.f("ck_account_deletions_previous_status")
        ),
    )
    op.create_index(
        "ix_account_deletions_due",
        "account_deletions",
        ["deadline_at"],
        postgresql_where=sa.text("completed_at is null"),
    )


def downgrade() -> None:
    op.execute("UPDATE users SET status = 'suspended' WHERE status IN ('pending_deletion','deleting')")
    op.drop_table("account_deletions")
