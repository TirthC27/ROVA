"""Places, destinations, photos (with provenance) and Local Awareness reports."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from geoalchemy2 import Geography, Geometry
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Identity,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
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
    # --- Venue catalogue (Sprint 1, migration 0008). All optional: OSM may not provide them. ---------------
    osm_type: Mapped[str | None] = mapped_column(String(8))  # node | way | relation (primary OSM object)
    osm_id: Mapped[int | None] = mapped_column(BigInteger)
    osm_version: Mapped[int | None] = mapped_column(Integer)
    subcategory: Mapped[str | None] = mapped_column(String(48))
    alt_names: Mapped[list[str] | None] = mapped_column(ARRAY(String(200)))
    localized_names: Mapped[dict[str, str] | None] = mapped_column(JSONB(none_as_null=True))
    admin_region: Mapped[str | None] = mapped_column(String(200))  # state / region, from OSM admin boundaries
    locality: Mapped[str | None] = mapped_column(String(200))  # city / locality, from boundaries or addr:city
    website: Mapped[str | None] = mapped_column(String(500))
    opening_hours_raw: Mapped[str | None] = mapped_column(String(255))  # OSM value as mapped (unverified)
    # Boundary: Type A `mapped` (the venue's own OSM polygon), Type B `associated` (a building/site polygon
    # linked by containment + name or category evidence), Type C `none` (point only). Never a fabricated shape.
    boundary = mapped_column(Geography("MULTIPOLYGON", srid=4326, spatial_index=False), nullable=True)
    boundary_type: Mapped[str] = mapped_column(String(12), default="none", server_default="none")
    boundary_confidence: Mapped[str | None] = mapped_column(String(8))
    boundary_source_ref: Mapped[str | None] = mapped_column(String(40))  # e.g. way/123 (geometry provenance)
    boundary_flags: Mapped[list[str] | None] = mapped_column(ARRAY(String(32)))  # repairs and warnings
    boundary_area_m2: Mapped[float | None] = mapped_column(Double)
    boundary_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # OSM object timestamp
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # last import that saw it
    last_import_run_id: Mapped[int | None] = mapped_column(BigInteger)
    content_hash: Mapped[str | None] = mapped_column(String(32))
    inactive_reason: Mapped[str | None] = mapped_column(String(24))
    crowd_contribution_eligible: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    # Fields owned by editorial content; refresh paths must keep them (app/domains/discovery/editorial.py).
    editorial_fields: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list, server_default=text("'{}'"))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        UniqueConstraint("source_id", "source_ref", name="uq_destinations_source_ref"),
        CheckConstraint("status in ('active','inactive')", name="status"),
        CheckConstraint("boundary_type in ('mapped','associated','none')", name="boundary_type"),
        CheckConstraint(
            "(boundary_type = 'none') = (boundary is null) and "
            "(boundary_type = 'none') = (boundary_confidence is null)",
            name="boundary_consistency",
        ),
        CheckConstraint(
            "boundary_confidence is null or boundary_confidence in ('high','medium','low')", name="boundary_confidence"
        ),
        CheckConstraint("osm_type is null or osm_type in ('node','way','relation')", name="osm_type"),
        CheckConstraint(
            "inactive_reason is null or inactive_reason in ('source_removed','merged')", name="inactive_reason"
        ),
        Index("ix_destinations_country_status", "country_code", "status"),
        CheckConstraint("geofence_radius_m between 25 and 3000", name="geofence"),
        CheckConstraint("opening_hours is null or hours_source_id is not null", name="hours_provenance"),
        Index("ix_destinations_name_trgm", text("lower(name) gin_trgm_ops"), postgresql_using="gin"),
        # Migration 0017: KNN name search (ORDER BY lower(name) <-> q) for queries of 3+ characters.
        # Created by migration 0017 with gist_trgm_ops(siglen=32); Alembic cannot compare operator-class parameters,
        # so the model states the operator class only (as for the GIN index above).
        Index("ix_destinations_name_trgm_gist", text("(lower(name) || ' ') gist_trgm_ops"), postgresql_using="gist"),
        Index("ix_destinations_hidden_gem", "is_hidden_gem", postgresql_where=text("is_hidden_gem")),
    )


class DestinationOsmRef(Base):
    """Every OSM object that represents a destination (the primary object and any merged duplicates). The
    stable ROVA id survives OSM changes: a re-import resolves each object here before creating anything."""

    __tablename__ = "destination_osm_refs"
    osm_type: Mapped[str] = mapped_column(String(8), primary_key=True)
    osm_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(8))  # primary | merged
    first_seen_at: Mapped[datetime] = created_at_col()
    last_import_run_id: Mapped[int | None] = mapped_column(BigInteger)
    __table_args__ = (
        CheckConstraint("osm_type in ('node','way','relation')", name="osm_type"),
        CheckConstraint("role in ('primary','merged')", name="role"),
    )


class VenueIngestionRun(Base):
    """One execution of the OSM venue pipeline for one extract (optionally one region). The latest succeeded
    run per extract holds the imported source version used by incremental refreshes."""

    __tablename__ = "venue_ingestion_runs"
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    extract_key: Mapped[str] = mapped_column(String(64))
    region_key: Mapped[str | None] = mapped_column(String(64))
    countries: Mapped[list[str]] = mapped_column(ARRAY(String(2)))
    mode: Mapped[str] = mapped_column(String(16))  # full | update | dry_run
    status: Mapped[str] = mapped_column(String(16), default="running", server_default="running")
    source_url: Mapped[str | None] = mapped_column(String(500))
    source_sequence: Mapped[int | None] = mapped_column(BigInteger)
    source_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_bytes: Mapped[int | None] = mapped_column(BigInteger)
    source_md5: Mapped[str | None] = mapped_column(String(32))
    rules_version: Mapped[int | None] = mapped_column(Integer)
    stats: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = created_at_col()
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("mode in ('full','update','dry_run')", name="mode"),
        CheckConstraint("status in ('running','succeeded','failed','skipped','dry_run')", name="status"),
        Index("ix_venue_ingestion_runs_extract", "extract_key", "status", "finished_at"),
    )


class TimezoneArea(Base):
    """IANA timezone polygons (timezone-boundary-builder, ODbL), stored subdivided for fast point lookups.
    Reference data loaded by `scripts/venue_ingest.py timezones`; one release at a time."""

    __tablename__ = "timezone_areas"
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    tzid: Mapped[str] = mapped_column(String(64))
    release: Mapped[str] = mapped_column(String(16))
    geom = mapped_column(Geometry("GEOMETRY", srid=4326, spatial_index=True), nullable=False)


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


# --- Curated launch catalogue (migrations rd01-rd03) ------------------------------------------


class LaunchArea(Base):
    """A curated launch cluster (e.g. MUM-SOUTH). Geometry is optional and never derived from a bounding box."""

    __tablename__ = "launch_areas"
    code: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    admin_region: Mapped[str | None] = mapped_column(String(200))
    country_code: Mapped[str] = mapped_column(String(2))
    center = mapped_column(Geography("POINT", srid=4326, spatial_index=False), nullable=True)
    radius_m: Mapped[int | None] = mapped_column(Integer)
    boundary = mapped_column(Geography("MULTIPOLYGON", srid=4326, spatial_index=False), nullable=True)
    search_aliases: Mapped[list[str]] = mapped_column(ARRAY(String(200)), default=list, server_default=text("'{}'"))
    supported: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = created_at_col()


class DestinationPublication(Base):
    """Publication state and review record of a destination. No row means unpublished."""

    __tablename__ = "destination_publication"
    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(16), default="draft", server_default="draft")
    launch_area_code: Mapped[str | None] = mapped_column(ForeignKey("launch_areas.code"), index=True)
    launch_wave: Mapped[str | None] = mapped_column(String(8))
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_sources.id"))  # editorial provenance
    visitor_suitability: Mapped[str] = mapped_column(String(24), default="unreviewed", server_default="unreviewed")
    boundary_class: Mapped[str | None] = mapped_column(String(1))
    hours_evidence_ref: Mapped[str | None] = mapped_column(String(500))
    closure_rule: Mapped[str | None] = mapped_column(String(500))
    geo_checked_by: Mapped[str | None] = mapped_column(String(120))  # role or initials, never contact data
    geo_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[str | None] = mapped_column(String(120))  # content review
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(String(1000))
    status_changed_by: Mapped[str | None] = mapped_column(String(120))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    unpublished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        CheckConstraint("status in ('draft','in_review','published','unpublished','rejected')", name="status"),
        CheckConstraint(
            "visitor_suitability in ('unreviewed','public_visitor','not_visitor','private_residence')",
            name="visitor_suitability",
        ),
        CheckConstraint("boundary_class is null or boundary_class in ('A','B','C','D')", name="boundary_class"),
        Index("ix_destination_publication_published", "destination_id", postgresql_where=text("status = 'published'")),
    )


class CurationBatch(Base):
    """One applied editorial import. Written in the same transaction as its changes."""

    __tablename__ = "curation_batches"
    id: Mapped[uuid.UUID] = uuid_pk()
    file_name: Mapped[str] = mapped_column(String(255))
    file_sha256: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(16), default="applied", server_default="applied")
    actor: Mapped[str] = mapped_column(String(120))
    row_count: Mapped[int] = mapped_column(Integer)
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB)
    applied_at: Mapped[datetime] = created_at_col()
    rolled_back_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("status in ('applied','rolled_back')", name="status"),)


class CurationChange(Base):
    """Recovery information for one row written by a batch: its values before and after."""

    __tablename__ = "curation_changes"
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("curation_batches.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    table_name: Mapped[str] = mapped_column(String(40))
    row_key: Mapped[uuid.UUID] = mapped_column(index=True)  # destination, photo or review id; no FK on purpose
    pre_image: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))  # null: the batch created it
    post_image: Mapped[dict[str, Any]] = mapped_column(JSONB)
    __table_args__ = (
        UniqueConstraint("batch_id", "seq", name="uq_curation_changes_batch_id_seq"),
        CheckConstraint(
            "table_name in ('destinations','destination_publication','destination_photos',"
            "'destination_duplicate_reviews','destination_classifications')",
            name="table_name",
        ),
    )


class DestinationDuplicateReview(Base):
    """A pair of destinations that may be the same place, or parent and child. Nothing is merged automatically."""

    __tablename__ = "destination_duplicate_reviews"
    id: Mapped[uuid.UUID] = uuid_pk()
    destination_a: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"))
    destination_b: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"), index=True)
    state: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    primary_destination_id: Mapped[uuid.UUID | None] = mapped_column()  # kept record or parent
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB)
    reviewed_by: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        UniqueConstraint(
            "destination_a", "destination_b", name="uq_destination_duplicate_reviews_destination_a_destination_b"
        ),
        CheckConstraint("destination_a < destination_b", name="pair_order"),
        CheckConstraint("state in ('pending','duplicate','distinct','parent_child')", name="state"),
        CheckConstraint(
            "primary_destination_id is null or primary_destination_id in (destination_a, destination_b)",
            name="primary",
        ),
    )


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


class DestinationClassification(Base):
    """What the processed catalogue release says about a destination (migration rd06). Automated output only: the
    human review is `destination_publication`, which the import never writes and which always wins over it."""

    __tablename__ = "destination_classifications"
    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), primary_key=True
    )
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("curation_batches.id"))  # the batch that wrote this version
    run_id: Mapped[str] = mapped_column(String(80))  # processing run of the release
    rule_version: Mapped[str] = mapped_column(String(32))
    content_hash: Mapped[str | None] = mapped_column(String(32))  # of the record that was processed
    processing_status: Mapped[str] = mapped_column(String(32))
    publication_recommendation: Mapped[str] = mapped_column(String(48))
    visitor_suitability: Mapped[str] = mapped_column(String(32))
    access_restriction: Mapped[str] = mapped_column(String(32))
    residential_class: Mapped[str | None] = mapped_column(String(48))
    confidence: Mapped[str | None] = mapped_column(String(32))
    rule_id: Mapped[str | None] = mapped_column(String(64))
    proposed_category: Mapped[str | None] = mapped_column(String(32))
    secondary_flags: Mapped[list[str]] = mapped_column(ARRAY(String(64)), default=list, server_default=text("'{}'"))
    hold_reason: Mapped[str | None] = mapped_column(String(32))  # reversible recommendation hold
    __table_args__ = (
        CheckConstraint(
            "hold_reason is null or hold_reason in ('suspected_residence','suspected_restricted')", name="hold_reason"
        ),
        Index(
            "ix_destination_classifications_held", "destination_id", postgresql_where=text("hold_reason is not null")
        ),
    )
