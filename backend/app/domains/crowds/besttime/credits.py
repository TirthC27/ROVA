"""Central BestTime credit ledger and hard budget (PostgreSQL; safe across processes).

Every billable call goes through `reserve()` first:

1. One transaction takes `pg_advisory_xact_lock(LOCK_KEY)`, so reservations from every API and worker process are
   serialized (they are rare: only cache misses reach this point).
2. It sums today's and this month's usage per bucket: completed rows count their charged credits; open and unknown
   rows count their reservation (conservative).
3. If it is not known what an earlier paid call for the same venue cost it raises `Unresolved` (see `held()`).
4. If the reservation would exceed any daily / monthly / combined limit it raises `BudgetExceeded` and nothing is
   sent upstream. Otherwise it inserts a `reserved` row and commits before the HTTP call starts.

After the call, and once the paid result is stored, `complete()` records the estimated charge, outcome, status and
duration. A call whose charge is undetermined (timeout or transport error after sending, cancellation, unexpected
exception) is recorded as `unknown`, and a reservation left open (crash, failed database write) is closed as `unknown`
by `expire_stale()`. Both keep counting their reserved credits, and both block further paid calls for that venue until
a person reconciles them (`resolve()`, scripts/besttime_reconcile.py).

Costs are configuration (`ROVA_BESTTIME_COST_*`). The defaults follow the documentation (2026-12-25) and
measurements: new forecast by name/address 2 credits on success, 1 when BestTime cannot forecast (charged; server
errors are not), live 1, query 1. Forecast by venue id: the pricing page says 1, the founder rule is to reserve 2 until
billing confirms it. Live and forecasts draw from the forecast bucket, queries from the query bucket (measured:
4 forecasts + 2 live calls = 9 forecast credits; 1 week query = 1 query credit).

Limits have no default: until every limit a pool needs is set, and while `ROVA_BESTTIME_PAID_CALLS_SUSPENDED` is on,
nothing is reserved. Days and months roll over in `ROVA_BESTTIME_BUDGET_TIMEZONE`.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds.besttime.models import (
    BestTimeBalanceSnapshot,
    BestTimeBudgetAlert,
    BestTimeCounter,
    BestTimeInflight,
    BestTimeUsage,
)
from app.domains.crowds.besttime.types import Bucket, Operation

log = logging.getLogger("rova.besttime.credits")

LOCK_KEY = 7_201_126_001  # arbitrary constant, unique to the BestTime ledger
STALE_RESERVATION = timedelta(minutes=10)


@dataclass(frozen=True)
class Cost:
    bucket: Bucket
    reserve: int  # credits reserved before the call (the maximum the call can cost)


_BUCKETS: dict[Operation, Bucket] = {
    "forecast_new": "forecast",
    "forecast_refresh": "forecast",
    "live": "forecast",
    "query_week": "query",
}


def cost(op: Operation) -> Cost:
    """The pool an operation draws from and the credits reserved for it (`besttime_cost_<operation>`)."""
    return Cost(_BUCKETS[op], getattr(get_settings(), f"besttime_cost_{op}"))


class _Costs(Mapping[Operation, Cost]):
    """`cost()` as a read-only mapping over the current configuration."""

    def __getitem__(self, op: Operation) -> Cost:
        return cost(op)

    def __iter__(self) -> Iterator[Operation]:
        return iter(_BUCKETS)

    def __len__(self) -> int:
        return len(_BUCKETS)


COSTS: Mapping[Operation, Cost] = _Costs()


def charge_for(op: Operation, outcome: str, charged: bool | None) -> int:
    """Estimated credits for a finished call.

    `charged`: False = certainly free (not sent, 401/403, 429, 5xx), None = unknown (timeout after send: count the
    full reservation), True/ok = billed. An unsuccessful forecast (BestTime found nothing usable) costs
    `besttime_cost_forecast_unsuccessful`.
    """
    if charged is False:
        return 0
    if op in ("forecast_new", "forecast_refresh") and outcome != "ok" and charged is True:
        return get_settings().besttime_cost_forecast_unsuccessful
    return cost(op).reserve


class BudgetExceeded(Exception):
    def __init__(self, scope: str, used: int, limit: int) -> None:
        super().__init__(f"BestTime budget reached: {scope} {used}/{limit}")
        self.scope = scope
        self.used = used
        self.limit = limit


class Unresolved(Exception):
    """An earlier paid call for this venue may have been charged and is not reconciled. Nothing was sent."""


class ProviderBusy(Exception):
    """The global number of provider calls in flight (all API processes) is at its limit. Nothing was reserved."""

    def __init__(self, in_flight: int) -> None:
        super().__init__(f"{in_flight} provider calls in flight")
        self.in_flight = in_flight


_EXPIRED = "reservation_expired"
# `reserved`: no recorded outcome. `unknown`: finished or expired without knowing whether it was charged.
_OPEN = BestTimeUsage.status.in_(("reserved", "unknown"))
# Single-flight key prefix of each operation and the usage column it is followed by (service.py).
_FLIGHT = {
    "forecast_new": ("match", "destination_id"),
    "forecast_refresh": ("week", "provider_venue_id"),
    "live": ("live", "provider_venue_id"),
}


async def held(
    session: AsyncSession, op: Operation, *, destination_id: uuid.UUID | None, provider_venue_id: str | None
) -> bool:
    """True when `op` must not be paid for because an earlier call for this venue is unresolved.

    An open row of the same operation and an `unknown` row of any operation always hold. A `reserved` row of another
    operation holds unless that operation is running right now (its single-flight marker is live). Read from the
    ledger, so it survives restarts."""
    same = []
    if destination_id is not None:
        same.append(BestTimeUsage.destination_id == destination_id)
    if provider_venue_id is not None:
        same.append(BestTimeUsage.provider_venue_id == provider_venue_id)
    if not same:
        return False
    rows = (await session.scalars(select(BestTimeUsage).where(_OPEN, or_(*same)))).all()
    if any(r.operation == op or r.status == "unknown" for r in rows):
        return True
    if not rows:
        return False

    def key(r: BestTimeUsage) -> str | None:
        flight = _FLIGHT.get(r.operation)
        return f"{flight[0]}:{getattr(r, flight[1])}" if flight else None

    now = utcnow()
    keys = {k for r in rows if (k := key(r)) is not None}
    live = dict(
        (
            await session.execute(
                select(BestTimeInflight.key, BestTimeInflight.expires_at).where(
                    BestTimeInflight.key.in_(keys), BestTimeInflight.expires_at > now
                )
            )
        ).all()
    )
    ttl = timedelta(seconds=flight_ttl_seconds())
    for r in rows:
        expires = live.get(key(r) or "")
        # The row belongs to the call in flight only if it was reserved after that marker was taken. A stale row
        # (crashed process, failed completion write) under a marker that a later request took still holds.
        if expires is None or r.created_at < expires - ttl - _CLOCK_SKEW:
            return True
    return False


_CLOCK_SKEW = timedelta(seconds=2)  # marker times come from the API host, created_at from the database


def flight_ttl_seconds() -> float:
    """Lifetime of a provider single-flight marker: longer than any call, which its own timeout bounds."""
    return get_settings().besttime_timeout_seconds * 2 + 5


async def held_count(session: AsyncSession, now: datetime | None = None) -> int:
    """Calls whose charge is undetermined and no longer in flight: each one holds its venue until reconciled."""
    now = now or utcnow()
    cutoff = now - timedelta(seconds=flight_ttl_seconds())
    stuck = (BestTimeUsage.status == "unknown") | (
        (BestTimeUsage.status == "reserved") & (BestTimeUsage.created_at < cutoff)
    )
    return int(await session.scalar(select(func.count()).where(stuck)) or 0)


async def held_summary(session: AsyncSession, now: datetime | None = None) -> dict:
    """Operator view of calls whose charge is undetermined and no longer in flight (each holds its venue): count,
    oldest age, credits at stake (reserved, still counted against every budget), per operation, and the rows."""
    now = now or utcnow()
    cutoff = now - timedelta(seconds=flight_ttl_seconds())
    stuck = (BestTimeUsage.status == "unknown") | (
        (BestTimeUsage.status == "reserved") & (BestTimeUsage.created_at < cutoff)
    )
    rows = (await session.scalars(select(BestTimeUsage).where(stuck).order_by(BestTimeUsage.id))).all()
    by_op: dict[str, int] = {}
    for r in rows:
        by_op[r.operation] = by_op.get(r.operation, 0) + 1
    return {
        "held": len(rows),
        "oldest_age_seconds": round((now - rows[0].created_at).total_seconds()) if rows else None,
        "credits_at_stake": sum(r.reserved_credits for r in rows),
        "by_operation": by_op,
        "rows": [
            {
                "id": r.id,
                "operation": r.operation,
                "status": r.status,
                "reason": r.failure_reason,
                "reserved_credits": r.reserved_credits,
                "created_at": r.created_at.isoformat(),
                "age_seconds": round((now - r.created_at).total_seconds()),
                "destination_id": str(r.destination_id) if r.destination_id else None,
                "provider_venue_id": r.provider_venue_id,
            }
            for r in rows
        ],
    }


async def unresolved(session: AsyncSession) -> list[BestTimeUsage]:
    """Every call whose charge is not known, oldest first (includes calls still in flight)."""
    return list((await session.scalars(select(BestTimeUsage).where(_OPEN).order_by(BestTimeUsage.id))).all())


async def resolve(session: AsyncSession, usage_id: int, charged_credits: int, now: datetime | None = None) -> bool:
    """Record what an unresolved call really cost, after checking the provider balance. This releases the venue.

    False (nothing changed) when the row is not unresolved, is young enough to still be in flight, or the credits
    are outside 0..reserved."""
    now = now or utcnow()
    res = await session.execute(
        update(BestTimeUsage)
        .where(
            BestTimeUsage.id == usage_id,
            _OPEN,
            BestTimeUsage.created_at < now - STALE_RESERVATION,
            BestTimeUsage.reserved_credits >= charged_credits,
            charged_credits >= 0,
        )
        .values(
            status="completed" if charged_credits else "failed",
            charged_credits=charged_credits,
            confirmed_credits=charged_credits,
            outcome="reconciled",
            failure_reason=None,
            completed_at=now,
        )
    )
    await session.commit()
    return bool(res.rowcount)


def _day_start(now: datetime) -> datetime:
    """Midnight of `now`'s day in the budget time zone."""
    local = now.astimezone(ZoneInfo(get_settings().besttime_budget_timezone))
    return local.replace(hour=0, minute=0, second=0, microsecond=0, fold=0)


