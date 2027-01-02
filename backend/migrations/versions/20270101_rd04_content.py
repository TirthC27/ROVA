"""Imported opening hours nobody reviewed are no longer stored as verified (T07, FINDING-1006). Data only.

OpenStreetMap hours keep their value and source; their `hours_verified_at` (stamped by the importer) is cleared, so
the API serves them as `unknown`. Reviewed editorial hours are not touched. `scripts/restore_catalogue.sh` runs this
migration after it has loaded a dump.
"""

from alembic import op

revision = "rd04"
down_revision = "rd03"

UNREVIEWED_HOURS_SQL = (
    "UPDATE destinations SET hours_verified_at = NULL, updated_at = now() WHERE hours_verified_at IS NOT NULL "
    "AND hours_source_id IN (SELECT id FROM data_sources WHERE key = 'osm-destinations')"
)


def upgrade() -> None:
    op.execute(UNREVIEWED_HOURS_SQL)


def downgrade() -> None:
    pass  # the cleared timestamps recorded no review, so there is nothing to restore
