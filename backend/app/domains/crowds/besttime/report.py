"""Usage report (admin endpoint and Sprint 2 scripts): budget, ledger by operation and country, counters, alerts,
mapping states. Contains no credentials and no personal data."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.domains.crowds.besttime import credits
from app.domains.crowds.besttime.models import (
    BestTimeBalanceSnapshot,
    BestTimeBudgetAlert,
    BestTimeCounter,
    BestTimeMapping,
    BestTimeUsage,
)


async def usage_report(session: AsyncSession) -> dict[str, Any]:
    by_op = (
        await session.execute(
            select(
                BestTimeUsage.operation,
                BestTimeUsage.status,
                BestTimeUsage.outcome,
                func.count(),
                func.sum(func.coalesce(BestTimeUsage.charged_credits, BestTimeUsage.reserved_credits)),
                func.avg(BestTimeUsage.duration_ms),
            ).group_by(BestTimeUsage.operation, BestTimeUsage.status, BestTimeUsage.outcome)
        )
    ).all()
    by_country = (
        await session.execute(
            select(
                BestTimeUsage.country_code,
                BestTimeUsage.bucket,
                func.count(),
                func.sum(func.coalesce(BestTimeUsage.charged_credits, BestTimeUsage.reserved_credits)),
            ).group_by(BestTimeUsage.country_code, BestTimeUsage.bucket)
        )
    ).all()
    counters = (
        await session.execute(
            select(
                BestTimeCounter.operation,
                *[func.sum(getattr(BestTimeCounter, f)) for f in credits.COUNTER_FIELDS],
            ).group_by(BestTimeCounter.operation)
        )
    ).all()
    states = dict(
        (await session.execute(select(BestTimeMapping.state, func.count()).group_by(BestTimeMapping.state))).all()
    )
    alerts = (await session.scalars(select(BestTimeBudgetAlert).order_by(BestTimeBudgetAlert.id))).all()
    snap = await session.scalar(select(BestTimeBalanceSnapshot).order_by(BestTimeBalanceSnapshot.id.desc()).limit(1))
    s = get_settings()
    return {
        "budget": await credits.budget_state(session),
        "configuration": {
            "credits_reserved_per_call": {
                op: {"bucket": c.bucket, "credits": c.reserve} for op, c in credits.COSTS.items()
            },
            "unsuccessful_forecast_credits": s.besttime_cost_forecast_unsuccessful,
            "max_in_flight": s.besttime_global_max_in_flight,
            "warning_thresholds": s.besttime_budget_warning_thresholds,
            "rollover_timezone": s.besttime_budget_timezone,
        },
        # Money, for information only: no credit figure is derived from it.
        "subscription": {
            "price_minor": s.besttime_subscription_price_minor,
            "currency": s.besttime_subscription_currency,
        },
        "operations": [
            {
                "operation": o,
                "status": st,
                "outcome": oc,
                "calls": int(n),
                "credits": int(c or 0),
                "avg_ms": round(float(ms), 1) if ms is not None else None,
            }
            for o, st, oc, n, c, ms in by_op
        ],
        "countries": [
            {"country_code": cc, "bucket": b, "calls": int(n), "credits": int(c or 0)} for cc, b, n, c in by_country
        ],
        "counters": {
            row[0]: dict(zip(credits.COUNTER_FIELDS, (int(x or 0) for x in row[1:]), strict=True)) for row in counters
        },
        "mapping_states": {k: int(v) for k, v in states.items()},
        "alerts": [
            {"period": a.period, "bucket": a.bucket, "threshold": a.threshold, "used": a.used, "limit": a.limit_value}
            for a in alerts
        ],
        "last_balance": None
        if snap is None
        else {
            "credits_forecast": snap.credits_forecast,
            "credits_query": snap.credits_query,
            "taken_at": snap.taken_at.isoformat(),
        },
    }
