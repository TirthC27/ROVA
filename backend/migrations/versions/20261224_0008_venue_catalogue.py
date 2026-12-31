"""Venue catalogue (Sprint 1): OSM venue fields and boundaries on destinations, OSM alias map, ingestion runs,
new venue categories, and a schema for per-run staging tables.

Additive only. Existing destinations keep their ids; rows previously imported from OpenStreetMap
(`osm-destinations`, source_ref `node/<id>` or `way/<id>`) are back-filled into `destination_osm_refs` so the
new pipeline updates them in place instead of creating duplicates.
"""

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geography
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"

NEW_CATEGORIES = [
    # code, label, theme, similarity_group
    ("garden", "Public garden", None, "nature"),
    ("national_park", "National park", "mountain", "nature"),
    ("picnic_site", "Picnic area", None, "nature"),
    ("natural_attraction", "Natural attraction", "mountain", "nature"),
    ("tourist_attraction", "Tourist attraction", None, "attraction"),
    ("landmark", "Landmark", None, "attraction"),
    ("observation_deck", "Observation deck", None, "scenic"),
    ("recreation_area", "Recreation area", None, "entertainment"),
    ("castle", "Castle / Palace", None, "heritage"),
    ("art_gallery", "Art gallery", None, "culture"),
    ("historic_site", "Historic site", None, "heritage"),
    ("archaeological_site", "Archaeological site", None, "heritage"),
    ("cultural_attraction", "Cultural attraction", None, "culture"),
    ("zoo", "Zoo", None, "entertainment"),
    ("aquarium", "Aquarium", None, "entertainment"),
    ("theme_park", "Theme / amusement park", None, "entertainment"),
    ("water_park", "Water park", "beach", "entertainment"),
    ("shopping_mall", "Shopping mall", None, "shopping"),
    ("shopping_district", "Shopping district", None, "shopping"),
]