def _month_start(now: datetime) -> datetime:
    return _day_start(now).replace(day=1)


_COUNTED = func.coalesce(BestTimeUsage.charged_credits, BestTimeUsage.reserved_credits)


def configured_limits() -> dict[str, dict[str, int | None]]:
    """Limits as configured. None = no launch budget set for it."""
    s = get_settings()
    return {
        "day": {"forecast": s.besttime_forecast_daily_limit, "query": s.besttime_query_daily_limit},
        "month": {
            "forecast": s.besttime_forecast_monthly_limit,
            "query": s.besttime_query_monthly_limit,
            "total": s.besttime_total_monthly_limit,
        },
    }


def limits() -> dict[str, dict[str, int]]:
    """Effective limits. An unset limit counts as 0, so the pool is blocked."""
    return {
        scope: {bucket: 0 if v is None else v for bucket, v in buckets.items()}
        for scope, buckets in configured_limits().items()
    }


def paid_calls_allowed(bucket: Bucket = "forecast") -> str | None:
    """Why no paid call of this pool may be made at all: `suspended` (emergency stop) or `budget_not_configured`.
    None when allowed; the limits themselves are then checked by `reserve()`."""
    if get_settings().besttime_paid_calls_suspended:
        return "suspended"
    lim = configured_limits()
    if None in (lim["day"][bucket], lim["month"][bucket], lim["month"]["total"]):
        return "budget_not_configured"
    return None


