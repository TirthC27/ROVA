"""Plan catalogue, provider product mapping, verified purchases, billing event ledger, entitlements."""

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
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col, uuid_pk


class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[uuid.UUID] = uuid_pk()
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(16))
    tier: Mapped[str] = mapped_column(String(8), default="plus", server_default="plus")
    market: Mapped[str] = mapped_column(String(4))
    currency: Mapped[str] = mapped_column(String(3))
    price_minor: Mapped[int] = mapped_column(BigInteger)
    billing_period: Mapped[str | None] = mapped_column(String(8))  # ISO 8601 duration, subscriptions only
    unit: Mapped[str | None] = mapped_column(String(8))  # 'day' for Trip Pass
    min_units: Mapped[int | None] = mapped_column(Integer)
    max_units: Mapped[int | None] = mapped_column(Integer)  # null = no product-defined maximum
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    __table_args__ = (
        CheckConstraint("kind in ('subscription','trip_pass')", name="kind"),
        CheckConstraint("tier in ('plus')", name="tier"),
        CheckConstraint("market in ('IN','INTL')", name="market"),
        CheckConstraint("price_minor > 0", name="price"),
        CheckConstraint("kind <> 'subscription' or billing_period is not null", name="sub_period"),
        CheckConstraint("kind <> 'trip_pass' or (unit = 'day' and min_units >= 1)", name="trip_units"),
        CheckConstraint("max_units is null or max_units >= min_units", name="max_units"),
    )


class PlanProviderProduct(Base):
    """Owner-configured mapping of a plan to a billing-channel SKU. Empty until configured."""

    __tablename__ = "plan_provider_products"
    id: Mapped[uuid.UUID] = uuid_pk()
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(16))
    product_id: Mapped[str] = mapped_column(String(150))
    base_plan_id: Mapped[str] = mapped_column(String(150), default="", server_default="")
    __table_args__ = (
        UniqueConstraint("provider", "product_id", "base_plan_id", name="uq_provider_product"),
        CheckConstraint("provider in ('google_play','demo')", name="provider"),
    )


class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    provider: Mapped[str] = mapped_column(String(16))
    purchase_token: Mapped[str] = mapped_column(String(2048))
    order_id: Mapped[str | None] = mapped_column(String(200))
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id"))
    product_id: Mapped[str] = mapped_column(String(150))
    kind: Mapped[str] = mapped_column(String(16))
    quantity: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    state: Mapped[str] = mapped_column(String(16))
    is_paid: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    region_code: Mapped[str | None] = mapped_column(String(2))
    price_minor: Mapped[int | None] = mapped_column(BigInteger)  # as reported by provider, never by client
    currency: Mapped[str | None] = mapped_column(String(3))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    auto_renewing: Mapped[bool | None] = mapped_column(Boolean)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    linked_purchase_token: Mapped[str | None] = mapped_column(String(2048))
    provider_state_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        UniqueConstraint("provider", "purchase_token", name="uq_purchase_token"),
        Index("uq_purchase_order", "provider", "order_id", unique=True, postgresql_where=text("order_id is not null")),
        CheckConstraint("kind in ('subscription','trip_pass')", name="kind"),
        CheckConstraint(
            "state in ('pending','active','in_grace','on_hold','paused','canceled','expired',"
            "'refunded','revoked','invalid')",
            name="state",
        ),
        CheckConstraint("quantity >= 1", name="quantity"),
        CheckConstraint("provider in ('google_play','demo')", name="provider"),
    )


class BillingEvent(Base):
    """Immutable ledger of provider notifications and verifications (replay-protected by unique id)."""

    __tablename__ = "billing_events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(16))
    provider_event_id: Mapped[str] = mapped_column(String(200))
    event_type: Mapped[str] = mapped_column(String(60))
    purchase_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("purchases.id", ondelete="SET NULL"))
    event_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = created_at_col()
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    result: Mapped[str] = mapped_column(String(32))
    __table_args__ = (UniqueConstraint("provider", "provider_event_id", name="uq_billing_event"),)


class Entitlement(Base):
    __tablename__ = "entitlements"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    tier: Mapped[str] = mapped_column(String(8), default="plus", server_default="plus")
    source: Mapped[str] = mapped_column(String(16))
    purchase_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("purchases.id", ondelete="SET NULL"), unique=True)
    creator_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), unique=True)
    status: Mapped[str] = mapped_column(String(12))
    is_paid: Mapped[bool] = mapped_column(Boolean)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        CheckConstraint("source in ('subscription','trip_pass','creator_grant','admin_grant')", name="source"),
        CheckConstraint(
            "status in ('active','grace','on_hold','paused','expired','revoked','refunded')", name="status"
        ),
        CheckConstraint("(source in ('subscription','trip_pass')) = (purchase_id is not null)", name="purchase_link"),
        CheckConstraint("source <> 'creator_grant' or (creator_id is not null and not is_paid)", name="creator_grant"),
        CheckConstraint("ends_at is null or ends_at > starts_at", name="period"),
        Index("ix_entitlements_current", "user_id", "status", "ends_at"),
    )
