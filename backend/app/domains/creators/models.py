"""Creator programme: applications, approved creators (capacity enforced by DB trigger),
referral attribution, append-only points ledger and reward eligibility records."""

from __future__ import annotations

import uuid
from datetime import datetime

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
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col, uuid_pk

AUDIENCE_RANGES = ("under_1k", "1k_10k", "10k_50k", "50k_100k", "100k_500k", "500k_plus")


class CreatorProgramme(Base):
    """Singleton settings row (id = 1). Locked FOR UPDATE by the capacity trigger."""

    __tablename__ = "creator_programme"
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    capacity: Mapped[int] = mapped_column(Integer)
    # Null until the owner publishes creator programme terms; applications are refused until then.
    terms_version: Mapped[str | None] = mapped_column(String(32))
    terms_url: Mapped[str | None] = mapped_column(String(500))
    __table_args__ = (CheckConstraint("id = 1", name="singleton"), CheckConstraint("capacity >= 0", name="cap"))


class CreatorApplication(Base):
    __tablename__ = "creator_applications"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    contact_email: Mapped[str] = mapped_column(String(320))
    instagram_handle: Mapped[str | None] = mapped_column(String(64))
    x_handle: Mapped[str | None] = mapped_column(String(64))
    audience_range: Mapped[str] = mapped_column(String(16))
    terms_version: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(12), default="pending", server_default="pending")
    submitted_at: Mapped[datetime] = created_at_col()
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    decision_note: Mapped[str | None] = mapped_column(String(500))
    __table_args__ = (
        CheckConstraint("instagram_handle is not null or x_handle is not null", name="one_social"),
        CheckConstraint(
            "audience_range in ('under_1k','1k_10k','10k_50k','50k_100k','100k_500k','500k_plus')", name="audience"
        ),
        CheckConstraint("status in ('pending','approved','rejected','withdrawn')", name="status"),
        Index("uq_creator_app_open", "user_id", unique=True, postgresql_where=text("status in ('pending','approved')")),
    )


class Creator(Base):
    __tablename__ = "creators"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("creator_applications.id"), unique=True)
    referral_code: Mapped[str] = mapped_column(String(24), unique=True)
    status: Mapped[str] = mapped_column(String(12), default="active", server_default="active")
    approved_at: Mapped[datetime] = created_at_col()
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("status in ('active','suspended','revoked')", name="status"),
        CheckConstraint("referral_code ~ '^[A-Z0-9-]{6,24}$'", name="code_format"),
    )


class ReferralAttribution(Base):
    __tablename__ = "referral_attributions"
    id: Mapped[uuid.UUID] = uuid_pk()
    creator_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), index=True)
    referred_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    # How the code arrived, as reported by the client (never proof for a reward). Null before 0022.
    source: Mapped[str | None] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(12), default="joined", server_default="joined")
    attributed_at: Mapped[datetime] = created_at_col()
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    converting_purchase_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("purchases.id", ondelete="SET NULL"), unique=True
    )
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reversal_reason: Mapped[str | None] = mapped_column(String(48))
    __table_args__ = (
        CheckConstraint("status in ('joined','converted','reversed','rejected')", name="status"),
        CheckConstraint("source in ('manual','install')", name="source"),
    )


class PointsLedgerEntry(Base):
    """Append-only (UPDATE/DELETE blocked by trigger). Corrections are new reversal entries."""

    __tablename__ = "points_ledger"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    delta: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(24))
    source_type: Mapped[str] = mapped_column(String(24))
    source_id: Mapped[str] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)
    reverses_entry_id: Mapped[int | None] = mapped_column(ForeignKey("points_ledger.id"), unique=True)
    actor: Mapped[str] = mapped_column(String(64), default="system", server_default="system")
    note: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint("delta <> 0", name="nonzero"),
        CheckConstraint(
            "reason in ('qualifying_footprint','verified_referral','reversal','adjustment')", name="reason"
        ),
        CheckConstraint("(reason = 'reversal') = (reverses_entry_id is not null)", name="reversal_link"),
        Index("ix_points_user_created", "user_id", "created_at"),
    )


class CreatorRewardEligibility(Base):
    """Eligibility record for owner review. Nothing is booked or paid automatically."""

    __tablename__ = "creator_reward_eligibility"
    id: Mapped[uuid.UUID] = uuid_pk()
    creator_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"))
    reward: Mapped[str] = mapped_column(String(40))
    active_paying_subscribers: Mapped[int] = mapped_column(Integer)
    threshold: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="pending_review", server_default="pending_review")
    qualified_at: Mapped[datetime] = created_at_col()
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    review_note: Mapped[str | None] = mapped_column(String(500))
    __table_args__ = (
        UniqueConstraint("creator_id", "reward", name="uq_creator_reward"),
        CheckConstraint("reward in ('sponsored_international_trip')", name="reward"),
        CheckConstraint("status in ('pending_review','approved','rejected')", name="status"),
        CheckConstraint("active_paying_subscribers >= threshold", name="met_threshold"),
    )
