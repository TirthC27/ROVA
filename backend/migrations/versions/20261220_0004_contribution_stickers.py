"""Optional artwork for existing and new contributions."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    # Older sticker builds stamped 0004 before location authorization landed.
    checks = inspector.get_check_constraints("user_consents")
    if any("location_contribution" in c["sqltext"] for c in checks):
        op.execute("DELETE FROM user_consents WHERE purpose = 'location_contribution'")
        op.drop_constraint(op.f("ck_user_consents_purpose"), "user_consents", type_="check")
        op.create_check_constraint(
            "purpose",
            "user_consents",
            "purpose in ('location','community_sharing','crowd_alerts','push_notifications')",
        )
    for table in ("local_awareness_reports", "footprints"):
        if any(c["name"] == "sticker_id" for c in inspector.get_columns(table)):
            continue
        op.add_column(table, sa.Column("sticker_id", sa.String(32), nullable=True))


def downgrade() -> None:
    for table in ("local_awareness_reports", "footprints"):
        op.drop_column(table, "sticker_id")
