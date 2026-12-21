"""Places, destinations, photos (with provenance) and Local Awareness reports."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col, uuid_pk


class Place(Base):
    """Searchable cities/districts/regions (e.g. 'South Goa'). Boundaries only when sourced."""

    __tablename__ = "places"
    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(200))
    admin_name: Mapped[str | None] = mapped_column(String(200))  # e.g. 'Goa'
    country_code: Mapped[str] = mapped_column(String(2))
    location = mapped_column(Geography("POINT", srid=4326, spatial_index=True), nullable=False)
    boundary = mapped_column(Geography("MULTIPOLYGON", srid=4326, spatial_index=True), nullable=True)
    population: Mapped[int | None] = mapped_column(BigInteger)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    source_ref: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        UniqueConstraint("source_id", "source_ref", name="uq_places_source_ref"),
        CheckConstraint("kind in ('country','state','district','city','town','area')", name="kind"),
        Index("ix_places_name_trgm", text("lower(name) gin_trgm_ops"), postgresql_using="gin"),
    )


class DestinationCategory(Base):
    __tablename__ = "destination_categories"
    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    label: Mapped[str] = mapped_column(String(80))
    theme: Mapped[str | None] = mapped_column(String(16))  # beach | mountain | null (neutral)
    similarity_group: Mapped[str] = mapped_column(String(32))
    __table_args__ = (CheckConstraint("theme is null or theme in ('beach','mountain')", name="theme"),)


class Destination(Base):
    __tablename__ = "destinations"
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(ForeignKey("destination_categories.code"))
    description: Mapped[str | None] = mapped_column(Text)
    description_source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_sources.id"))
    location = mapped_column(Geography("POINT", srid=4326, spatial_index=True), nullable=False)
    geofence_radius_m: Mapped[int] = mapped_column(Integer, default=200, server_default="200")
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="SET NULL"), index=True)
    country_code: Mapped[str] = mapped_column(String(2))
    timezone: Mapped[str | None] = mapped_column(String(64))
    # Verified weekly hours: [{"day": 0-6 (Mon=0), "open": "HH:MM", "close": "HH:MM"}], local time.
    opening_hours: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB(none_as_null=True))
    hours_source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_sources.id"))
    hours_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_hidden_gem: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    source_ref: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        UniqueConstraint("source_id", "source_ref", name="uq_destinations_source_ref"),
        CheckConstraint("status in ('active','inactive')", name="status"),
        CheckConstraint("geofence_radius_m between 25 and 3000", name="geofence"),
        CheckConstraint("opening_hours is null or hours_source_id is not null", name="hours_provenance"),
        Index("ix_destinations_name_trgm", text("lower(name) gin_trgm_ops"), postgresql_using="gin"),
        Index("ix_destinations_hidden_gem", "is_hidden_gem", postgresql_where=text("is_hidden_gem")),
    )


class DestinationPhoto(Base):
    """Only genuine, licensed photographs with author/licence attribution."""

    __tablename__ = "destination_photos"
    id: Mapped[uuid.UUID] = uuid_pk()
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(1000))
    thumbnail_url: Mapped[str | None] = mapped_column(String(1000))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    author: Mapped[str] = mapped_column(String(300))
    license_name: Mapped[str] = mapped_column(String(100))
    license_url: Mapped[str | None] = mapped_column(String(500))
    attribution_text: Mapped[str] = mapped_column(String(600))
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    source_ref: Mapped[str] = mapped_column(String(500))
    source_page_url: Mapped[str | None] = mapped_column(String(1000))
    position: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (UniqueConstraint("destination_id", "source_id", "source_ref", name="uq_photo_source"),)


# --- Local Awareness ---------------------------------------------------------------------------
# Scope from ROVA_UI/local awareness: community-contributed, place-scoped practical tips
# (e.g. "Taxi overcharge", "Cash only here") with category filter Transport/Expenses/Food,
# location label, relative time, short body, optional photo and up/down votes.


class LocalAwarenessCategory(Base):
    __tablename__ = "local_awareness_categories"
    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    label: Mapped[str] = mapped_column(String(60))
    sort_order: Mapped[int] = mapped_column(SmallInteger)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))


class LocalAwarenessReport(Base):
    __tablename__ = "local_awareness_reports"
    id: Mapped[uuid.UUID] = uuid_pk()
    author_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(ForeignKey("local_awareness_categories.code"))
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="SET NULL"), index=True)
    destination_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("destinations.id", ondelete="SET NULL"))
    location_label: Mapped[str] = mapped_column(String(80))
    # Location of the subject of the report (snapped to ~110 m grid), never the author's raw fix.
    location = mapped_column(Geography("POINT", srid=4326, spatial_index=True), nullable=False)
    title: Mapped[str] = mapped_column(String(60))
    body: Mapped[str] = mapped_column(String(280))
    sticker_id: Mapped[str | None] = mapped_column(String(32))
    photo_upload_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_uploads.id", ondelete="SET NULL"))
    location_verified: Mapped[bool] = mapped_column(Boolean)
    status: Mapped[str] = mapped_column(String(24), default="published", server_default="published")
    upvotes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    downvotes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    flag_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        CheckConstraint("status in ('published','hidden_pending_review','removed')", name="status"),
        CheckConstraint("upvotes >= 0 and downvotes >= 0 and flag_count >= 0", name="counts"),
        Index("ix_la_reports_feed", "status", "valid_until", "created_at"),
    )


class LocalAwarenessVote(Base):
    __tablename__ = "local_awareness_votes"
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("local_awareness_reports.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    value: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (CheckConstraint("value in (-1, 1)", name="value"),)


class LocalAwarenessFlag(Base):
    __tablename__ = "local_awareness_flags"
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("local_awareness_reports.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    reason: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint(
            "reason in ('inaccurate','outdated','offensive','spam','personal_info','inappropriate_photo','other')",
            name="reason",
        ),
    )
