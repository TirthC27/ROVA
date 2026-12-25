"""Remove synthetic "country" places with negative OSM relation refs (Sprint 1 cleanup).

Before the fix in upsert.py, a country whose national boundary could not be assembled got its first-level
subdivisions stored a second time as kind 'country' with source_ref 'relation/-<id>'. They are not real OSM
objects and are no longer created or exported. Rows still referenced by anything are kept. Data-only and
idempotent; the downgrade does not recreate them.
"""

from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    op.execute("""
        DELETE FROM places p USING data_sources s
        WHERE s.id = p.source_id AND s.key = 'osm-boundaries' AND p.source_ref LIKE 'relation/-%'
          AND NOT EXISTS (SELECT 1 FROM destinations d WHERE d.place_id = p.id)
          AND NOT EXISTS (SELECT 1 FROM map_regions m WHERE m.place_id = p.id)
          AND NOT EXISTS (SELECT 1 FROM local_awareness_reports r WHERE r.place_id = p.id)
    """)


def downgrade() -> None:
    pass
