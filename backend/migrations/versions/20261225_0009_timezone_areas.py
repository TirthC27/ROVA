"""IANA timezone polygons for offline coordinate-to-timezone lookup (Sprint 1 corrections).

Additive. The table is empty after migration; `scripts/venue_ingest.py timezones` loads a
timezone-boundary-builder release (ODbL) into it.
"""

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geometry

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    op.create_table(
        "timezone_areas",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("tzid", sa.String(64), nullable=False),
        sa.Column("release", sa.String(16), nullable=False),
        sa.Column(
            "geom",
            Geometry(
                geometry_type="GEOMETRY",
                srid=4326,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_timezone_areas")),
    )
    op.create_geospatial_index(
        "idx_timezone_areas_geom",
        "timezone_areas",
        ["geom"],
        unique=False,
        postgresql_using="gist",
        postgresql_ops={},
    )


def downgrade() -> None:
    op.drop_geospatial_index(
        "idx_timezone_areas_geom", table_name="timezone_areas", postgresql_using="gist", column_name="geom"
    )
    op.drop_table("timezone_areas")
