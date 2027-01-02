"""Curated launch catalogue (T03): launch areas, publication records and editorial field protection.

Revision ids `rdNN` keep this chain separate from 0018, which is reserved for the integration workflow
(IMPLEMENTATION_HANDOFF_0.14.0.md M-4). rd01 follows 0017. When 0018 lands and rd01-rd03 have not reached a shared
database, re-point rd01 to `down_revision = "0018"` (one linear chain); otherwise add an Alembic merge revision.

Additive only. `destinations.editorial_fields` has a constant default, so adding it does not rewrite the table.
No rows are inserted: every destination starts unpublished, and publication filtering is off by default.
"""

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geography
from sqlalchemy.dialects import postgresql

revision = "rd01"
down_revision = "0017"


def _ts(name: str, nullable: bool = True, default: bool = False) -> sa.Column:
    return sa.Column(
        name, sa.DateTime(timezone=True), nullable=nullable, server_default=sa.func.now() if default else None
    )


def upgrade() -> None:
    op.add_column(
        "destinations",
        sa.Column("editorial_fields", postgresql.ARRAY(sa.String(32)), server_default=sa.text("'{}'"), nullable=False),
    )
    op.create_table(
        "launch_areas",
        sa.Column("code", sa.String(48), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("admin_region", sa.String(200)),
        sa.Column("country_code", sa.String(2), nullable=False),
        sa.Column("center", Geography("POINT", srid=4326, spatial_index=False)),
        sa.Column("radius_m", sa.Integer()),
        sa.Column("boundary", Geography("MULTIPOLYGON", srid=4326, spatial_index=False)),
        sa.Column("search_aliases", postgresql.ARRAY(sa.String(200)), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("supported", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        _ts("created_at", nullable=False, default=True),
        sa.PrimaryKeyConstraint("code", name="pk_launch_areas"),
    )
    op.create_table(
        "destination_publication",
        sa.Column("destination_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(16), server_default="draft", nullable=False),
        sa.Column("launch_area_code", sa.String(48)),
        sa.Column("launch_wave", sa.String(8)),
        sa.Column("source_id", sa.Uuid()),
        sa.Column("visitor_suitability", sa.String(24), server_default="unreviewed", nullable=False),
        sa.Column("boundary_class", sa.String(1)),
        sa.Column("hours_evidence_ref", sa.String(500)),
        sa.Column("closure_rule", sa.String(500)),
        sa.Column("geo_checked_by", sa.String(120)),
        _ts("geo_checked_at"),
        sa.Column("reviewed_by", sa.String(120)),
        _ts("reviewed_at"),
        sa.Column("review_note", sa.String(1000)),
        sa.Column("status_changed_by", sa.String(120)),
        _ts("published_at"),
        _ts("unpublished_at"),
        _ts("created_at", nullable=False, default=True),
        _ts("updated_at", nullable=False, default=True),
        sa.CheckConstraint(
            "status in ('draft','in_review','published','unpublished','rejected')",
            name=op.f("ck_destination_publication_status"),
        ),
        sa.CheckConstraint(
            "visitor_suitability in ('unreviewed','public_visitor','not_visitor','private_residence')",
            name=op.f("ck_destination_publication_visitor_suitability"),
        ),
        sa.CheckConstraint(
            "boundary_class is null or boundary_class in ('A','B','C','D')",
            name=op.f("ck_destination_publication_boundary_class"),
        ),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            ondelete="CASCADE",
            name="fk_destination_publication_destination_id_destinations",
        ),
        sa.ForeignKeyConstraint(
            ["launch_area_code"],
            ["launch_areas.code"],
            name="fk_destination_publication_launch_area_code_launch_areas",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["data_sources.id"], name="fk_destination_publication_source_id_data_sources"
        ),
        sa.PrimaryKeyConstraint("destination_id", name="pk_destination_publication"),
    )
    op.create_index("ix_destination_publication_launch_area_code", "destination_publication", ["launch_area_code"])
    op.create_index(
        "ix_destination_publication_published",
        "destination_publication",
        ["destination_id"],
        postgresql_where=sa.text("status = 'published'"),
    )


def downgrade() -> None:
    op.drop_table("destination_publication")
    op.drop_table("launch_areas")
    op.drop_column("destinations", "editorial_fields")