def upgrade() -> None:
    add = lambda *a, **k: op.add_column("destinations", sa.Column(*a, **k))  # noqa: E731
    add("osm_type", sa.String(8), nullable=True)
    add("osm_id", sa.BigInteger(), nullable=True)
    add("osm_version", sa.Integer(), nullable=True)
    add("subcategory", sa.String(48), nullable=True)
    add("alt_names", postgresql.ARRAY(sa.String(200)), nullable=True)
    add("localized_names", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    add("admin_region", sa.String(200), nullable=True)
    add("locality", sa.String(200), nullable=True)
    add("website", sa.String(500), nullable=True)
    add("opening_hours_raw", sa.String(255), nullable=True)
    add(
        "boundary",
        Geography(
            geometry_type="MULTIPOLYGON",
            srid=4326,
            dimension=2,
            spatial_index=False,
            from_text="ST_GeogFromText",
            name="geography",
        ),
        nullable=True,
    )
    add("boundary_type", sa.String(12), server_default="none", nullable=False)
    add("boundary_confidence", sa.String(8), nullable=True)
    add("boundary_source_ref", sa.String(40), nullable=True)
    add("boundary_flags", postgresql.ARRAY(sa.String(32)), nullable=True)
    add("boundary_area_m2", sa.Double(), nullable=True)
    add("boundary_updated_at", sa.DateTime(timezone=True), nullable=True)
    add("source_updated_at", sa.DateTime(timezone=True), nullable=True)
    add("last_synced_at", sa.DateTime(timezone=True), nullable=True)
    add("last_import_run_id", sa.BigInteger(), nullable=True)
    add("content_hash", sa.String(32), nullable=True)
    add("inactive_reason", sa.String(24), nullable=True)
    add("crowd_contribution_eligible", sa.Boolean(), server_default=sa.text("true"), nullable=False)
    ck = lambda name, cond: op.create_check_constraint(name, "destinations", cond)  # noqa: E731
    ck("boundary_type", "boundary_type in ('mapped','associated','none')")
    ck(
        "boundary_consistency",
        "(boundary_type = 'none') = (boundary is null) and (boundary_type = 'none') = (boundary_confidence is null)",
    )
    ck("boundary_confidence", "boundary_confidence is null or boundary_confidence in ('high','medium','low')")
    ck("osm_type", "osm_type is null or osm_type in ('node','way','relation')")
    ck("inactive_reason", "inactive_reason is null or inactive_reason in ('source_removed','merged')")
    op.create_index("ix_destinations_country_status", "destinations", ["country_code", "status"])

    op.create_table(
        "destination_osm_refs",
        sa.Column("osm_type", sa.String(8), nullable=False),
        sa.Column("osm_id", sa.BigInteger(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.String(8), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("osm_type in ('node','way','relation')", name=op.f("ck_destination_osm_refs_osm_type")),
        sa.CheckConstraint("role in ('primary','merged')", name=op.f("ck_destination_osm_refs_role")),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_destination_osm_refs_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("osm_type", "osm_id", name=op.f("pk_destination_osm_refs")),
    )
    op.create_index(
        op.f("ix_destination_osm_refs_destination_id"), "destination_osm_refs", ["destination_id"], unique=False
    )

    op.create_table(
        "venue_ingestion_runs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("extract_key", sa.String(64), nullable=False),
        sa.Column("region_key", sa.String(64), nullable=True),
        sa.Column("countries", postgresql.ARRAY(sa.String(2)), nullable=False),
        sa.Column("mode", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), server_default="running", nullable=False),
        sa.Column("source_url", sa.String(500), nullable=True),
        sa.Column("source_sequence", sa.BigInteger(), nullable=True),
        sa.Column("source_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_bytes", sa.BigInteger(), nullable=True),
        sa.Column("source_md5", sa.String(32), nullable=True),
        sa.Column("rules_version", sa.Integer(), nullable=True),
        sa.Column("stats", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("mode in ('full','update','dry_run')", name=op.f("ck_venue_ingestion_runs_mode")),
        sa.CheckConstraint(
            "status in ('running','succeeded','failed','skipped','dry_run')",
            name=op.f("ck_venue_ingestion_runs_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_venue_ingestion_runs")),
    )
    op.create_index("ix_venue_ingestion_runs_extract", "venue_ingestion_runs", ["extract_key", "status", "finished_at"])

    values = ", ".join(
        f"('{c}', '{label}', {'NULL' if theme is None else repr(theme)}, '{group}')"
        for c, label, theme, group in NEW_CATEGORIES
    )
    op.execute(
        f"INSERT INTO destination_categories (code, label, theme, similarity_group) VALUES {values} "
        "ON CONFLICT (code) DO NOTHING"
    )
    # Per-run staging tables live here (UNLOGGED, dropped after each run). Not managed by Alembic.
    op.execute("CREATE SCHEMA IF NOT EXISTS venue_staging")

    # Back-fill OSM identities of destinations imported by the earlier Goa OSM importer.
    op.execute("""
        UPDATE destinations d SET osm_type = split_part(d.source_ref, '/', 1),
               osm_id = split_part(d.source_ref, '/', 2)::bigint
        FROM data_sources s
        WHERE s.id = d.source_id AND s.key = 'osm-destinations' AND d.source_ref ~ '^(node|way|relation)/[0-9]+$'
    """)
    op.execute("""
        INSERT INTO destination_osm_refs (osm_type, osm_id, destination_id, role)
        SELECT osm_type, osm_id, id, 'primary' FROM destinations WHERE osm_type IS NOT NULL
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS venue_staging CASCADE")
    codes = ", ".join(f"'{c[0]}'" for c in NEW_CATEGORIES)
    op.execute(
        f"DELETE FROM destination_categories c WHERE c.code IN ({codes}) "
        "AND NOT EXISTS (SELECT 1 FROM destinations d WHERE d.category = c.code)"
    )
    op.drop_index("ix_venue_ingestion_runs_extract", table_name="venue_ingestion_runs")
    op.drop_table("venue_ingestion_runs")
    op.drop_index(op.f("ix_destination_osm_refs_destination_id"), table_name="destination_osm_refs")
    op.drop_table("destination_osm_refs")
    op.drop_index("ix_destinations_country_status", table_name="destinations")
    for name in ("inactive_reason", "osm_type", "boundary_confidence", "boundary_consistency", "boundary_type"):
        op.drop_constraint(op.f(f"ck_destinations_{name}"), "destinations", type_="check")
    for col in (
        "crowd_contribution_eligible",
        "inactive_reason",
        "content_hash",
        "last_import_run_id",
        "last_synced_at",
        "source_updated_at",
        "boundary_updated_at",
        "boundary_area_m2",
        "boundary_flags",
        "boundary_source_ref",
        "boundary_confidence",
        "boundary_type",
        "boundary",
        "opening_hours_raw",
        "website",
        "locality",
        "admin_region",
        "localized_names",
        "alt_names",
        "subcategory",
        "osm_version",
        "osm_id",
        "osm_type",
    ):
        op.drop_column("destinations", col)
