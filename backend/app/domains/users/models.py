from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col, uuid_pk

# Optional consents managed through PUT /me/consents/{purpose}.
CONSENT_PURPOSES = ("community_sharing", "crowd_alerts", "push_notifications")
# Unified location authorization (nearby discovery + anonymised crowd intelligence). Stored in user_consents with
# policy_version = disclosure version, but managed only through /me/location-authorization (no separate toggle).
LOCATION_PURPOSE = "location"


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = uuid_pk()
    display_name: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    market: Mapped[str | None] = mapped_column(String(4))  # 'IN' | 'INTL' (display hint only)
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        # Values and meaning: app/domains/users/lifecycle.py.
        CheckConstraint("status in ('active','suspended','pending_deletion','deleting')", name="status"),
        CheckConstraint("market is null or market in ('IN','INTL')", name="market"),
    )


class UserRole(Base):
    __tablename__ = "user_roles"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(String(24), primary_key=True)
    granted_at: Mapped[datetime] = created_at_col()
    __table_args__ = (CheckConstraint("role in ('admin','reviewer')", name="role"),)


class UserPreferences(Base):
    __tablename__ = "user_preferences"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    travel_theme: Mapped[str | None] = mapped_column(String(16))
    appearance: Mapped[str] = mapped_column(String(16), default="system", server_default="system")
    locale: Mapped[str | None] = mapped_column(String(35))
    distance_unit: Mapped[str] = mapped_column(String(8), default="km", server_default="km")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        CheckConstraint("travel_theme is null or travel_theme in ('beach','mountain')", name="theme"),
        CheckConstraint("appearance in ('light','dark','system')", name="appearance"),
        CheckConstraint("distance_unit in ('km','mi')", name="distance_unit"),
    )


class UserConsent(Base):
    """Current consent state per purpose. Every change is also written to audit_events."""

    __tablename__ = "user_consents"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    purpose: Mapped[str] = mapped_column(String(32), primary_key=True)
    granted: Mapped[bool] = mapped_column(Boolean)
    policy_version: Mapped[str] = mapped_column(String(32))
    # `location` row only: the user's own 18+ declaration, required for venue presence contribution.
    age_confirmed: Mapped[bool | None] = mapped_column(Boolean)
    # `location` row only: moves on each withdrawal. Presence events made under an earlier value are rejected.
    generation: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        CheckConstraint(
            "purpose in ('location','community_sharing','crowd_alerts','push_notifications')",
            name="purpose",
        ),
    )


class AuthIdentity(Base):
    __tablename__ = "auth_identities"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(16))
    subject: Mapped[str] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(320))
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = created_at_col()
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("provider", "subject", name="uq_identity_provider_subject"),
        CheckConstraint("provider in ('google','demo')", name="provider"),
    )


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    device_label: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = created_at_col()
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(String(32))


class RefreshToken(Base):
    """Opaque refresh tokens, stored as SHA-256. Rotated on every use; reuse revokes the session."""

    __tablename__ = "refresh_tokens"
    id: Mapped[uuid.UUID] = uuid_pk()
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("auth_sessions.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    created_at: Mapped[datetime] = created_at_col()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UsedIdToken(Base):
    """Replay protection: a Google ID token may be exchanged once (kept until it expires)."""

    __tablename__ = "used_id_tokens"
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


Index("ix_auth_sessions_active", AuthSession.user_id, postgresql_where=AuthSession.revoked_at.is_(None))


class AccountEligibility(Base):
    """The user's confirmed 18+ eligibility, from a self-declared date of birth that is not stored. No row = not yet
    confirmed (accounts older than this check). This is not age or identity verification."""

    __tablename__ = "account_eligibility"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    minimum_age: Mapped[int] = mapped_column(Integer)
    reference_time_zone: Mapped[str] = mapped_column(String(64))  # whose calendar date the age was computed on


class PolicyRecord(Base):
    """What the user was shown, or accepted, by a deliberate registration action: Terms are `accepted`, the Privacy
    Policy is only `presented`. Never written for an account that did not perform that action."""

    __tablename__ = "policy_records"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    document: Mapped[str] = mapped_column(String(16), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), primary_key=True)
    action: Mapped[str] = mapped_column(String(16))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    flow: Mapped[str] = mapped_column(String(32))
    mechanism: Mapped[str] = mapped_column(String(32))
    policy_url: Mapped[str] = mapped_column(String(500))
    __table_args__ = (
        CheckConstraint(
            "(document = 'terms' and action = 'accepted') or (document = 'privacy' and action = 'presented')",
            name="document_action",
        ),
    )
