"""Offline map regions and versioned packages (2D basemap and Plus 3D terrain)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col, uuid_pk


class MapRegion(Base):
    __tablename__ = "map_regions"
    id: Mapped[uuid.UUID] = uuid_pk()
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(16))
    country_code: Mapped[str] = mapped_column(String(2))
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="SET NULL"))
    boundary = mapped_column(Geography("MULTIPOLYGON", srid=4326, spatial_index=True), nullable=True)
    bounds = mapped_column(Geography("POLYGON", srid=4326, spatial_index=True), nullable=False)
    boundary_quality: Mapped[str] = mapped_column(String(16))
    boundary_source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_sources.id"))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint("kind in ('country','state','district','city','area')", name="kind"),
        CheckConstraint("boundary_quality in ('official','osm','bbox_only')", name="quality"),
        CheckConstraint("(boundary_quality = 'bbox_only') = (boundary is null)", name="boundary_iff_quality"),
        CheckConstraint("boundary is null or boundary_source_id is not null", name="boundary_provenance"),
        Index("ix_map_regions_name_trgm", text("lower(name) gin_trgm_ops"), postgresql_using="gin"),
    )


class MapPackage(Base):
    __tablename__ = "map_packages"
    id: Mapped[uuid.UUID] = uuid_pk()
    region_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("map_regions.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    version: Mapped[int] = mapped_column(Integer)
    format: Mapped[str] = mapped_column(String(16))
    format_version: Mapped[int] = mapped_column(SmallInteger)
    tile_type: Mapped[str] = mapped_column(String(8))
    tile_encoding: Mapped[str | None] = mapped_column(String(16))  # terrain: terrarium | mapbox
    min_zoom: Mapped[int] = mapped_column(SmallInteger)
    max_zoom: Mapped[int] = mapped_column(SmallInteger)
    entitlement: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(12), default="draft", server_default="draft")
    data_source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    data_as_of: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    min_client_schema: Mapped[int] = mapped_column(SmallInteger, default=1, server_default="1")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        UniqueConstraint("region_id", "kind", "version", name="uq_package_version"),
        CheckConstraint("kind in ('basemap_2d','terrain_3d')", name="kind"),
        CheckConstraint("format in ('pmtiles')", name="format"),
        CheckConstraint("tile_type in ('mvt','png','webp')", name="tile_type"),
        CheckConstraint("entitlement in ('free','plus')", name="entitlement"),
        CheckConstraint("kind <> 'terrain_3d' or entitlement = 'plus'", name="terrain_is_plus"),
        CheckConstraint("kind <> 'terrain_3d' or tile_encoding in ('terrarium','mapbox')", name="terrain_enc"),
        CheckConstraint("status in ('draft','published','retired')", name="status"),
        CheckConstraint("min_zoom >= 0 and max_zoom <= 22 and min_zoom <= max_zoom", name="zoom"),
    )


class MapPackageAsset(Base):
    """Every file a client needs for the package (tiles archive, style JSON, glyphs, sprites)."""

    __tablename__ = "map_package_assets"
    id: Mapped[uuid.UUID] = uuid_pk()
    package_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("map_packages.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    storage_key: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    content_type: Mapped[str] = mapped_column(String(100))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    __table_args__ = (
        UniqueConstraint("package_id", "role", "storage_key", name="uq_asset"),
        CheckConstraint("role in ('tiles','style','glyphs','sprite','routing','relief')", name="role"),
        CheckConstraint("size_bytes > 0", name="size"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256"),
    )
