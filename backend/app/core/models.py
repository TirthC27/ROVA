"""Cross-cutting tables: data provenance, idempotency, audit log, service keys, durable jobs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col, uuid_pk


class DataSource(Base):
    """Provenance and licensing for every externally sourced record."""

    __tablename__ = "data_sources"
    id: Mapped[uuid.UUID] = uuid_pk()
    key: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(32))
    license_name: Mapped[str] = mapped_column(String(200))
    license_url: Mapped[str | None] = mapped_column(String(500))
    attribution_text: Mapped[str] = mapped_column(String(500))
    terms_url: Mapped[str | None] = mapped_column(String(500))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    # True only for demo-mode synthetic sources. Live databases must contain none (verify_no_demo_data.py).
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint(
            "kind in ('destinations','photos','boundaries','crowd','maps','terrain','places','hours','community')",
            name="kind",
        ),
    )


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    id: Mapped[uuid.UUID] = uuid_pk()
    scope: Mapped[str] = mapped_column(String(80))  # user id or service key id
    key: Mapped[str] = mapped_column(String(128))
    method: Mapped[str] = mapped_column(String(8))
    path: Mapped[str] = mapped_column(String(300))
    request_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    status_code: Mapped[int | None] = mapped_column(SmallInteger)
    response_body: Mapped[Any | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        UniqueConstraint("scope", "key", name="uq_idempotency_scope_key"),
        Index("ix_idempotency_created", "created_at"),
    )


class TriggerCounter(Base):
    """Fixed-window counters for limits that must hold across API processes and restarts (paid provider triggers,
    DEF-02). The subject is stored only as a keyed hash, never as a raw IP address or account id; rows are deleted by
    housekeeping once their window has ended."""

    __tablename__ = "trigger_counters"
    subject_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    count: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_trigger_counters_expires", "expires_at"),)


class AuditEvent(Base):
    """Append-only (enforced by trigger). Metadata must already be redacted."""

    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor_type: Mapped[str] = mapped_column(String(16))
    actor_id: Mapped[str | None] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(80))
    target_type: Mapped[str | None] = mapped_column(String(48))
    target_id: Mapped[str | None] = mapped_column(String(64))
    request_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint("actor_type in ('user','admin','service','system')", name="actor_type"),
        Index("ix_audit_target", "target_type", "target_id"),
        Index("ix_audit_created", "created_at"),
    )


class ServiceApiKey(Base):
    """Credentials for ingestion/internal service callers. Only a SHA-256 hash is stored."""

    __tablename__ = "service_api_keys"
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(100), unique=True)
    key_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    scopes: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    data_source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("data_sources.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at_col()
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Job(Base):
    """Durable Postgres-backed job queue (SELECT ... FOR UPDATE SKIP LOCKED)."""

    __tablename__ = "jobs"
    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    dedupe_key: Mapped[str | None] = mapped_column(String(200), unique=True)
    status: Mapped[str] = mapped_column(String(16), default="queued", server_default="queued")
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, default=8, server_default="8")
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by: Mapped[str | None] = mapped_column(String(80))
    last_error: Mapped[str | None] = mapped_column(String(2000))
    created_at: Mapped[datetime] = created_at_col()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("status in ('queued','running','succeeded','failed','dead')", name="status"),
        Index("ix_jobs_ready", "status", "run_at"),
    )


class DeploymentMarker(Base):
    """Stamps a database as demo or live on first start; the API refuses to start against the other mode."""

    __tablename__ = "deployment_marker"
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    mode: Mapped[str] = mapped_column(String(8))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint("id = 1", name="singleton"),
        CheckConstraint("mode in ('demo','live')", name="mode"),
    )


class AccountDeletion(Base):
    """One row per account scheduled for permanent deletion (app/domains/users/deletion.py). No foreign key: after
    cleanup it stays as a tombstone (random account id and timestamps only) for backup-restore reconciliation."""

    __tablename__ = "account_deletions"
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    previous_status: Mapped[str] = mapped_column(String(16))  # restored on recovery (keeps a suspension)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # failed cleanup attempts
    last_error: Mapped[str | None] = mapped_column(String(80))  # exception class name only
    __table_args__ = (
        CheckConstraint("previous_status in ('active','suspended')", name="previous_status"),
        Index("ix_account_deletions_due", "deadline_at", postgresql_where=text("completed_at is null")),
    )


class MediaUpload(Base):
    """User photo. Re-encoded server-side (all EXIF incl. GPS removed). Private to the owner until approved."""

    __tablename__ = "media_uploads"
    id: Mapped[uuid.UUID] = uuid_pk()
    owner_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(16))
    storage_key: Mapped[str] = mapped_column(String(300), unique=True)
    content_type: Mapped[str] = mapped_column(String(32))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="pending_review", server_default="pending_review")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint("purpose in ('footprint','local_awareness')", name="purpose"),
        CheckConstraint("status in ('pending_review','approved','rejected','removed')", name="status"),
        CheckConstraint("content_type in ('image/jpeg','image/webp')", name="content_type"),
        Index("ix_media_pending", "created_at", postgresql_where=text("status = 'pending_review'")),
    )
