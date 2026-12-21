"""Wishlist (sync with tombstones) and footprints (personal + opt-in community sharing)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col, uuid_pk

EXPERIENCE_TAGS = ("peaceful", "hidden_gem", "worth_visiting", "overcrowded", "difficult_to_reach", "beautiful_views")


class WishlistItem(Base):
    __tablename__ = "wishlist_items"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        Index("ix_wishlist_sync", "user_id", "updated_at"),
        Index("ix_wishlist_destination_live", "destination_id", postgresql_where=text("deleted_at is null")),
    )


class Footprint(Base):
    __tablename__ = "footprints"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("destinations.id", ondelete="CASCADE"), index=True)
    visited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    location_verified: Mapped[bool] = mapped_column(Boolean)
    visibility: Mapped[str] = mapped_column(String(12), default="private", server_default="private")
    experience_tags: Mapped[list[str]] = mapped_column(ARRAY(String(24)), default=list, server_default=text("'{}'"))
    review: Mapped[str | None] = mapped_column(String(200))
    sticker_id: Mapped[str | None] = mapped_column(String(32))
    photo_upload_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_uploads.id", ondelete="SET NULL"))
    flag_count: Mapped[int] = mapped_column(default=0, server_default="0")
    moderation_status: Mapped[str] = mapped_column(String(24), default="visible", server_default="visible")
    same_experience_count: Mapped[int] = mapped_column(default=0, server_default="0")
    helpful_count: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        CheckConstraint("visibility in ('private','community')", name="visibility"),
        CheckConstraint("moderation_status in ('visible','hidden_pending_review','removed')", name="moderation"),
        CheckConstraint(
            "experience_tags <@ ARRAY['peaceful','hidden_gem','worth_visiting','overcrowded',"
            "'difficult_to_reach','beautiful_views']::varchar[]",
            name="tags",
        ),
        CheckConstraint("visibility = 'private' or location_verified", name="community_requires_verified"),
        Index(
            "ix_footprints_community",
            "destination_id",
            "created_at",
            postgresql_where=text("visibility = 'community' and moderation_status = 'visible'"),
        ),
    )


class FootprintReaction(Base):
    __tablename__ = "footprint_reactions"
    footprint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("footprints.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), primary_key=True)
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (CheckConstraint("kind in ('same_experience','helpful')", name="kind"),)


class FootprintFlag(Base):
    __tablename__ = "footprint_flags"
    footprint_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("footprints.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    reason: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint(
            "reason in ('inaccurate','offensive','spam','personal_info','inappropriate_photo','other')", name="reason"
        ),
    )
