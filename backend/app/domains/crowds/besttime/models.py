"""BestTime storage (migration 0011). Provider data is kept apart from the OSM-derived catalogue and never exported.

* `besttime_venues`: one row per BestTime venue id. Holds only the normalized fields ROVA serves (no raw payloads,
  ratings, reviews or prices). The typical week and the last live reading are overwritten in place; nothing is
  archived (retention: docs/backend/besttime/README.md).
* `besttime_venue_mappings`: ROVA destination (authoritative id) -> validated BestTime venue id, with the match
  evidence and cooldowns. One row per destination. Several destinations may point to one BestTime venue only when
  they are aliases of the same real place.
* `besttime_usage`: the credit ledger. Every billable call inserts a reservation first (under a transaction-level
  advisory lock, so concurrent processes cannot overspend), then completes it with the estimated charge. No
  credentials, no user ids, no IPs.
* `besttime_counters`: daily cache-hit / miss / de-duplication counters per operation (cheap upserts).
* `besttime_inflight`: cross-process single-flight markers with an expiry (crash recovery).
* `besttime_demand_daily`: meaningful requests per destination per day (refresh eligibility, hot venues).
* `besttime_budget_alerts`: budget thresholds already announced per period and bucket.
* `besttime_balance_snapshots`: provider-reported balances from GET /keys (free), for reconciliation.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col

MAPPING_STATES = ("unmapped", "matched", "ambiguous", "unsupported", "temporarily_unavailable", "invalidated")
OPERATIONS = ("forecast_new", "forecast_refresh", "query_week", "live", "key_status")
BUCKETS = ("forecast", "query")


class BestTimeVenue(Base):
    __tablename__ = "besttime_venues"
    venue_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(256))
    address: Mapped[str | None] = mapped_column(String(1024))
    lat: Mapped[float | None] = mapped_column(Double)
    lon: Mapped[float | None] = mapped_column(Double)
    timezone: Mapped[str | None] = mapped_column(String(64))
    venue_type: Mapped[str | None] = mapped_column(String(48))
    venue_types: Mapped[list[str] | None] = mapped_column(ARRAY(String(64)))
    dwell_min: Mapped[int | None] = mapped_column(SmallInteger)
    dwell_max: Mapped[int | None] = mapped_column(SmallInteger)
    dwell_avg: Mapped[int | None] = mapped_column(SmallInteger)
    # Typical week (normalized WeekProfile as JSON) -------------------------------------------------------------
    forecast_status: Mapped[str] = mapped_column(String(24), server_default="unknown")
    week: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # Written only by a database trigger from `week` (migration 0016): 168 cells, index weekday * 24 + hour; NULL
    # unknown, -1 closed. Hot reads use it instead of decoding the JSON; `week` stays the source of truth. An object
    # built in memory has None here and `read.week_hour` falls back to the JSON.
    week_hours: Mapped[list[int | None] | None] = mapped_column(ARRAY(SmallInteger))
    week_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Last live reading (overwritten; valid until the end of the venue's local clock hour) ----------------------
    live: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    live_available: Mapped[bool | None] = mapped_column()
    live_level: Mapped[str | None] = mapped_column(String(16))
    live_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    live_valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint("forecast_status in ('unknown','ok','forecast_unavailable')", name="forecast_status"),
        CheckConstraint("live_level is null or live_level in ('low','moderate','high')", name="live_level"),
        CheckConstraint("(live_available is true) = (live_level is not null)", name="live_level_iff_available"),
        Index("ix_besttime_venues_live_valid", "live_valid_until"),
    )


class BestTimeMapping(Base):
    __tablename__ = "besttime_venue_mappings"
    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), primary_key=True
    )
    state: Mapped[str] = mapped_column(String(24), server_default="unmapped")
    besttime_venue_id: Mapped[str | None] = mapped_column(
        ForeignKey("besttime_venues.venue_id", ondelete="SET NULL"), index=True
    )
    # Candidate returned by BestTime for an ambiguous or rejected match (kept for review, never served).
    candidate_venue_id: Mapped[str | None] = mapped_column(String(80))
    match_score: Mapped[float | None] = mapped_column(Double)
    match_reasons: Mapped[list[str] | None] = mapped_column(ARRAY(String(40)))
    match_checks: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    query_name: Mapped[str | None] = mapped_column(String(256))
    query_address: Mapped[str | None] = mapped_column(String(1024))
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retry_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # cooldown end
    last_error: Mapped[str | None] = mapped_column(String(200))
    matched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint(
            "state in ('unmapped','matched','ambiguous','unsupported','temporarily_unavailable','invalidated')",
            name="state",
        ),
        CheckConstraint("(state = 'matched') = (besttime_venue_id is not null)", name="venue_iff_matched"),
        Index("ix_besttime_mappings_state", "state"),
    )


class BestTimeUsage(Base):
    __tablename__ = "besttime_usage"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    operation: Mapped[str] = mapped_column(String(24))
    bucket: Mapped[str] = mapped_column(String(12))
    trigger: Mapped[str] = mapped_column(String(24))  # destination_view, quiet_nearby, admin_test, refresh, ...
    destination_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("destinations.id", ondelete="SET NULL"))
    provider_venue_id: Mapped[str | None] = mapped_column(String(80))
    country_code: Mapped[str | None] = mapped_column(String(2))
    status: Mapped[str] = mapped_column(String(12), server_default="reserved")
    reserved_credits: Mapped[int] = mapped_column(SmallInteger)
    # Estimated charge once the call finished (docs + measured behaviour); NULL while reserved.
    charged_credits: Mapped[int | None] = mapped_column(SmallInteger)
    confirmed_credits: Mapped[int | None] = mapped_column(SmallInteger)  # from reconciliation, when attributable
    outcome: Mapped[str | None] = mapped_column(String(32))
    http_status: Mapped[int | None] = mapped_column(SmallInteger)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    failure_reason: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = created_at_col()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(f"operation in {OPERATIONS}", name="operation"),
        CheckConstraint(f"bucket in {BUCKETS}", name="bucket"),
        CheckConstraint("status in ('reserved','completed','failed','unknown')", name="status"),
        CheckConstraint("reserved_credits >= 0 and (charged_credits is null or charged_credits >= 0)", name="credits"),
        Index("ix_besttime_usage_created", "created_at"),
        Index("ix_besttime_usage_open", "status", postgresql_where=text("status = 'reserved'")),
    )


class BestTimeCounter(Base):
    __tablename__ = "besttime_counters"
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    operation: Mapped[str] = mapped_column(String(24), primary_key=True)
    cache_hits: Mapped[int] = mapped_column(BigInteger, server_default="0")
    cache_misses: Mapped[int] = mapped_column(BigInteger, server_default="0")
    deduplicated: Mapped[int] = mapped_column(BigInteger, server_default="0")  # served by another request's call
    blocked_budget: Mapped[int] = mapped_column(BigInteger, server_default="0")
    blocked_cooldown: Mapped[int] = mapped_column(BigInteger, server_default="0")
    blocked_circuit: Mapped[int] = mapped_column(BigInteger, server_default="0")


class BestTimeInflight(Base):
    __tablename__ = "besttime_inflight"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class BestTimeDemand(Base):
    __tablename__ = "besttime_demand_daily"
    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("destinations.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    requests: Mapped[int] = mapped_column(Integer, server_default="0")
    __table_args__ = (Index("ix_besttime_demand_day", "day"),)


class BestTimeBudgetAlert(Base):
    __tablename__ = "besttime_budget_alerts"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    period: Mapped[str] = mapped_column(String(16))  # e.g. day:2026-12-25, month:2026-12
    bucket: Mapped[str] = mapped_column(String(12))  # forecast | query | total
    threshold: Mapped[int] = mapped_column(SmallInteger)  # 50, 75, 90, 100
    used: Mapped[int] = mapped_column(Integer)
    limit_value: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (UniqueConstraint("period", "bucket", "threshold", name="uq_besttime_alert"),)


class BestTimeBalanceSnapshot(Base):
    __tablename__ = "besttime_balance_snapshots"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    credits_forecast: Mapped[int | None] = mapped_column(Integer)
    credits_query: Mapped[int | None] = mapped_column(Integer)
    ledger_forecast: Mapped[int] = mapped_column(Integer)  # ROVA's charged total at snapshot time
    ledger_query: Mapped[int] = mapped_column(Integer)
    taken_at: Mapped[datetime] = created_at_col()