async def budget_state(session: AsyncSession, now: datetime | None = None) -> dict[str, Any]:
    """Used and limit per period and pool (`limit` None = not configured), plus the budget switches."""
    now = now or utcnow()
    day = {"forecast": 0, "query": 0}
    month = dict(day)
    # One statement for both periods (today is always inside the month), so both sums read the same snapshot.
    rows = (
        await session.execute(
            select(
                BestTimeUsage.bucket,
                func.sum(_COUNTED).filter(BestTimeUsage.created_at >= _day_start(now)),
                func.sum(_COUNTED),
            )
            .where(BestTimeUsage.created_at >= _month_start(now))
            .group_by(BestTimeUsage.bucket)
        )
    ).all()
    for bucket, today, this_month in rows:
        day[bucket], month[bucket] = int(today or 0), int(this_month or 0)
    s = get_settings()
    lim = configured_limits()
    month_total = month["forecast"] + month["query"]
    return {
        "day": {b: {"used": day[b], "limit": lim["day"][b]} for b in ("forecast", "query")},
        "month": {
            **{b: {"used": month[b], "limit": lim["month"][b]} for b in ("forecast", "query")},
            "total": {"used": month_total, "limit": lim["month"]["total"]},
        },
        "configured": all(v is not None for buckets in lim.values() for v in buckets.values()),
        "suspended": s.besttime_paid_calls_suspended,
        "timezone": s.besttime_budget_timezone,
    }


