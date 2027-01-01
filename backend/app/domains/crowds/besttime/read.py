"""Cache-only reads of BestTime data, converted to the public crowd contract. Never calls the provider."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds.besttime.models import BestTimeMapping, BestTimeVenue
from app.domains.crowds.schemas import (
    CrowdCondition,
    TypicalDay,
    TypicalHour,
    TypicalNow,
    TypicalOpening,
    TypicalWeekResponse,
)

# Mapping state -> unavailable reason shown to clients (no data is never "quiet").
STATE_REASON = {
    "unsupported": "unsupported_venue",
    "ambiguous": "ambiguous_match",
    "temporarily_unavailable": "provider_outage",
}


# Level from BestTime busyness (% of this venue's busiest typical hour), live or typical. Venue-relative only.
LIVE_LOW_MAX = 40
LIVE_MODERATE_MAX = 75


def level_for(pct: int | None) -> str | None:
    if pct is None:
        return None
    return "low" if pct <= LIVE_LOW_MAX else "moderate" if pct <= LIVE_MODERATE_MAX else "high"


def zone(name: str | None) -> ZoneInfo | None:
    if not name:
        return None
    try:
        return ZoneInfo(name)
    except Exception:  # noqa: BLE001 - unknown timezone name
        return None


def hour_window(now: datetime, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """UTC start and end of the local clock hour containing `now`. Subtracting the elapsed part of the hour in UTC
    stays correct in the repeated hour when clocks go back."""
    local = now.astimezone(tz)
    start = now.astimezone(UTC) - timedelta(minutes=local.minute, seconds=local.second, microseconds=local.microsecond)
    return start, start + timedelta(hours=1)


@dataclass(frozen=True)
class WeekHour:
    hour_start: datetime
    hour_end: datetime
    value: int | None  # None = the typical week shows the venue closed at this hour


CLOSED = -1  # `week_hours` cell: the typical week shows the venue closed at this hour


def week_hours_from_json(week: dict[str, Any] | None) -> list[int | None] | None:
    """Python twin of the SQL function `besttime_week_hours` (migration 0016); a test keeps them identical. Used only
    for venue objects whose generated column has not been read from the database (built in memory)."""
    days = (week or {}).get("days")
    if not isinstance(days, list | tuple) or len(days) != 7:
        return None
    out: list[int | None] = []
    for day in days:
        hours = day.get("hours") if isinstance(day, dict) else None
        usable = isinstance(hours, list | tuple) and len(hours) == 24 and any(h is not None for h in hours)
        open_24h = isinstance(day, dict) and day.get("open_24h") is True
        for i in range(24):
            h = hours[i] if usable else None
            if not usable:
                out.append(None)
            elif isinstance(h, int | float) and not isinstance(h, bool):
                out.append(max(min(round(h), 32767), 0))
            elif h is None and not open_24h:
                out.append(CLOSED)
            else:
                out.append(None)
    return out


def week_hour(v: Any, now: datetime) -> WeekHour | None:
    """What the cached typical week says about the current local hour. None when unknown. Never a request.

    `v` is a BestTimeVenue or a projected row with the same attribute names. Reads the derived `week_hours` (one
    array element) instead of decoding the stored week JSON."""
    tz = zone(v.timezone)
    if v.forecast_status != "ok" or tz is None or v.week_fetched_at is None:
        return None
    if v.week_fetched_at < now - timedelta(days=get_settings().besttime_typical_stale_days):
        return None
    hours = getattr(v, "week_hours", None)
    if hours is None:
        hours = week_hours_from_json(getattr(v, "week", None))
    if not hours or len(hours) != 168:
        return None
    local = now.astimezone(tz)
    value = hours[local.weekday() * 24 + local.hour]
    if value is None:
        return None
    start, end = hour_window(now, tz)
    return WeekHour(start, end, None if value == CLOSED else value)


def _iso(v: str | None) -> datetime | None:
    return datetime.fromisoformat(v) if v else None


def live_condition(dest_id: uuid.UUID, m: Any, v: Any | None, now: datetime) -> CrowdCondition | None:
    """Contract condition from the shared cache (live reading, else typical week), or None when BestTime has
    nothing to say. A level is only set from a live reading; the typical week is reported in `typical`."""
    if m.state != "matched" or v is None:
        reason = STATE_REASON.get(m.state)
        if reason is None:
            return None
        return _unavailable(dest_id, reason)
    live: dict[str, Any] | None = None
    if v.live and v.live_valid_until is not None and v.live_valid_until > now:
        live = v.live
    if live is not None and live.get("source") == "typical_week_hours":
        # Written from the typical week, not read from the provider: never reported as a current closure.
        return _unavailable(dest_id, "typically_closed", valid_until=v.live_valid_until, retrieved_at=v.week_fetched_at)
    if live is None or not v.live_available or v.live_level is None:
        if live is not None and live.get("reason") == "closed":
            return _unavailable(dest_id, "closed", valid_until=v.live_valid_until, retrieved_at=v.live_fetched_at)
        hour = week_hour(v, now)
        if live is None and hour is not None and hour.value is None:
            return _unavailable(dest_id, "typically_closed", valid_until=hour.hour_end, retrieved_at=v.week_fetched_at)
        typical = None
        if hour is not None and hour.value:  # 0 can also mean closed: neither typical nor closed
            typical = TypicalNow(
                level=level_for(hour.value),
                relative_busyness=hour.value,
                hour_start=hour.hour_start,
                valid_until=hour.hour_end,
                retrieved_at=v.week_fetched_at,
            )
        if live is not None:
            c = _unavailable(
                dest_id, "live_unavailable", valid_until=v.live_valid_until, retrieved_at=v.live_fetched_at
            )
        elif typical is not None:
            c = _unavailable(dest_id, "no_recent_data")
        else:
            return None
        return c.model_copy(update={"typical": typical, "source": "besttime"}) if typical else c
    return CrowdCondition(
        destination_id=dest_id,
        status="estimated",
        level=v.live_level,
        basis="provider_live",
        estimated_visitors=None,
        confidence=None,
        reason=None,
        as_of=_iso(live.get("hour_start")) or v.live_fetched_at,
        valid_until=v.live_valid_until,
        source="besttime",
        relative_busyness=live.get("live_busyness"),
        retrieved_at=v.live_fetched_at,
    )


def _unavailable(
    dest_id: uuid.UUID, reason: str, valid_until: datetime | None = None, retrieved_at: datetime | None = None
) -> CrowdCondition:
    return CrowdCondition(
        destination_id=dest_id,
        status="unavailable",
        level=None,
        basis=None,
        estimated_visitors=None,
        confidence=None,
        reason=reason,
        as_of=None,
        valid_until=valid_until,
        source="besttime" if retrieved_at else None,
        retrieved_at=retrieved_at,
    )


async def cached_live(session: AsyncSession, dest_ids: list[uuid.UUID]) -> dict[uuid.UUID, CrowdCondition]:
    """Column projection, no ORM objects: only what `live_condition` reads. The typical week comes from the derived
    `week_hours`, and an expired live payload is not even transferred (both checked against the same `now`)."""
    if not dest_ids:
        return {}
    now = utcnow()
    v = BestTimeVenue
    rows = (
        await session.execute(
            select(
                BestTimeMapping.destination_id,
                BestTimeMapping.state,
                v.venue_id,
                v.timezone,
                v.forecast_status,
                v.week_fetched_at,
                v.week_hours,
                case((v.live_valid_until > now, v.live), else_=None).label("live"),
                v.live_available,
                v.live_level,
                v.live_fetched_at,
                v.live_valid_until,
            )
            .outerjoin(v, v.venue_id == BestTimeMapping.besttime_venue_id)
            .where(BestTimeMapping.destination_id.in_(dest_ids))
        )
    ).all()
    out: dict[uuid.UUID, CrowdCondition] = {}
    for r in rows:
        c = live_condition(r.destination_id, r, r if r.venue_id is not None else None, now)
        if c is not None:
            out[r.destination_id] = c
    return out


def _top(hours: list[int | None], n: int, lowest: bool) -> list[int]:
    vals = [(v, h) for h, v in enumerate(hours) if v is not None and (not lowest or v > 0)]
    vals.sort(key=lambda t: (t[0], t[1]) if lowest else (-t[0], t[1]))
    return sorted(h for _, h in vals[:n])


def typical_days(week: dict[str, Any]) -> list[TypicalDay]:
    days = []
    for d in week.get("days") or []:
        hours = list(d.get("hours") or [])
        days.append(
            TypicalDay(
                day=d["day"],
                hours=[TypicalHour(hour=h, relative_busyness=v) for h, v in enumerate(hours)],
                busy_hours=list(d.get("busy_hours") or []),
                quiet_hours=list(d.get("quiet_hours") or []),
                quietest_open_hours=_top(hours, 3, lowest=True),
                busiest_hours=_top(hours, 3, lowest=False),
                opening=[TypicalOpening(opens=o["opens"], closes=o["closes"]) for o in d.get("opening") or []],
                open_24h=bool(d.get("open_24h")),
            )
        )
    return days


def typical_response(
    dest_id: uuid.UUID, m: BestTimeMapping | None, v: BestTimeVenue | None, reason: str | None, attributions: list
) -> TypicalWeekResponse:
    s = get_settings()
    now = utcnow()
    if m is None or m.state != "matched" or v is None or not v.week:
        if reason is None and m is not None:
            reason = STATE_REASON.get(m.state)
        return TypicalWeekResponse(
            destination_id=dest_id,
            status="unavailable",
            reason=reason or "not_requested",
            timezone=v.timezone if v else None,
            retrieved_at=None,
            stale=False,
            days=[],
            today=None,
            dwell_time_minutes=None,
            attributions=[],
        )
    tz = None
    try:
        tz = ZoneInfo(v.timezone) if v.timezone else None
    except Exception:  # noqa: BLE001
        tz = None
    dwell = {k: x for k, x in (("min", v.dwell_min), ("max", v.dwell_max), ("avg", v.dwell_avg)) if x}
    return TypicalWeekResponse(
        destination_id=dest_id,
        status="available",
        reason=None,
        timezone=v.timezone,
        retrieved_at=v.week_fetched_at,
        stale=bool(v.week_fetched_at and v.week_fetched_at < now - timedelta(days=s.besttime_typical_stale_days)),
        days=typical_days(v.week),
        today=now.astimezone(tz).weekday() if tz else None,
        dwell_time_minutes=dwell or None,
        attributions=attributions,
    )
