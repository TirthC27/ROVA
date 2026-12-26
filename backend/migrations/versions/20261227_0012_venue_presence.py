"""Venue presence (Sprint 3): 18+ declaration, current presence records and short-lived event hashes.

Additive only: no change to `destinations`, no data rewrite. Downgrade drops what was added.
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.add_column("user_consents", sa.Column("age_confirmed", sa.Boolean(), nullable=True))
    op.create_table(
        "venue_presence",
        sa.Column("contributor_hash", sa.LargeBinary(32), primary_key=True),
        sa.Column(
            "destination_id",
            sa.Uuid(),
            sa.ForeignKey("destinations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("confirmed_at", TZ, nullable=False),
        sa.Column("expires_at", TZ, nullable=False),
        sa.Column("accuracy_band", sa.String(8), nullable=False),
        sa.CheckConstraint("accuracy_band in ('high','medium')", name=op.f("ck_venue_presence_accuracy_band")),
        sa.CheckConstraint("expires_at > confirmed_at", name=op.f("ck_venue_presence_expiry")),
        schema="sensitive",
    )
    op.create_index(
        "ix_presence_destination_expires", "venue_presence", ["destination_id", "expires_at"], schema="sensitive"
    )
    op.create_index("ix_presence_expires", "venue_presence", ["expires_at"], schema="sensitive")
    op.create_table(
        "presence_events",
        sa.Column("event_hash", sa.LargeBinary(32), primary_key=True),
        sa.Column("contributor_hash", sa.LargeBinary(32), nullable=False),
        sa.Column("received_at", TZ, server_default=sa.text("now()"), nullable=False),
        schema="sensitive",
    )
    op.create_index("ix_presence_events_contributor", "presence_events", ["contributor_hash"], schema="sensitive")
    op.create_index("ix_presence_events_received", "presence_events", ["received_at"], schema="sensitive")


def downgrade() -> None:
    op.drop_table("presence_events", schema="sensitive")
    op.drop_table("venue_presence", schema="sensitive")
    op.drop_column("user_consents", "age_confirmed")