async def _alerts(session: AsyncSession, state: dict, now: datetime) -> None:
    today = _day_start(now).date()
    periods = {"day": f"day:{today.isoformat()}", "month": f"month:{today.strftime('%Y-%m')}"}
    for scope in ("day", "month"):
        for bucket, v in state[scope].items():
            if v["limit"] is None or v["limit"] <= 0:
                continue
            pct = 100 * v["used"] / v["limit"]
            for t in get_settings().besttime_budget_warning_thresholds:
                if pct < t:
                    break
                res = await session.execute(
                    insert(BestTimeBudgetAlert)
                    .values(period=periods[scope], bucket=bucket, threshold=t, used=v["used"], limit_value=v["limit"])
                    .on_conflict_do_nothing(constraint="uq_besttime_alert")
                    .returning(BestTimeBudgetAlert.id)
                )
                if res.scalar_one_or_none() is not None:
                    log.warning(
                        "besttime_budget_alert",
                        extra={"period": periods[scope], "bucket": bucket, "threshold": t, "used": v["used"]},
                    )


async def reserve(
    session: AsyncSession,
    op: Operation,
    *,
    trigger: str,
    destination_id: uuid.UUID | None = None,
    provider_venue_id: str | None = None,
    country_code: str | None = None,
) -> int:
    """Atomically check the venue hold and every limit, then insert a reservation. Commits. Returns the usage row id."""
    price = cost(op)
    if reason := paid_calls_allowed(price.bucket):
        await count(session, op, "blocked_budget")
        raise BudgetExceeded(reason, 0, 0)
    now = utcnow()
    await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": LOCK_KEY})
    if await held(session, op, destination_id=destination_id, provider_venue_id=provider_venue_id):
        await session.commit()
        await count(session, op, "blocked_cooldown")
        raise Unresolved(op)
    state = await budget_state(session, now)
    day = state["day"][price.bucket]
    month = state["month"][price.bucket]
    protected = get_settings().besttime_quiet_nearby_protected_share
    if protected and price.bucket == "forecast" and trigger != "quiet_nearby":
        # Other triggers stop at the unprotected part of the day and month; Quiet Nearby keeps the full caps.
        day = {**day, "limit": int(day["limit"] * (1 - protected))}
        month = {**month, "limit": int(month["limit"] * (1 - protected))}
    checks = [
        (f"day.{price.bucket}", day),
        (f"month.{price.bucket}", month),
        ("month.total", state["month"]["total"]),
    ]
    for scope, v in checks:
        if v["used"] + price.reserve > v["limit"]:
            await session.commit()  # read-only so far; ends the transaction and releases the lock
            await count(session, op, "blocked_budget")
            raise BudgetExceeded(scope, v["used"], v["limit"])
    in_flight = await session.scalar(
        select(func.count()).where(
            BestTimeUsage.status == "reserved",
            BestTimeUsage.created_at > now - timedelta(seconds=flight_ttl_seconds()),
        )
    )
    if (in_flight or 0) >= get_settings().besttime_global_max_in_flight:
        await session.commit()  # releases the lock; nothing reserved, nothing sent
        raise ProviderBusy(int(in_flight or 0))
    row_id = (
        await session.execute(
            insert(BestTimeUsage)
            .values(
                operation=op,
                bucket=price.bucket,
                trigger=trigger[:24],
                destination_id=destination_id,
                provider_venue_id=provider_venue_id,
                country_code=country_code,
                status="reserved",
                reserved_credits=price.reserve,
                created_at=now,  # application clock (UTC), so budget windows follow the same time source as the check
            )
            .returning(BestTimeUsage.id)
        )
    ).scalar_one()
    for _, v in checks:
        v["used"] += price.reserve
    await _alerts(session, state, now)
    await session.commit()
    return int(row_id)


