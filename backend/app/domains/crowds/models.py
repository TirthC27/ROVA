"""Crowd engine storage.

Sensitive contributor observations live in the separate `sensitive` schema, hold no coordinates and
no user id (only a per-day keyed hash for de-duplication), and are purged after a short retention.
Public reads only ever touch `crowd_conditions` / `crowd_predictions`, which contain no individual data.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col, uuid_pk

LEVELS = ("low", "moderate", "high")


class CrowdObservation(Base):
    __tablename__ = "crowd_observations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"))
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    contributor_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    accuracy_m: Mapped[int] = mapped_column(SmallInteger)
    # Latest fix time at this place in this window, so that a delayed fix cannot replace a newer one. NULL on rows
    # written before rd05 (and by the demo simulation): any fix is newer.
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        UniqueConstraint("destination_id", "window_start", "contributor_hash", name="uq_obs_dedupe"),
        Index("ix_obs_received", "received_at"),
        Index("ix_obs_window", "window_start"),
        {"schema": "sensitive"},
    )


class VenuePresence(Base):
    """One current presence record per contributor (account), so at most one per contributor and venue.
    Updated by heartbeats and purged after expiry: no visit history. Pseudonymous personal data."""

    __tablename__ = "venue_presence"
    contributor_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"))
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accuracy_band: Mapped[str] = mapped_column(String(8))
    __table_args__ = (
        CheckConstraint("accuracy_band in ('high','medium')", name="accuracy_band"),
        CheckConstraint("expires_at > confirmed_at", name="expiry"),
        Index("ix_presence_destination_expires", "destination_id", "expires_at"),
        Index("ix_presence_expires", "expires_at"),
        {"schema": "sensitive"},
    )


class PresenceEvent(Base):
    """Keyed hashes of processed event ids (replay protection), kept for the raw retention window. No venue."""

    __tablename__ = "presence_events"
    event_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    contributor_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    received_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        Index("ix_presence_events_contributor", "contributor_hash"),
        Index("ix_presence_events_received", "received_at"),
        {"schema": "sensitive"},
    )


class ContributorSecretEpoch(Base):
    """Fingerprint of the contributor secret that the transient records are keyed under. At most one row."""

    __tablename__ = "contributor_secret_epoch"
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32))
    registered_at: Mapped[datetime] = created_at_col()
    __table_args__ = (CheckConstraint("id = 1", name="single_row"), {"schema": "sensitive"})


class CrowdSourceReading(Base):
    """Readings from an authorized external source (e.g. operator gate counts). Never scraped."""

    __tablename__ = "crowd_source_readings"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    visitor_count: Mapped[int | None] = mapped_column(Integer)
    capacity: Mapped[int | None] = mapped_column(Integer)
    level: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        UniqueConstraint("source_id", "destination_id", "observed_at", name="uq_source_reading"),
        CheckConstraint("visitor_count is null or visitor_count >= 0", name="count"),
        CheckConstraint("capacity is null or capacity > 0", name="capacity"),
        CheckConstraint("level is null or level in ('low','moderate','high')", name="level"),
        CheckConstraint("visitor_count is not null or level is not null", name="has_signal"),
        Index("ix_source_reading_dest_time", "destination_id", "observed_at"),
    )


class CrowdAggregate(Base):
    """Per-destination time-window aggregate of distinct ROVA contributors.

    `contributor_count` is NULL when fewer than the minimum cohort contributed (suppressed).
    """

    __tablename__ = "crowd_aggregates"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"))
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_minutes: Mapped[int] = mapped_column(SmallInteger)
    contributor_count: Mapped[int | None] = mapped_column(Integer)
    suppressed: Mapped[bool] = mapped_column()
    level: Mapped[str | None] = mapped_column(String(16))
    computed_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        UniqueConstraint("destination_id", "window_start", name="uq_aggregate_window"),
        CheckConstraint("suppressed = (contributor_count is null)", name="suppression"),
        CheckConstraint("level is null or level in ('low','moderate','high')", name="level"),
        Index("ix_aggregate_window", "window_start"),
    )


class CrowdCondition(Base):
    """Current published condition per destination (one row, overwritten by the aggregation job)."""

    __tablename__ = "crowd_conditions"
    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[str] = mapped_column(String(16))
    level: Mapped[str | None] = mapped_column(String(16))
    basis: Mapped[str | None] = mapped_column(String(32))
    confidence: Mapped[str | None] = mapped_column(String(8))
    estimated_visitors: Mapped[int | None] = mapped_column(Integer)
    sample_size_band: Mapped[str | None] = mapped_column(String(16))
    reason: Mapped[str | None] = mapped_column(String(48))
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_sources.id"))
    as_of: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    computed_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint("status in ('observed','estimated','unavailable')", name="status"),
        CheckConstraint("(status = 'unavailable') = (level is null)", name="level_iff_available"),
        CheckConstraint("confidence is null or confidence in ('low','medium','high')", name="confidence"),
        CheckConstraint("estimated_visitors is null or status = 'observed'", name="estimate_only_observed"),
    )


class PredictionModel(Base):
    __tablename__ = "crowd_prediction_models"
    id: Mapped[uuid.UUID] = uuid_pk()
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"), index=True)
    method: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(24))
    training_windows: Mapped[int] = mapped_column(Integer)
    holdout_windows: Mapped[int] = mapped_column(Integer)
    holdout_accuracy: Mapped[float | None] = mapped_column(Float)
    baseline_accuracy: Mapped[float | None] = mapped_column(Float)
    trained_at: Mapped[datetime] = created_at_col()
    __table_args__ = (CheckConstraint("status in ('ready','insufficient_data','failed_validation')", name="status"),)


class CrowdPrediction(Base):
    __tablename__ = "crowd_predictions"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    model_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("crowd_prediction_models.id", ondelete="CASCADE"))
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"))
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_minutes: Mapped[int] = mapped_column(SmallInteger)
    level: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[str] = mapped_column(String(8))
    __table_args__ = (
        UniqueConstraint("model_id", "window_start", name="uq_prediction_window"),
        Index("ix_prediction_dest_window", "destination_id", "window_start"),
    )


class CrowdAlertSubscription(Base):
    __tablename__ = "crowd_alert_subscriptions"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"))
    trigger_level: Mapped[str] = mapped_column(String(16))
    last_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_notified_level: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        UniqueConstraint("user_id", "destination_id", name="uq_alert_user_destination"),
        CheckConstraint("trigger_level in ('low','high')", name="trigger_level"),
        Index("ix_alert_destination", "destination_id"),
    )
