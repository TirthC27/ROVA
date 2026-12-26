"""BestTime crowd-data provider (Sprint 2): mappings, normalized provider cache, credit ledger, counters.

Additive only; no existing table changes. All tables are empty after migration and no BestTime call happens during
migration. Provider data lives only in these `besttime_*` tables, which the OpenData exporter never reads.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "0011"
down_revision = "0010"

TZ = sa.DateTime(timezone=True)


def _ts(name: str, nullable: bool = False) -> sa.Column:
    return sa.Column(name, TZ, server_default=sa.text("now()"), nullable=nullable)


def upgrade() -> None:
    op.create_table(
        "besttime_venues",
        sa.Column("venue_id", sa.String(80), primary_key=True),
        sa.Column("name", sa.String(256)),
        sa.Column("address", sa.String(1024)),
        sa.Column("lat", sa.Double()),
        sa.Column("lon", sa.Double()),
        sa.Column("timezone", sa.String(64)),
        sa.Column("venue_type", sa.String(48)),
        sa.Column("venue_types", pg.ARRAY(sa.String(64))),
        sa.Column("dwell_min", sa.SmallInteger()),
        sa.Column("dwell_max", sa.SmallInteger()),
        sa.Column("dwell_avg", sa.SmallInteger()),
        sa.Column("forecast_status", sa.String(24), server_default="unknown", nullable=False),
        sa.Column("week", pg.JSONB()),
        sa.Column("week_fetched_at", TZ),
        sa.Column("live", pg.JSONB()),
        sa.Column("live_available", sa.Boolean()),
        sa.Column("live_level", sa.String(16)),
        sa.Column("live_fetched_at", TZ),
        sa.Column("live_valid_until", TZ),
        _ts("created_at"),
        _ts("updated_at"),
        sa.CheckConstraint("forecast_status in ('unknown','ok','forecast_unavailable')", name="forecast_status"),
        sa.CheckConstraint("live_level is null or live_level in ('low','moderate','high')", name="live_level"),
        sa.CheckConstraint("(live_available is true) = (live_level is not null)", name="live_level_iff_available"),
    )
    op.create_index("ix_besttime_venues_live_valid", "besttime_venues", ["live_valid_until"])

    op.create_table(
        "besttime_venue_mappings",
        sa.Column(
            "destination_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("destinations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("state", sa.String(24), server_default="unmapped", nullable=False),
        sa.Column("besttime_venue_id", sa.String(80), sa.ForeignKey("besttime_venues.venue_id", ondelete="SET NULL")),
        sa.Column("candidate_venue_id", sa.String(80)),
        sa.Column("match_score", sa.Double()),
        sa.Column("match_reasons", pg.ARRAY(sa.String(40))),
        sa.Column("match_checks", pg.JSONB()),
        sa.Column("query_name", sa.String(256)),
        sa.Column("query_address", sa.String(1024)),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_attempt_at", TZ),
        sa.Column("retry_after", TZ),
        sa.Column("last_error", sa.String(200)),
        sa.Column("matched_at", TZ),
        _ts("created_at"),
        _ts("updated_at"),
        sa.CheckConstraint(
            "state in ('unmapped','matched','ambiguous','unsupported','temporarily_unavailable','invalidated')",
            name="state",
        ),
        sa.CheckConstraint("(state = 'matched') = (besttime_venue_id is not null)", name="venue_iff_matched"),
    )
    op.create_index("ix_besttime_venue_mappings_besttime_venue_id", "besttime_venue_mappings", ["besttime_venue_id"])
    op.create_index("ix_besttime_mappings_state", "besttime_venue_mappings", ["state"])

    op.create_table(
        "besttime_usage",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("operation", sa.String(24), nullable=False),
        sa.Column("bucket", sa.String(12), nullable=False),
        sa.Column("trigger", sa.String(24), nullable=False),
        sa.Column("destination_id", pg.UUID(as_uuid=True), sa.ForeignKey("destinations.id", ondelete="SET NULL")),
        sa.Column("provider_venue_id", sa.String(80)),
        sa.Column("country_code", sa.String(2)),
        sa.Column("status", sa.String(12), server_default="reserved", nullable=False),
        sa.Column("reserved_credits", sa.SmallInteger(), nullable=False),
        sa.Column("charged_credits", sa.SmallInteger()),
        sa.Column("confirmed_credits", sa.SmallInteger()),
        sa.Column("outcome", sa.String(32)),
        sa.Column("http_status", sa.SmallInteger()),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("failure_reason", sa.String(200)),
        _ts("created_at"),
        sa.Column("completed_at", TZ),
        sa.CheckConstraint(
            "operation in ('forecast_new', 'forecast_refresh', 'query_week', 'live', 'key_status')", name="operation"
        ),
        sa.CheckConstraint("bucket in ('forecast', 'query')", name="bucket"),
        sa.CheckConstraint("status in ('reserved','completed','failed','unknown')", name="status"),
        sa.CheckConstraint(
            "reserved_credits >= 0 and (charged_credits is null or charged_credits >= 0)", name="credits"
        ),
    )
    op.create_index("ix_besttime_usage_created", "besttime_usage", ["created_at"])
    op.create_index(
        "ix_besttime_usage_open", "besttime_usage", ["status"], postgresql_where=sa.text("status = 'reserved'")
    )

    op.create_table(
        "besttime_counters",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("operation", sa.String(24), primary_key=True),
        *[
            sa.Column(c, sa.BigInteger(), server_default="0", nullable=False)
            for c in (
                "cache_hits",
                "cache_misses",
                "deduplicated",
                "blocked_budget",
                "blocked_cooldown",
                "blocked_circuit",
            )
        ],
    )
    op.create_table(
        "besttime_inflight",
        sa.Column("key", sa.String(120), primary_key=True),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("expires_at", TZ, nullable=False),
    )
    op.create_table(
        "besttime_demand_daily",
        sa.Column(
            "destination_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("destinations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("requests", sa.Integer(), server_default="0", nullable=False),
    )
    op.create_index("ix_besttime_demand_day", "besttime_demand_daily", ["day"])
    op.create_table(
        "besttime_budget_alerts",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("period", sa.String(16), nullable=False),
        sa.Column("bucket", sa.String(12), nullable=False),
        sa.Column("threshold", sa.SmallInteger(), nullable=False),
        sa.Column("used", sa.Integer(), nullable=False),
        sa.Column("limit_value", sa.Integer(), nullable=False),
        _ts("created_at"),
        sa.UniqueConstraint("period", "bucket", "threshold", name="uq_besttime_alert"),
    )
    op.create_table(
        "besttime_balance_snapshots",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("credits_forecast", sa.Integer()),
        sa.Column("credits_query", sa.Integer()),
        sa.Column("ledger_forecast", sa.Integer(), nullable=False),
        sa.Column("ledger_query", sa.Integer(), nullable=False),
        _ts("taken_at"),
    )


def downgrade() -> None:
    for t in (
        "besttime_balance_snapshots",
        "besttime_budget_alerts",
        "besttime_demand_daily",
        "besttime_inflight",
        "besttime_counters",
        "besttime_usage",
        "besttime_venue_mappings",
        "besttime_venues",
    ):
        op.drop_table(t)