async def complete(
    session: AsyncSession,
    usage_id: int,
    *,
    op: Operation,
    outcome: str,
    charged: bool | None,
    http_status: int | None,
    duration_ms: int | None,
    failure_reason: str | None = None,
    provider_venue_id: str | None = None,
) -> int:
    credits = charge_for(op, outcome, charged)
    if charged is False:
        status = "failed"
    elif charged is None and outcome != "ok":
        status = "unknown"
    else:
        status = "completed"
    values: dict = {
        "status": status,
        "charged_credits": credits,
        "outcome": outcome[:32],
        "http_status": http_status,
        "duration_ms": duration_ms,
        "failure_reason": (failure_reason or None) and failure_reason[:200],
        "completed_at": utcnow(),
    }
    if provider_venue_id:
        values["provider_venue_id"] = provider_venue_id
    await session.execute(update(BestTimeUsage).where(BestTimeUsage.id == usage_id).values(**values))
    await session.commit()
    return credits


async def expire_stale(session: AsyncSession, now: datetime | None = None) -> int:
    """Close reservations older than STALE_RESERVATION as `unknown` (they keep counting the reserved credits)."""
    now = now or utcnow()
    res = await session.execute(
        update(BestTimeUsage)
        .where(BestTimeUsage.status == "reserved", BestTimeUsage.created_at < now - STALE_RESERVATION)
        .values(
            status="unknown",
            charged_credits=BestTimeUsage.reserved_credits,
            failure_reason=_EXPIRED,
            completed_at=now,
        )
    )
    await session.commit()
    return res.rowcount or 0


COUNTER_FIELDS = ("cache_hits", "cache_misses", "deduplicated", "blocked_budget", "blocked_cooldown", "blocked_circuit")


async def count(session: AsyncSession, op: str, field: str, n: int = 1) -> None:
    """Increment a daily counter (own short transaction; never fails the request)."""
    assert field in COUNTER_FIELDS
    try:
        col = getattr(BestTimeCounter, field)
        await session.execute(
            insert(BestTimeCounter)
            .values(day=utcnow().date(), operation=op, **{field: n})
            .on_conflict_do_update(index_elements=["day", "operation"], set_={field: col + n})
        )
        await session.commit()
    except Exception:  # noqa: BLE001 - metrics must not break serving
        await session.rollback()
        log.exception("besttime_counter_failed")


async def record_balance(session: AsyncSession, credits_forecast: int | None, credits_query: int | None) -> dict:
    """Store a provider balance snapshot next to ROVA's ledger totals (reconciliation)."""
    totals = dict(
        (
            await session.execute(
                select(BestTimeUsage.bucket, func.sum(func.coalesce(BestTimeUsage.charged_credits, 0))).group_by(
                    BestTimeUsage.bucket
                )
            )
        ).all()
    )
    snap = BestTimeBalanceSnapshot(
        credits_forecast=credits_forecast,
        credits_query=credits_query,
        ledger_forecast=int(totals.get("forecast") or 0),
        ledger_query=int(totals.get("query") or 0),
    )
    session.add(snap)
    await session.commit()
    first = await session.scalar(select(BestTimeBalanceSnapshot).order_by(BestTimeBalanceSnapshot.id).limit(1))
    out = {"credits_forecast": credits_forecast, "credits_query": credits_query, "ledger": totals}
    if first is not None and first.id != snap.id and None not in (first.credits_forecast, credits_forecast):
        out["provider_delta_since_first"] = {
            "forecast": (first.credits_forecast or 0) - (credits_forecast or 0),
            "query": (first.credits_query or 0) - (credits_query or 0),
        }
        out["ledger_delta_since_first"] = {
            "forecast": snap.ledger_forecast - first.ledger_forecast,
            "query": snap.ledger_query - first.ledger_query,
        }
    return out
