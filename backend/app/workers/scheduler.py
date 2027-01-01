"""Periodic job schedule. Each period gets a dedupe key, so many workers can run the scheduler safely."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import jobs
from app.core.db import utcnow

# kind -> period
SCHEDULE: dict[str, timedelta] = {
    "crowd_aggregate": timedelta(minutes=5),
    "crowd_alerts": timedelta(minutes=5),
    "crowd_purge": timedelta(hours=1),
    "crowd_train": timedelta(days=1),
    "billing_reconcile": timedelta(hours=6),
    "entitlement_expire": timedelta(minutes=30),
    "creator_rewards": timedelta(hours=6),
    "housekeeping": timedelta(hours=1),
    "account_cleanup": timedelta(minutes=15),
    "besttime_housekeeping": timedelta(hours=1),
    "besttime_proactive_live": timedelta(minutes=30),  # no-op unless ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED
}


def period_key(kind: str, now: datetime, period: timedelta) -> str:
    bucket = int(now.timestamp() // period.total_seconds())
    return f"sched:{kind}:{bucket}"


async def schedule_due(session: AsyncSession, now: datetime | None = None) -> None:
    from app.core.config import get_settings

    now = now or utcnow()
    schedule = dict(SCHEDULE)
    if get_settings().is_demo:
        schedule["demo_crowd_tick"] = timedelta(minutes=5)
    for kind, period in schedule.items():
        await jobs.enqueue(session, kind, {}, dedupe_key=period_key(kind, now, period), max_attempts=3)
