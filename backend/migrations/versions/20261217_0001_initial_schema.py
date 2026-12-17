"""initial schema

All ROVA tables, constraints and spatial/trigram indexes. Requires PostGIS 3.x and pg_trgm.

Revision ID: 0001
Revises:
Create Date: 2026-12-17 12:10:08.120821
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geography
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE SCHEMA IF NOT EXISTS sensitive")
    op.create_table(
        "audit_events",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("actor_type", sa.String(length=16), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("target_type", sa.String(length=48), nullable=True),
        sa.Column("target_id", sa.String(length=64), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column(
            "details", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "actor_type in ('user','admin','service','system')", name=op.f("ck_audit_events_actor_type")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_events")),
    )
    op.create_index("ix_audit_created", "audit_events", ["created_at"], unique=False)
    op.create_index("ix_audit_target", "audit_events", ["target_type", "target_id"], unique=False)
    op.create_table(
        "creator_programme",
        sa.Column("id", sa.SmallInteger(), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("terms_version", sa.String(length=32), nullable=True),
        sa.Column("terms_url", sa.String(length=500), nullable=True),
        sa.CheckConstraint("capacity >= 0", name=op.f("ck_creator_programme_cap")),
        sa.CheckConstraint("id = 1", name=op.f("ck_creator_programme_singleton")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_creator_programme")),
    )
    op.create_table(
        "data_sources",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("license_name", sa.String(length=200), nullable=False),
        sa.Column("license_url", sa.String(length=500), nullable=True),
        sa.Column("attribution_text", sa.String(length=500), nullable=False),
        sa.Column("terms_url", sa.String(length=500), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "kind in ('destinations','photos','boundaries','crowd','maps','terrain','places','hours','community')",
            name=op.f("ck_data_sources_kind"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_sources")),
        sa.UniqueConstraint("key", name=op.f("uq_data_sources_key")),
    )
    op.create_table(
        "destination_categories",
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False),
        sa.Column("theme", sa.String(length=16), nullable=True),
        sa.Column("similarity_group", sa.String(length=32), nullable=False),
        sa.CheckConstraint(
            "theme is null or theme in ('beach','mountain')", name=op.f("ck_destination_categories_theme")
        ),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_destination_categories")),
    )
    op.create_table(
        "idempotency_keys",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("scope", sa.String(length=80), nullable=False),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("method", sa.String(length=8), nullable=False),
        sa.Column("path", sa.String(length=300), nullable=False),
        sa.Column("request_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("status_code", sa.SmallInteger(), nullable=True),
        sa.Column("response_body", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_idempotency_keys")),
        sa.UniqueConstraint("scope", "key", name="uq_idempotency_scope_key"),
    )
    op.create_index("ix_idempotency_created", "idempotency_keys", ["created_at"], unique=False)
    op.create_table(
        "jobs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=60), nullable=False),
        sa.Column(
            "payload", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column("dedupe_key", sa.String(length=200), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="queued", nullable=False),
        sa.Column("run_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="8", nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by", sa.String(length=80), nullable=True),
        sa.Column("last_error", sa.String(length=2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status in ('queued','running','succeeded','failed','dead')", name=op.f("ck_jobs_status")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jobs")),
        sa.UniqueConstraint("dedupe_key", name=op.f("uq_jobs_dedupe_key")),
    )
    op.create_index("ix_jobs_ready", "jobs", ["status", "run_at"], unique=False)
    op.create_table(
        "local_awareness_categories",
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=60), nullable=False),
        sa.Column("sort_order", sa.SmallInteger(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_local_awareness_categories")),
    )
    op.create_table(
        "plans",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("tier", sa.String(length=8), server_default="plus", nullable=False),
        sa.Column("market", sa.String(length=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("price_minor", sa.BigInteger(), nullable=False),
        sa.Column("billing_period", sa.String(length=8), nullable=True),
        sa.Column("unit", sa.String(length=8), nullable=True),
        sa.Column("min_units", sa.Integer(), nullable=True),
        sa.Column("max_units", sa.Integer(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sort_order", sa.SmallInteger(), server_default="0", nullable=False),
        sa.CheckConstraint("kind <> 'subscription' or billing_period is not null", name=op.f("ck_plans_sub_period")),
        sa.CheckConstraint(
            "kind <> 'trip_pass' or (unit = 'day' and min_units >= 1)", name=op.f("ck_plans_trip_units")
        ),
        sa.CheckConstraint("kind in ('subscription','trip_pass')", name=op.f("ck_plans_kind")),
        sa.CheckConstraint("market in ('IN','INTL')", name=op.f("ck_plans_market")),
        sa.CheckConstraint("tier in ('plus')", name=op.f("ck_plans_tier")),
        sa.CheckConstraint("max_units is null or max_units >= min_units", name=op.f("ck_plans_max_units")),
        sa.CheckConstraint("price_minor > 0", name=op.f("ck_plans_price")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plans")),
        sa.UniqueConstraint("code", name=op.f("uq_plans_code")),
    )
    op.create_table(
        "used_id_tokens",
        sa.Column("token_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("token_hash", name=op.f("pk_used_id_tokens")),
    )
    op.create_index(op.f("ix_used_id_tokens_expires_at"), "used_id_tokens", ["expires_at"], unique=False)
    op.create_table(
        "users",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("display_name", sa.String(length=60), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("market", sa.String(length=4), nullable=True),
        sa.Column("onboarding_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("market is null or market in ('IN','INTL')", name=op.f("ck_users_market")),
        sa.CheckConstraint("status in ('active','suspended')", name=op.f("ck_users_status")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_table(
        "auth_identities",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("email_verified", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("provider in ('google')", name=op.f("ck_auth_identities_provider")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_auth_identities_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_identities")),
        sa.UniqueConstraint("provider", "subject", name="uq_identity_provider_subject"),
    )
    op.create_index(op.f("ix_auth_identities_user_id"), "auth_identities", ["user_id"], unique=False)
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("device_label", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.String(length=32), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_auth_sessions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_sessions")),
    )
    op.create_index(
        "ix_auth_sessions_active",
        "auth_sessions",
        ["user_id"],
        unique=False,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_index(op.f("ix_auth_sessions_user_id"), "auth_sessions", ["user_id"], unique=False)
    op.create_table(
        "creator_applications",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("contact_email", sa.String(length=320), nullable=False),
        sa.Column("instagram_handle", sa.String(length=64), nullable=True),
        sa.Column("x_handle", sa.String(length=64), nullable=True),
        sa.Column("audience_range", sa.String(length=16), nullable=False),
        sa.Column("terms_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=12), server_default="pending", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_user_id", sa.UUID(), nullable=True),
        sa.Column("decision_note", sa.String(length=500), nullable=True),
        sa.CheckConstraint(
            "audience_range in ('under_1k','1k_10k','10k_50k','50k_100k','100k_500k','500k_plus')",
            name=op.f("ck_creator_applications_audience"),
        ),
        sa.CheckConstraint(
            "status in ('pending','approved','rejected','withdrawn')", name=op.f("ck_creator_applications_status")
        ),
        sa.CheckConstraint(
            "instagram_handle is not null or x_handle is not null", name=op.f("ck_creator_applications_one_social")
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name=op.f("fk_creator_applications_reviewer_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_creator_applications_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_creator_applications")),
    )
    op.create_index(op.f("ix_creator_applications_user_id"), "creator_applications", ["user_id"], unique=False)
    op.create_index(
        "uq_creator_app_open",
        "creator_applications",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status in ('pending','approved')"),
    )
    op.create_table(
        "notification_preferences",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("push_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("crowd_alerts", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("community_activity", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("creator_updates", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("subscription_updates", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("quiet_hours_start", sa.String(length=5), nullable=True),
        sa.Column("quiet_hours_end", sa.String(length=5), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_notification_preferences_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_notification_preferences")),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("type", sa.String(length=24), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("body", sa.String(length=500), nullable=False),
        sa.Column("deep_link", sa.String(length=300), nullable=True),
        sa.Column(
            "data", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column("dedupe_key", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "deep_link is null or deep_link like 'rova://%'", name=op.f("ck_notifications_deep_link_scheme")
        ),
        sa.CheckConstraint(
            "type in ('crowd_alert','creator_application','creator_reward','subscription','support','community')",
            name=op.f("ck_notifications_type"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_notifications_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
        sa.UniqueConstraint("user_id", "dedupe_key", name="uq_notification_dedupe"),
    )
    op.create_index("ix_notifications_inbox", "notifications", ["user_id", "created_at"], unique=False)
    op.create_index(
        "ix_notifications_unread",
        "notifications",
        ["user_id"],
        unique=False,
        postgresql_where=sa.text("read_at is null"),
    )
    op.create_geospatial_table(
        "places",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("admin_name", sa.String(length=200), nullable=True),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column(
            "location",
            Geography(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeogFromText",
                name="geography",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "boundary",
            Geography(
                geometry_type="MULTIPOLYGON",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeogFromText",
                name="geography",
            ),
            nullable=True,
        ),
        sa.Column("population", sa.BigInteger(), nullable=True),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("source_ref", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind in ('country','state','district','city','town','area')", name=op.f("ck_places_kind")),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.id"], name=op.f("fk_places_source_id_data_sources")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_places")),
        sa.UniqueConstraint("source_id", "source_ref", name="uq_places_source_ref"),
    )
    op.create_geospatial_index(
        "idx_places_boundary", "places", ["boundary"], unique=False, postgresql_using="gist", postgresql_ops={}
    )
    op.create_geospatial_index(
        "idx_places_location", "places", ["location"], unique=False, postgresql_using="gist", postgresql_ops={}
    )
    op.create_index(
        "ix_places_name_trgm",
        "places",
        [sa.literal_column("lower(name) gin_trgm_ops")],
        unique=False,
        postgresql_using="gin",
    )
    op.create_table(
        "plan_provider_products",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("plan_id", sa.UUID(), nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=False),
        sa.Column("product_id", sa.String(length=150), nullable=False),
        sa.Column("base_plan_id", sa.String(length=150), server_default="", nullable=False),
        sa.CheckConstraint("provider in ('google_play')", name=op.f("ck_plan_provider_products_provider")),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["plans.id"], name=op.f("fk_plan_provider_products_plan_id_plans"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plan_provider_products")),
        sa.UniqueConstraint("provider", "product_id", "base_plan_id", name="uq_provider_product"),
    )
    op.create_index(op.f("ix_plan_provider_products_plan_id"), "plan_provider_products", ["plan_id"], unique=False)
    op.create_table(
        "points_ledger",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("delta", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=24), nullable=False),
        sa.Column("source_type", sa.String(length=24), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("reverses_entry_id", sa.BigInteger(), nullable=True),
        sa.Column("actor", sa.String(length=64), server_default="system", nullable=False),
        sa.Column("note", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(reason = 'reversal') = (reverses_entry_id is not null)", name=op.f("ck_points_ledger_reversal_link")
        ),
        sa.CheckConstraint(
            "reason in ('qualifying_footprint','verified_referral','reversal','adjustment')",
            name=op.f("ck_points_ledger_reason"),
        ),
        sa.CheckConstraint("delta <> 0", name=op.f("ck_points_ledger_nonzero")),
        sa.ForeignKeyConstraint(
            ["reverses_entry_id"], ["points_ledger.id"], name=op.f("fk_points_ledger_reverses_entry_id_points_ledger")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_points_ledger_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_points_ledger")),
        sa.UniqueConstraint("idempotency_key", name=op.f("uq_points_ledger_idempotency_key")),
        sa.UniqueConstraint("reverses_entry_id", name=op.f("uq_points_ledger_reverses_entry_id")),
    )
    op.create_index("ix_points_user_created", "points_ledger", ["user_id", "created_at"], unique=False)
    op.create_table(
        "purchases",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("provider", sa.String(length=16), nullable=False),
        sa.Column("purchase_token", sa.String(length=2048), nullable=False),
        sa.Column("order_id", sa.String(length=200), nullable=True),
        sa.Column("plan_id", sa.UUID(), nullable=False),
        sa.Column("product_id", sa.String(length=150), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("quantity", sa.Integer(), server_default="1", nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("is_paid", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("region_code", sa.String(length=2), nullable=True),
        sa.Column("price_minor", sa.BigInteger(), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("auto_renewing", sa.Boolean(), nullable=True),
        sa.Column("acknowledged", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("linked_purchase_token", sa.String(length=2048), nullable=True),
        sa.Column("provider_state_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind in ('subscription','trip_pass')", name=op.f("ck_purchases_kind")),
        sa.CheckConstraint(
            "state in ('pending','active','in_grace','on_hold','paused','canceled','expired','refunded','revoked','invalid')",
            name=op.f("ck_purchases_state"),
        ),
        sa.CheckConstraint("quantity >= 1", name=op.f("ck_purchases_quantity")),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], name=op.f("fk_purchases_plan_id_plans")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_purchases_user_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_purchases")),
        sa.UniqueConstraint("provider", "purchase_token", name="uq_purchase_token"),
    )
    op.create_index(op.f("ix_purchases_user_id"), "purchases", ["user_id"], unique=False)
    op.create_index(
        "uq_purchase_order",
        "purchases",
        ["provider", "order_id"],
        unique=True,
        postgresql_where=sa.text("order_id is not null"),
    )
    op.create_table(
        "service_api_keys",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("key_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("scopes", postgresql.ARRAY(sa.String(length=40)), nullable=False),
        sa.Column("data_source_id", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            ["data_sources.id"],
            name=op.f("fk_service_api_keys_data_source_id_data_sources"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_service_api_keys")),
        sa.UniqueConstraint("key_hash", name=op.f("uq_service_api_keys_key_hash")),
        sa.UniqueConstraint("name", name=op.f("uq_service_api_keys_name")),
    )
    op.create_table(
        "support_requests",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("subject", sa.String(length=120), nullable=False),
        sa.Column("message", sa.String(length=4000), nullable=False),
        sa.Column("contact_email", sa.String(length=320), nullable=True),
        sa.Column("app_version", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=12), server_default="open", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "category in ('account','billing','maps','crowds','content','privacy','creator','other')",
            name=op.f("ck_support_requests_category"),
        ),
        sa.CheckConstraint("status in ('open','in_progress','closed')", name=op.f("ck_support_requests_status")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_support_requests_user_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_support_requests")),
    )
    op.create_index(op.f("ix_support_requests_user_id"), "support_requests", ["user_id"], unique=False)
    op.create_table(
        "user_consents",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("policy_version", sa.String(length=32), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "purpose in ('location_contribution','community_sharing','crowd_alerts','push_notifications')",
            name=op.f("ck_user_consents_purpose"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_consents_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "purpose", name=op.f("pk_user_consents")),
    )
    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("travel_theme", sa.String(length=16), nullable=True),
        sa.Column("appearance", sa.String(length=16), server_default="system", nullable=False),
        sa.Column("locale", sa.String(length=35), nullable=True),
        sa.Column("distance_unit", sa.String(length=8), server_default="km", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("appearance in ('light','dark','system')", name=op.f("ck_user_preferences_appearance")),
        sa.CheckConstraint("distance_unit in ('km','mi')", name=op.f("ck_user_preferences_distance_unit")),
        sa.CheckConstraint(
            "travel_theme is null or travel_theme in ('beach','mountain')", name=op.f("ck_user_preferences_theme")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_preferences_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_user_preferences")),
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("role in ('admin','reviewer')", name=op.f("ck_user_roles_role")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_roles_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "role", name=op.f("pk_user_roles")),
    )
    op.create_table(
        "billing_events",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=False),
        sa.Column("provider_event_id", sa.String(length=200), nullable=False),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("purchase_id", sa.UUID(), nullable=True),
        sa.Column("event_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column(
            "details", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column("result", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(
            ["purchase_id"], ["purchases.id"], name=op.f("fk_billing_events_purchase_id_purchases"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_billing_events")),
        sa.UniqueConstraint("provider", "provider_event_id", name="uq_billing_event"),
    )
    op.create_table(
        "creators",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column("referral_code", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=12), server_default="active", nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("referral_code ~ '^[A-Z0-9-]{6,24}$'", name=op.f("ck_creators_code_format")),
        sa.CheckConstraint("status in ('active','suspended','revoked')", name=op.f("ck_creators_status")),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["creator_applications.id"],
            name=op.f("fk_creators_application_id_creator_applications"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_creators_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_creators")),
        sa.UniqueConstraint("application_id", name=op.f("uq_creators_application_id")),
        sa.UniqueConstraint("referral_code", name=op.f("uq_creators_referral_code")),
        sa.UniqueConstraint("user_id", name=op.f("uq_creators_user_id")),
    )
    op.create_geospatial_table(
        "destinations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("description_source_id", sa.UUID(), nullable=True),
        sa.Column(
            "location",
            Geography(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeogFromText",
                name="geography",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("geofence_radius_m", sa.Integer(), server_default="200", nullable=False),
        sa.Column("place_id", sa.UUID(), nullable=True),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=True),
        sa.Column("opening_hours", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("hours_source_id", sa.UUID(), nullable=True),
        sa.Column("hours_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_hidden_gem", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("source_ref", sa.String(length=200), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status in ('active','inactive')", name=op.f("ck_destinations_status")),
        sa.CheckConstraint("geofence_radius_m between 25 and 3000", name=op.f("ck_destinations_geofence")),
        sa.CheckConstraint(
            "opening_hours is null or hours_source_id is not null", name=op.f("ck_destinations_hours_provenance")
        ),
        sa.ForeignKeyConstraint(
            ["category"], ["destination_categories.code"], name=op.f("fk_destinations_category_destination_categories")
        ),
        sa.ForeignKeyConstraint(
            ["description_source_id"],
            ["data_sources.id"],
            name=op.f("fk_destinations_description_source_id_data_sources"),
        ),
        sa.ForeignKeyConstraint(
            ["hours_source_id"], ["data_sources.id"], name=op.f("fk_destinations_hours_source_id_data_sources")
        ),
        sa.ForeignKeyConstraint(
            ["place_id"], ["places.id"], name=op.f("fk_destinations_place_id_places"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["data_sources.id"], name=op.f("fk_destinations_source_id_data_sources")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_destinations")),
        sa.UniqueConstraint("source_id", "source_ref", name="uq_destinations_source_ref"),
    )
    op.create_geospatial_index(
        "idx_destinations_location",
        "destinations",
        ["location"],
        unique=False,
        postgresql_using="gist",
        postgresql_ops={},
    )
    op.create_index(
        "ix_destinations_hidden_gem",
        "destinations",
        ["is_hidden_gem"],
        unique=False,
        postgresql_where=sa.text("is_hidden_gem"),
    )
    op.create_index(
        "ix_destinations_name_trgm",
        "destinations",
        [sa.literal_column("lower(name) gin_trgm_ops")],
        unique=False,
        postgresql_using="gin",
    )
    op.create_index(op.f("ix_destinations_place_id"), "destinations", ["place_id"], unique=False)
    op.create_geospatial_table(
        "map_regions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("place_id", sa.UUID(), nullable=True),
        sa.Column(
            "boundary",
            Geography(
                geometry_type="MULTIPOLYGON",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeogFromText",
                name="geography",
            ),
            nullable=True,
        ),
        sa.Column(
            "bounds",
            Geography(
                geometry_type="POLYGON",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeogFromText",
                name="geography",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("boundary_quality", sa.String(length=16), nullable=False),
        sa.Column("boundary_source_id", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(boundary_quality = 'bbox_only') = (boundary is null)", name=op.f("ck_map_regions_boundary_iff_quality")
        ),
        sa.CheckConstraint("boundary_quality in ('official','osm','bbox_only')", name=op.f("ck_map_regions_quality")),
        sa.CheckConstraint("kind in ('country','state','district','city','area')", name=op.f("ck_map_regions_kind")),
        sa.CheckConstraint(
            "boundary is null or boundary_source_id is not null", name=op.f("ck_map_regions_boundary_provenance")
        ),
        sa.ForeignKeyConstraint(
            ["boundary_source_id"], ["data_sources.id"], name=op.f("fk_map_regions_boundary_source_id_data_sources")
        ),
        sa.ForeignKeyConstraint(
            ["place_id"], ["places.id"], name=op.f("fk_map_regions_place_id_places"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_map_regions")),
        sa.UniqueConstraint("slug", name=op.f("uq_map_regions_slug")),
    )
    op.create_geospatial_index(
        "idx_map_regions_boundary",
        "map_regions",
        ["boundary"],
        unique=False,
        postgresql_using="gist",
        postgresql_ops={},
    )
    op.create_geospatial_index(
        "idx_map_regions_bounds", "map_regions", ["bounds"], unique=False, postgresql_using="gist", postgresql_ops={}
    )
    op.create_index(
        "ix_map_regions_name_trgm",
        "map_regions",
        [sa.literal_column("lower(name) gin_trgm_ops")],
        unique=False,
        postgresql_using="gin",
    )
    op.create_table(
        "push_tokens",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("session_id", sa.UUID(), nullable=True),
        sa.Column("token", sa.String(length=4096), nullable=False),
        sa.Column("platform", sa.String(length=10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("platform in ('android')", name=op.f("ck_push_tokens_platform")),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["auth_sessions.id"],
            name=op.f("fk_push_tokens_session_id_auth_sessions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_push_tokens_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_push_tokens")),
        sa.UniqueConstraint("token", name=op.f("uq_push_tokens_token")),
    )
    op.create_index(op.f("ix_push_tokens_user_id"), "push_tokens", ["user_id"], unique=False)
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("session_id", sa.UUID(), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["auth_sessions.id"],
            name=op.f("fk_refresh_tokens_session_id_auth_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refresh_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_refresh_tokens_token_hash")),
    )
    op.create_index(op.f("ix_refresh_tokens_session_id"), "refresh_tokens", ["session_id"], unique=False)
    op.create_table(
        "creator_reward_eligibility",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("creator_id", sa.UUID(), nullable=False),
        sa.Column("reward", sa.String(length=40), nullable=False),
        sa.Column("active_paying_subscribers", sa.Integer(), nullable=False),
        sa.Column("threshold", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending_review", nullable=False),
        sa.Column("qualified_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_user_id", sa.UUID(), nullable=True),
        sa.Column("review_note", sa.String(length=500), nullable=True),
        sa.CheckConstraint(
            "reward in ('sponsored_international_trip')", name=op.f("ck_creator_reward_eligibility_reward")
        ),
        sa.CheckConstraint(
            "status in ('pending_review','approved','rejected')", name=op.f("ck_creator_reward_eligibility_status")
        ),
        sa.CheckConstraint(
            "active_paying_subscribers >= threshold", name=op.f("ck_creator_reward_eligibility_met_threshold")
        ),
        sa.ForeignKeyConstraint(
            ["creator_id"],
            ["creators.id"],
            name=op.f("fk_creator_reward_eligibility_creator_id_creators"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name=op.f("fk_creator_reward_eligibility_reviewer_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_creator_reward_eligibility")),
        sa.UniqueConstraint("creator_id", "reward", name="uq_creator_reward"),
    )
    op.create_table(
        "crowd_aggregates",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_minutes", sa.SmallInteger(), nullable=False),
        sa.Column("contributor_count", sa.Integer(), nullable=True),
        sa.Column("suppressed", sa.Boolean(), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "level is null or level in ('low','moderate','high')", name=op.f("ck_crowd_aggregates_level")
        ),
        sa.CheckConstraint("suppressed = (contributor_count is null)", name=op.f("ck_crowd_aggregates_suppression")),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_crowd_aggregates_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crowd_aggregates")),
        sa.UniqueConstraint("destination_id", "window_start", name="uq_aggregate_window"),
    )
    op.create_index("ix_aggregate_window", "crowd_aggregates", ["window_start"], unique=False)
    op.create_table(
        "crowd_alert_subscriptions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("trigger_level", sa.String(length=16), nullable=False),
        sa.Column("last_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_notified_level", sa.String(length=16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("trigger_level in ('low','high')", name=op.f("ck_crowd_alert_subscriptions_trigger_level")),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_crowd_alert_subscriptions_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_crowd_alert_subscriptions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crowd_alert_subscriptions")),
        sa.UniqueConstraint("user_id", "destination_id", name="uq_alert_user_destination"),
    )
    op.create_index("ix_alert_destination", "crowd_alert_subscriptions", ["destination_id"], unique=False)
    op.create_index(
        op.f("ix_crowd_alert_subscriptions_user_id"), "crowd_alert_subscriptions", ["user_id"], unique=False
    )
    op.create_table(
        "crowd_conditions",
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=True),
        sa.Column("basis", sa.String(length=32), nullable=True),
        sa.Column("confidence", sa.String(length=8), nullable=True),
        sa.Column("estimated_visitors", sa.Integer(), nullable=True),
        sa.Column("sample_size_band", sa.String(length=16), nullable=True),
        sa.Column("reason", sa.String(length=48), nullable=True),
        sa.Column("source_id", sa.UUID(), nullable=True),
        sa.Column("as_of", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(status = 'unavailable') = (level is null)", name=op.f("ck_crowd_conditions_level_iff_available")
        ),
        sa.CheckConstraint(
            "confidence is null or confidence in ('low','medium','high')", name=op.f("ck_crowd_conditions_confidence")
        ),
        sa.CheckConstraint(
            "estimated_visitors is null or status = 'observed'", name=op.f("ck_crowd_conditions_estimate_only_observed")
        ),
        sa.CheckConstraint("status in ('observed','estimated','unavailable')", name=op.f("ck_crowd_conditions_status")),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_crowd_conditions_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["data_sources.id"], name=op.f("fk_crowd_conditions_source_id_data_sources")
        ),
        sa.PrimaryKeyConstraint("destination_id", name=op.f("pk_crowd_conditions")),
    )
    op.create_table(
        "crowd_prediction_models",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("method", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("training_windows", sa.Integer(), nullable=False),
        sa.Column("holdout_windows", sa.Integer(), nullable=False),
        sa.Column("holdout_accuracy", sa.Float(), nullable=True),
        sa.Column("baseline_accuracy", sa.Float(), nullable=True),
        sa.Column("trained_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status in ('ready','insufficient_data','failed_validation')",
            name=op.f("ck_crowd_prediction_models_status"),
        ),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_crowd_prediction_models_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crowd_prediction_models")),
    )
    op.create_index(
        op.f("ix_crowd_prediction_models_destination_id"), "crowd_prediction_models", ["destination_id"], unique=False
    )
    op.create_table(
        "crowd_source_readings",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("visitor_count", sa.Integer(), nullable=True),
        sa.Column("capacity", sa.Integer(), nullable=True),
        sa.Column("level", sa.String(length=16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "level is null or level in ('low','moderate','high')", name=op.f("ck_crowd_source_readings_level")
        ),
        sa.CheckConstraint("capacity is null or capacity > 0", name=op.f("ck_crowd_source_readings_capacity")),
        sa.CheckConstraint(
            "visitor_count is not null or level is not null", name=op.f("ck_crowd_source_readings_has_signal")
        ),
        sa.CheckConstraint("visitor_count is null or visitor_count >= 0", name=op.f("ck_crowd_source_readings_count")),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_crowd_source_readings_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["data_sources.id"], name=op.f("fk_crowd_source_readings_source_id_data_sources")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crowd_source_readings")),
        sa.UniqueConstraint("source_id", "destination_id", "observed_at", name="uq_source_reading"),
    )
    op.create_index(
        "ix_source_reading_dest_time", "crowd_source_readings", ["destination_id", "observed_at"], unique=False
    )
    op.create_table(
        "destination_photos",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("thumbnail_url", sa.String(length=1000), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("author", sa.String(length=300), nullable=False),
        sa.Column("license_name", sa.String(length=100), nullable=False),
        sa.Column("license_url", sa.String(length=500), nullable=True),
        sa.Column("attribution_text", sa.String(length=600), nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("source_ref", sa.String(length=500), nullable=False),
        sa.Column("source_page_url", sa.String(length=1000), nullable=True),
        sa.Column("position", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_destination_photos_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["data_sources.id"], name=op.f("fk_destination_photos_source_id_data_sources")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_destination_photos")),
        sa.UniqueConstraint("destination_id", "source_id", "source_ref", name="uq_photo_source"),
    )
    op.create_index(
        op.f("ix_destination_photos_destination_id"), "destination_photos", ["destination_id"], unique=False
    )
    op.create_table(
        "entitlements",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("tier", sa.String(length=8), server_default="plus", nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("purchase_id", sa.UUID(), nullable=True),
        sa.Column("creator_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("is_paid", sa.Boolean(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(source in ('subscription','trip_pass')) = (purchase_id is not null)",
            name=op.f("ck_entitlements_purchase_link"),
        ),
        sa.CheckConstraint(
            "source <> 'creator_grant' or (creator_id is not null and not is_paid)",
            name=op.f("ck_entitlements_creator_grant"),
        ),
        sa.CheckConstraint(
            "source in ('subscription','trip_pass','creator_grant','admin_grant')", name=op.f("ck_entitlements_source")
        ),
        sa.CheckConstraint(
            "status in ('active','grace','on_hold','paused','expired','revoked','refunded')",
            name=op.f("ck_entitlements_status"),
        ),
        sa.CheckConstraint("ends_at is null or ends_at > starts_at", name=op.f("ck_entitlements_period")),
        sa.ForeignKeyConstraint(
            ["creator_id"], ["creators.id"], name=op.f("fk_entitlements_creator_id_creators"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["purchase_id"], ["purchases.id"], name=op.f("fk_entitlements_purchase_id_purchases"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_entitlements_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entitlements")),
        sa.UniqueConstraint("creator_id", name=op.f("uq_entitlements_creator_id")),
        sa.UniqueConstraint("purchase_id", name=op.f("uq_entitlements_purchase_id")),
    )
    op.create_index("ix_entitlements_current", "entitlements", ["user_id", "status", "ends_at"], unique=False)
    op.create_index(op.f("ix_entitlements_user_id"), "entitlements", ["user_id"], unique=False)
    op.create_table(
        "footprints",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("visited_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("location_verified", sa.Boolean(), nullable=False),
        sa.Column("visibility", sa.String(length=12), server_default="private", nullable=False),
        sa.Column(
            "experience_tags", postgresql.ARRAY(sa.String(length=24)), server_default=sa.text("'{}'"), nullable=False
        ),
        sa.Column("review", sa.String(length=200), nullable=True),
        sa.Column("photo_key", sa.String(length=300), nullable=True),
        sa.Column("moderation_status", sa.String(length=24), server_default="visible", nullable=False),
        sa.Column("same_experience_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("helpful_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "experience_tags <@ ARRAY['peaceful','hidden_gem','worth_visiting','overcrowded','difficult_to_reach','beautiful_views']::varchar[]",
            name=op.f("ck_footprints_tags"),
        ),
        sa.CheckConstraint(
            "moderation_status in ('visible','hidden_pending_review','removed')", name=op.f("ck_footprints_moderation")
        ),
        sa.CheckConstraint(
            "visibility = 'private' or location_verified", name=op.f("ck_footprints_community_requires_verified")
        ),
        sa.CheckConstraint("visibility in ('private','community')", name=op.f("ck_footprints_visibility")),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_footprints_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_footprints_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_footprints")),
    )
    op.create_index(
        "ix_footprints_community",
        "footprints",
        ["destination_id", "created_at"],
        unique=False,
        postgresql_where=sa.text("visibility = 'community' and moderation_status = 'visible'"),
    )
    op.create_index(op.f("ix_footprints_destination_id"), "footprints", ["destination_id"], unique=False)
    op.create_index(op.f("ix_footprints_user_id"), "footprints", ["user_id"], unique=False)
    op.create_geospatial_table(
        "local_awareness_reports",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("author_user_id", sa.UUID(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("place_id", sa.UUID(), nullable=True),
        sa.Column("destination_id", sa.UUID(), nullable=True),
        sa.Column("location_label", sa.String(length=80), nullable=False),
        sa.Column(
            "location",
            Geography(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeogFromText",
                name="geography",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=60), nullable=False),
        sa.Column("body", sa.String(length=280), nullable=False),
        sa.Column("photo_key", sa.String(length=300), nullable=True),
        sa.Column("location_verified", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="published", nullable=False),
        sa.Column("upvotes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("downvotes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("flag_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status in ('published','hidden_pending_review','removed')", name=op.f("ck_local_awareness_reports_status")
        ),
        sa.CheckConstraint(
            "upvotes >= 0 and downvotes >= 0 and flag_count >= 0", name=op.f("ck_local_awareness_reports_counts")
        ),
        sa.ForeignKeyConstraint(
            ["author_user_id"],
            ["users.id"],
            name=op.f("fk_local_awareness_reports_author_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["category"],
            ["local_awareness_categories.code"],
            name=op.f("fk_local_awareness_reports_category_local_awareness_categories"),
        ),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_local_awareness_reports_destination_id_destinations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["place_id"], ["places.id"], name=op.f("fk_local_awareness_reports_place_id_places"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_local_awareness_reports")),
    )
    op.create_geospatial_index(
        "idx_local_awareness_reports_location",
        "local_awareness_reports",
        ["location"],
        unique=False,
        postgresql_using="gist",
        postgresql_ops={},
    )
    op.create_index(
        "ix_la_reports_feed", "local_awareness_reports", ["status", "valid_until", "created_at"], unique=False
    )
    op.create_index(
        op.f("ix_local_awareness_reports_author_user_id"), "local_awareness_reports", ["author_user_id"], unique=False
    )
    op.create_index(op.f("ix_local_awareness_reports_place_id"), "local_awareness_reports", ["place_id"], unique=False)
    op.create_table(
        "map_packages",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("region_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("format_version", sa.SmallInteger(), nullable=False),
        sa.Column("tile_type", sa.String(length=8), nullable=False),
        sa.Column("tile_encoding", sa.String(length=16), nullable=True),
        sa.Column("min_zoom", sa.SmallInteger(), nullable=False),
        sa.Column("max_zoom", sa.SmallInteger(), nullable=False),
        sa.Column("entitlement", sa.String(length=8), nullable=False),
        sa.Column("status", sa.String(length=12), server_default="draft", nullable=False),
        sa.Column("data_source_id", sa.UUID(), nullable=False),
        sa.Column("data_as_of", sa.DateTime(timezone=True), nullable=True),
        sa.Column("min_client_schema", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("entitlement in ('free','plus')", name=op.f("ck_map_packages_entitlement")),
        sa.CheckConstraint("format in ('pmtiles')", name=op.f("ck_map_packages_format")),
        sa.CheckConstraint(
            "kind <> 'terrain_3d' or entitlement = 'plus'", name=op.f("ck_map_packages_terrain_is_plus")
        ),
        sa.CheckConstraint(
            "kind <> 'terrain_3d' or tile_encoding in ('terrarium','mapbox')", name=op.f("ck_map_packages_terrain_enc")
        ),
        sa.CheckConstraint("kind in ('basemap_2d','terrain_3d')", name=op.f("ck_map_packages_kind")),
        sa.CheckConstraint("status in ('draft','published','retired')", name=op.f("ck_map_packages_status")),
        sa.CheckConstraint("tile_type in ('mvt','png','webp')", name=op.f("ck_map_packages_tile_type")),
        sa.CheckConstraint(
            "min_zoom >= 0 and max_zoom <= 22 and min_zoom <= max_zoom", name=op.f("ck_map_packages_zoom")
        ),
        sa.ForeignKeyConstraint(
            ["data_source_id"], ["data_sources.id"], name=op.f("fk_map_packages_data_source_id_data_sources")
        ),
        sa.ForeignKeyConstraint(
            ["region_id"], ["map_regions.id"], name=op.f("fk_map_packages_region_id_map_regions"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_map_packages")),
        sa.UniqueConstraint("region_id", "kind", "version", name="uq_package_version"),
    )
    op.create_index(op.f("ix_map_packages_region_id"), "map_packages", ["region_id"], unique=False)
    op.create_table(
        "push_deliveries",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("notification_id", sa.UUID(), nullable=False),
        sa.Column("push_token_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("provider_message_id", sa.String(length=200), nullable=True),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status in ('pending','sent','failed','invalid_token','skipped')", name=op.f("ck_push_deliveries_status")
        ),
        sa.ForeignKeyConstraint(
            ["notification_id"],
            ["notifications.id"],
            name=op.f("fk_push_deliveries_notification_id_notifications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["push_token_id"],
            ["push_tokens.id"],
            name=op.f("fk_push_deliveries_push_token_id_push_tokens"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_push_deliveries")),
        sa.UniqueConstraint("notification_id", "push_token_id", name="uq_push_delivery"),
    )
    op.create_table(
        "referral_attributions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("creator_id", sa.UUID(), nullable=False),
        sa.Column("referred_user_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=12), server_default="joined", nullable=False),
        sa.Column("attributed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("converted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("converting_purchase_id", sa.UUID(), nullable=True),
        sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reversal_reason", sa.String(length=48), nullable=True),
        sa.CheckConstraint(
            "status in ('joined','converted','reversed','rejected')", name=op.f("ck_referral_attributions_status")
        ),
        sa.ForeignKeyConstraint(
            ["converting_purchase_id"],
            ["purchases.id"],
            name=op.f("fk_referral_attributions_converting_purchase_id_purchases"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["creator_id"],
            ["creators.id"],
            name=op.f("fk_referral_attributions_creator_id_creators"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["referred_user_id"],
            ["users.id"],
            name=op.f("fk_referral_attributions_referred_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_referral_attributions")),
        sa.UniqueConstraint("converting_purchase_id", name=op.f("uq_referral_attributions_converting_purchase_id")),
        sa.UniqueConstraint("referred_user_id", name=op.f("uq_referral_attributions_referred_user_id")),
    )
    op.create_index(op.f("ix_referral_attributions_creator_id"), "referral_attributions", ["creator_id"], unique=False)
    op.create_table(
        "crowd_observations",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("contributor_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("accuracy_m", sa.SmallInteger(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_crowd_observations_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crowd_observations")),
        sa.UniqueConstraint("destination_id", "window_start", "contributor_hash", name="uq_obs_dedupe"),
        schema="sensitive",
    )
    op.create_index("ix_obs_received", "crowd_observations", ["received_at"], unique=False, schema="sensitive")
    op.create_index("ix_obs_window", "crowd_observations", ["window_start"], unique=False, schema="sensitive")
    op.create_table(
        "wishlist_items",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_wishlist_items_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_wishlist_items_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "destination_id", name=op.f("pk_wishlist_items")),
    )
    op.create_index(
        "ix_wishlist_destination_live",
        "wishlist_items",
        ["destination_id"],
        unique=False,
        postgresql_where=sa.text("deleted_at is null"),
    )
    op.create_index("ix_wishlist_sync", "wishlist_items", ["user_id", "updated_at"], unique=False)
    op.create_table(
        "crowd_predictions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("model_id", sa.UUID(), nullable=False),
        sa.Column("destination_id", sa.UUID(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_minutes", sa.SmallInteger(), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.String(length=8), nullable=False),
        sa.ForeignKeyConstraint(
            ["destination_id"],
            ["destinations.id"],
            name=op.f("fk_crowd_predictions_destination_id_destinations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["crowd_prediction_models.id"],
            name=op.f("fk_crowd_predictions_model_id_crowd_prediction_models"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crowd_predictions")),
        sa.UniqueConstraint("model_id", "window_start", name="uq_prediction_window"),
    )
    op.create_index("ix_prediction_dest_window", "crowd_predictions", ["destination_id", "window_start"], unique=False)
    op.create_table(
        "footprint_reactions",
        sa.Column("footprint_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind in ('same_experience','helpful')", name=op.f("ck_footprint_reactions_kind")),
        sa.ForeignKeyConstraint(
            ["footprint_id"],
            ["footprints.id"],
            name=op.f("fk_footprint_reactions_footprint_id_footprints"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_footprint_reactions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("footprint_id", "user_id", "kind", name=op.f("pk_footprint_reactions")),
    )
    op.create_table(
        "local_awareness_flags",
        sa.Column("report_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("reason", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "reason in ('inaccurate','outdated','offensive','spam','personal_info','other')",
            name=op.f("ck_local_awareness_flags_reason"),
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["local_awareness_reports.id"],
            name=op.f("fk_local_awareness_flags_report_id_local_awareness_reports"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_local_awareness_flags_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("report_id", "user_id", name=op.f("pk_local_awareness_flags")),
    )
    op.create_table(
        "local_awareness_votes",
        sa.Column("report_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("value", sa.SmallInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("value in (-1, 1)", name=op.f("ck_local_awareness_votes_value")),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["local_awareness_reports.id"],
            name=op.f("fk_local_awareness_votes_report_id_local_awareness_reports"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_local_awareness_votes_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("report_id", "user_id", name=op.f("pk_local_awareness_votes")),
    )
    op.create_table(
        "map_package_assets",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("package_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column(
            "details", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.CheckConstraint("role in ('tiles','style','glyphs','sprite')", name=op.f("ck_map_package_assets_role")),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_map_package_assets_sha256")),
        sa.CheckConstraint("size_bytes > 0", name=op.f("ck_map_package_assets_size")),
        sa.ForeignKeyConstraint(
            ["package_id"],
            ["map_packages.id"],
            name=op.f("fk_map_package_assets_package_id_map_packages"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_map_package_assets")),
        sa.UniqueConstraint("package_id", "role", "storage_key", name="uq_asset"),
    )
    op.create_index(op.f("ix_map_package_assets_package_id"), "map_package_assets", ["package_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_map_package_assets_package_id"), table_name="map_package_assets")
    op.drop_table("map_package_assets")
    op.drop_table("local_awareness_votes")
    op.drop_table("local_awareness_flags")
    op.drop_table("footprint_reactions")
    op.drop_index("ix_prediction_dest_window", table_name="crowd_predictions")
    op.drop_table("crowd_predictions")
    op.drop_index("ix_wishlist_sync", table_name="wishlist_items")
    op.drop_index(
        "ix_wishlist_destination_live", table_name="wishlist_items", postgresql_where=sa.text("deleted_at is null")
    )
    op.drop_table("wishlist_items")
    op.drop_index("ix_obs_window", table_name="crowd_observations", schema="sensitive")
    op.drop_index("ix_obs_received", table_name="crowd_observations", schema="sensitive")
    op.drop_table("crowd_observations", schema="sensitive")
    op.drop_index(op.f("ix_referral_attributions_creator_id"), table_name="referral_attributions")
    op.drop_table("referral_attributions")
    op.drop_table("push_deliveries")
    op.drop_index(op.f("ix_map_packages_region_id"), table_name="map_packages")
    op.drop_table("map_packages")
    op.drop_index(op.f("ix_local_awareness_reports_place_id"), table_name="local_awareness_reports")
    op.drop_index(op.f("ix_local_awareness_reports_author_user_id"), table_name="local_awareness_reports")
    op.drop_index("ix_la_reports_feed", table_name="local_awareness_reports")
    op.drop_geospatial_index(
        "idx_local_awareness_reports_location",
        table_name="local_awareness_reports",
        postgresql_using="gist",
        column_name="location",
    )
    op.drop_geospatial_table("local_awareness_reports")
    op.drop_index(op.f("ix_footprints_user_id"), table_name="footprints")
    op.drop_index(op.f("ix_footprints_destination_id"), table_name="footprints")
    op.drop_index(
        "ix_footprints_community",
        table_name="footprints",
        postgresql_where=sa.text("visibility = 'community' and moderation_status = 'visible'"),
    )
    op.drop_table("footprints")
    op.drop_index(op.f("ix_entitlements_user_id"), table_name="entitlements")
    op.drop_index("ix_entitlements_current", table_name="entitlements")
    op.drop_table("entitlements")
    op.drop_index(op.f("ix_destination_photos_destination_id"), table_name="destination_photos")
    op.drop_table("destination_photos")
    op.drop_index("ix_source_reading_dest_time", table_name="crowd_source_readings")
    op.drop_table("crowd_source_readings")
    op.drop_index(op.f("ix_crowd_prediction_models_destination_id"), table_name="crowd_prediction_models")
    op.drop_table("crowd_prediction_models")
    op.drop_table("crowd_conditions")
    op.drop_index(op.f("ix_crowd_alert_subscriptions_user_id"), table_name="crowd_alert_subscriptions")
    op.drop_index("ix_alert_destination", table_name="crowd_alert_subscriptions")
    op.drop_table("crowd_alert_subscriptions")
    op.drop_index("ix_aggregate_window", table_name="crowd_aggregates")
    op.drop_table("crowd_aggregates")
    op.drop_table("creator_reward_eligibility")
    op.drop_index(op.f("ix_refresh_tokens_session_id"), table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
    op.drop_index(op.f("ix_push_tokens_user_id"), table_name="push_tokens")
    op.drop_table("push_tokens")
    op.drop_index("ix_map_regions_name_trgm", table_name="map_regions", postgresql_using="gin")
    op.drop_geospatial_index(
        "idx_map_regions_bounds", table_name="map_regions", postgresql_using="gist", column_name="bounds"
    )
    op.drop_geospatial_index(
        "idx_map_regions_boundary", table_name="map_regions", postgresql_using="gist", column_name="boundary"
    )
    op.drop_geospatial_table("map_regions")
    op.drop_index(op.f("ix_destinations_place_id"), table_name="destinations")
    op.drop_index("ix_destinations_name_trgm", table_name="destinations", postgresql_using="gin")
    op.drop_index("ix_destinations_hidden_gem", table_name="destinations", postgresql_where=sa.text("is_hidden_gem"))
    op.drop_geospatial_index(
        "idx_destinations_location", table_name="destinations", postgresql_using="gist", column_name="location"
    )
    op.drop_geospatial_table("destinations")
    op.drop_table("creators")
    op.drop_table("billing_events")
    op.drop_table("user_roles")
    op.drop_table("user_preferences")
    op.drop_table("user_consents")
    op.drop_index(op.f("ix_support_requests_user_id"), table_name="support_requests")
    op.drop_table("support_requests")
    op.drop_table("service_api_keys")
    op.drop_index("uq_purchase_order", table_name="purchases", postgresql_where=sa.text("order_id is not null"))
    op.drop_index(op.f("ix_purchases_user_id"), table_name="purchases")
    op.drop_table("purchases")
    op.drop_index("ix_points_user_created", table_name="points_ledger")
    op.drop_table("points_ledger")
    op.drop_index(op.f("ix_plan_provider_products_plan_id"), table_name="plan_provider_products")
    op.drop_table("plan_provider_products")
    op.drop_index("ix_places_name_trgm", table_name="places", postgresql_using="gin")
    op.drop_geospatial_index(
        "idx_places_location", table_name="places", postgresql_using="gist", column_name="location"
    )
    op.drop_geospatial_index(
        "idx_places_boundary", table_name="places", postgresql_using="gist", column_name="boundary"
    )
    op.drop_geospatial_table("places")
    op.drop_index("ix_notifications_unread", table_name="notifications", postgresql_where=sa.text("read_at is null"))
    op.drop_index("ix_notifications_inbox", table_name="notifications")
    op.drop_table("notifications")
    op.drop_table("notification_preferences")
    op.drop_index(
        "uq_creator_app_open",
        table_name="creator_applications",
        postgresql_where=sa.text("status in ('pending','approved')"),
    )
    op.drop_index(op.f("ix_creator_applications_user_id"), table_name="creator_applications")
    op.drop_table("creator_applications")
    op.drop_index(op.f("ix_auth_sessions_user_id"), table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_active", table_name="auth_sessions", postgresql_where=sa.text("revoked_at IS NULL"))
    op.drop_table("auth_sessions")
    op.drop_index(op.f("ix_auth_identities_user_id"), table_name="auth_identities")
    op.drop_table("auth_identities")
    op.drop_table("users")
    op.drop_index(op.f("ix_used_id_tokens_expires_at"), table_name="used_id_tokens")
    op.drop_table("used_id_tokens")
    op.drop_table("plans")
    op.drop_table("local_awareness_categories")
    op.drop_index("ix_jobs_ready", table_name="jobs")
    op.drop_table("jobs")
    op.drop_index("ix_idempotency_created", table_name="idempotency_keys")
    op.drop_table("idempotency_keys")
    op.drop_table("destination_categories")
    op.drop_table("data_sources")
    op.drop_table("creator_programme")
    op.drop_index("ix_audit_target", table_name="audit_events")
    op.drop_index("ix_audit_created", table_name="audit_events")
    op.drop_table("audit_events")
    op.execute("DROP SCHEMA IF EXISTS sensitive CASCADE")
