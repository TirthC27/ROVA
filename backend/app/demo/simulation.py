"""Deterministic synthetic crowd activity for the demo environment.

The simulation produces *contributor observations* and *aggregate history*. The real crowd engine then does
everything else (k-anonymity, relative levels, conditions, alerts, prediction training/validation), so demo
behaviour exercises production code. Published conditions are labelled `basis = simulated` in demo mode.
"""

from __future__ import annotations

import hashlib
import math
import random
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds.engine import level_from_percentile, window_floor
from app.domains.crowds.models import CrowdAggregate, CrowdObservation

IST = ZoneInfo("Asia/Kolkata")
PEAKS = {  # local hours with relative weights
    "beach": {7: 0.3, 9: 0.4, 11: 0.6, 13: 0.5, 15: 0.8, 16: 1.0, 17: 1.0, 18: 0.9, 19: 0.5, 20: 0.3},
    "fort": {9: 0.4, 10: 0.8, 11: 1.0, 12: 0.9, 13: 0.6, 14: 0.5, 15: 0.7, 16: 0.9, 17: 0.8, 18: 0.4},
    "religious_site": {6: 0.5, 7: 0.9, 8: 1.0, 9: 0.7, 11: 0.4, 17: 0.6, 18: 0.9, 19: 0.7},
    "waterfall": {9: 0.3, 10: 0.6, 11: 0.9, 12: 1.0, 13: 1.0, 14: 0.8, 15: 0.6, 16: 0.3},
    "default": {9: 0.4, 10: 0.6, 11: 0.8, 12: 0.8, 13: 0.7, 14: 0.7, 15: 0.8, 16: 0.9, 17: 0.7, 18: 0.4},
}


def _curve(category: str, hour: int) -> float:
    peaks = PEAKS.get(category, PEAKS["default"])
    return max((w * math.exp(-((hour - h) ** 2) / 2.0) for h, w in peaks.items()), default=0.0)


def simulated_count(dest_id: uuid.UUID, category: str, popularity: float, t: datetime) -> int:
    lt = t.astimezone(IST)
    rng = random.Random(hashlib.sha256(f"{dest_id}:{t.isoformat()}".encode()).digest())
    weekend = 1.5 if lt.weekday() >= 5 else 1.0
    # 0.12 floor = some round-the-clock activity, so popular places stay visible ("low") at night while
    # quieter places drop below k and are honestly unavailable.
    base = popularity * 60 * (0.12 + _curve(category, lt.hour)) * weekend
    return max(0, int(round(base * rng.uniform(0.75, 1.25))))


async def seed_history(session: AsyncSession, profiles: dict[uuid.UUID, tuple[str, float]], weeks: int = 10) -> int:
    """Hourly aggregate history for the past `weeks` (levels relative to each place's own series)."""
    k = get_settings().crowd_min_cohort
    end = window_floor(utcnow(), 60) - timedelta(hours=1)
    hours = [end - timedelta(hours=i) for i in range(weeks * 7 * 24)]
    rows = []
    for dest_id, (cat, pop) in profiles.items():
        counts = [simulated_count(dest_id, cat, pop, t) for t in hours]
        visible = sorted(c for c in counts if c >= k) or [k]
        n = len(visible)
        for t, c in zip(hours, counts, strict=True):
            level = None
            if c >= k:
                # percentile rank within this destination's own history (same rule as the live engine)
                lo, hi = 0, n
                while lo < hi:
                    mid = (lo + hi) // 2
                    if visible[mid] <= c:
                        lo = mid + 1
                    else:
                        hi = mid
                level = level_from_percentile(lo / n)
            rows.append(
                {
                    "destination_id": dest_id,
                    "window_start": t,
                    "window_minutes": 15,
                    "contributor_count": c if c >= k else None,
                    "suppressed": c < k,
                    "level": level,
                }
            )
    for i in range(0, len(rows), 5000):
        await session.execute(insert(CrowdAggregate), rows[i : i + 5000])
    return len(rows)


async def tick(session: AsyncSession, now: datetime | None = None) -> int:
    """Insert synthetic contributor observations for the current and two previous 15-min windows."""
    from app.domains.discovery.models import Destination

    now = now or utcnow()
    wm = get_settings().crowd_window_minutes
    since = now - timedelta(days=7)
    sims = (
        await session.execute(
            select(Destination.id, Destination.name, Destination.category, func.max(CrowdAggregate.contributor_count))
            .join(CrowdAggregate, CrowdAggregate.destination_id == Destination.id)
            .where(CrowdAggregate.window_start > since)
            .group_by(Destination.id, Destination.name, Destination.category)
        )
    ).all()
    inserted = 0
    # Stagger South Goa activity so the nearby beaches do not all peak together.
    # Only observations are seeded. The normal privacy and ranking rules compute the levels.
    activity = {
        "Butterfly Beach": 44,
        "Agonda Beach": 38,
        "Cola Beach": 16,
        "Cabo de Rama": 14,
        "Palolem Beach": 85,
        "Patnem Beach": 12,
        "Rajbag Beach": 12,
    }
    for dest_id, name, cat, peak in sims:
        popularity = min(1.5, max(0.1, (peak or 10) / 90))
        for back in range(3):
            ws = window_floor(now, wm) - timedelta(minutes=wm * back)
            n = simulated_count(dest_id, cat, popularity, ws)
            if name in activity:
                n = round(activity[name] * (0.94 + 0.12 * _curve(cat, ws.astimezone(IST).hour)))
            if n == 0:
                continue
            values = [
                {
                    "destination_id": dest_id,
                    "window_start": ws,
                    "accuracy_m": 20,
                    "contributor_hash": hashlib.sha256(f"demo:{dest_id}:{ws.isoformat()}:{i}".encode()).digest(),
                }
                for i in range(n)
            ]
            res = await session.execute(
                pg_insert(CrowdObservation).values(values).on_conflict_do_nothing(constraint="uq_obs_dedupe")
            )
            inserted += res.rowcount or 0
    return inserted
