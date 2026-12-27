"""Unified location authorization replaces the separate crowd-contribution consent.

* user_consents.purpose: 'location_contribution' -> 'location' (managed via /me/location-authorization).
* Existing 'location_contribution' rows are DELETED, not mapped: they were granted under a different disclosure,
  and a grant must never be reused for a purpose disclosed later. Their history remains in audit_events.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW = "purpose in ('location','community_sharing','crowd_alerts','push_notifications')"
OLD = "purpose in ('location_contribution','community_sharing','crowd_alerts','push_notifications')"


def upgrade() -> None:
    op.execute("DELETE FROM user_consents WHERE purpose = 'location_contribution'")
    op.drop_constraint(op.f("ck_user_consents_purpose"), "user_consents", type_="check")
    op.create_check_constraint("purpose", "user_consents", NEW)


def downgrade() -> None:
    op.execute("DELETE FROM user_consents WHERE purpose = 'location'")
    op.drop_constraint(op.f("ck_user_consents_purpose"), "user_consents", type_="check")
    op.create_check_constraint("purpose", "user_consents", OLD)
