"""BestTime orchestration: demand gate -> mapping -> shared cache -> single-flight -> budget -> provider -> cache.

Paid calls happen only in `ensure_fresh()`, which the API calls only for explicit, single-venue user demand
(crowd sheet opened, typical week opened, a bounded Quiet Nearby enrichment) and the coverage script calls with
trigger `coverage_test`. Lists, map viewports, search, imports and migrations only ever read the cache
(`cached_live()` / `cached_week()`), so they can never spend credits.

Shared cache: PostgreSQL `besttime_venues` (one row per BestTime venue, shared by every user and process).
Single-flight: an in-process future per key plus a `besttime_inflight` row with an expiry, so concurrent requests
for the same venue and operation in any number of processes cause at most one upstream call; the others wait for
the cache to be filled. Circuit breaker and concurrency limit are per process (bounded and simple on purpose).
"""

from __future__ import annotations

import asyncio
import logging
import math
import os
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.core import metrics
from app.core.config import get_settings
from app.core.db import get_sessionmaker, utcnow
from app.core.errors import ApiError
from app.core.geo import lat_expr, lon_expr
from app.core.ratelimit import Limit, enforce_persistent
from app.domains.crowds.besttime import credits, matching
from app.domains.crowds.besttime.models import (
    BestTimeDemand,
    BestTimeInflight,
    BestTimeMapping,
    BestTimeUsage,
    BestTimeVenue,
)
from app.domains.crowds.besttime.read import cached_live, level_for, week_hour
from app.domains.crowds.besttime.types import (
    BestTimeError,
    ForecastQuery,
    ForecastResult,
    LiveReading,
    MatchDecision,
    ProviderVenue,
    RovaVenue,
    WeekProfile,
)
from app.domains.discovery import publication
from app.domains.discovery.models import Destination

log = logging.getLogger("rova.besttime")

SOURCE = {
    "key": "besttime",
    "name": "BestTime.app",
    "kind": "crowd",
    "license_name": "BestTime.app API terms (display in app only; no redistribution)",
    "license_url": "https://besttime.app/terms",
    "attribution_text": "Foot traffic data: BestTime.app (relative busyness, not visitor counts)",
    "terms_url": "https://besttime.app/terms",
}
# Founder cap: credits one Quiet Nearby request may reserve (origin plus alternatives). Deliberately not a setting.
QUIET_NEARBY_CREDIT_CAP = 12


# --- Client hook (tests and scripts replace it; release code builds it from settings) --------------------------

_client: Any = None


def set_client(client: Any) -> None:
    """Test/script hook: install a BestTimeClient-compatible object (None = rebuild from settings)."""
    global _client
    _client = client


def configured() -> bool:
    s = get_settings()
    return bool(
        s.besttime_enabled
        and s.besttime_api_key_private.get_secret_value()
        and s.besttime_api_key_public.get_secret_value()
    )


def get_client() -> Any:
    global _client
    if _client is None:
        from app.domains.crowds.besttime.client import BestTimeClient

        s = get_settings()
        _client = BestTimeClient(
            private_key=s.besttime_api_key_private.get_secret_value(),
            public_key=s.besttime_api_key_public.get_secret_value(),
            base_url=s.besttime_base_url,
            timeout_s=s.besttime_timeout_seconds,
        )
    return _client


# --- Circuit breaker (per process, plus a shared check from the ledger) ---------------------------------------------


class Circuit:
    def __init__(self) -> None:
        self.failures = 0
        self.open_until = 0.0

    def allow(self) -> bool:
        return time.monotonic() >= self.open_until

    def success(self) -> None:
        self.failures = 0

    def failure(self, err: BestTimeError) -> None:
        s = get_settings()
        self.failures += 1
        if err.kind in ("auth", "rate_limited", "not_configured"):
            hold = err.retry_after_s or s.besttime_circuit_open_seconds
            self.open_until = time.monotonic() + min(max(hold, 10), 3600)
        elif self.failures >= s.besttime_circuit_failure_threshold:
            self.open_until = time.monotonic() + s.besttime_circuit_open_seconds

    def reset(self) -> None:
        self.failures = 0
        self.open_until = 0.0


circuit = Circuit()

# Outcomes that open the circuit (Circuit.failure is not called for bad_request).
_TRIPPING = ("error_server", "error_timeout", "error_network", "error_malformed", "error_rate_limited", "error_auth")


async def _shared_circuit_open(session: AsyncSession) -> bool:
    """Circuit state shared by every API process, read from the ledger: open when the last `threshold` completed calls
    of any process, all within the open window, failed in a way that trips the circuit. One indexed read per paid call
    (rare path); a positive answer also opens this process's circuit, so it is not re-read for the window."""
    s = get_settings()
    since = utcnow() - timedelta(seconds=s.besttime_circuit_open_seconds)
    outcomes = (
        await session.scalars(
            select(BestTimeUsage.outcome)
            .where(BestTimeUsage.created_at >= since, BestTimeUsage.status != "reserved")
            .order_by(BestTimeUsage.id.desc())
            .limit(s.besttime_circuit_failure_threshold)
        )
    ).all()
    if len(outcomes) < s.besttime_circuit_failure_threshold or not all(o in _TRIPPING for o in outcomes):
        return False
    circuit.open_until = time.monotonic() + s.besttime_circuit_open_seconds
    return True


_sem: asyncio.Semaphore | None = None
_local: dict[str, asyncio.Future] = {}
_OWNER = f"{os.getpid()}-{uuid.uuid4().hex[:8]}"


def _semaphore() -> asyncio.Semaphore:
    global _sem
    if _sem is None:
        _sem = asyncio.Semaphore(get_settings().besttime_max_concurrency)
    return _sem


def reset_state() -> None:
    """Test hook: forget per-process state."""
    global _sem
    circuit.reset()
    _local.clear()
    _sem = None


# --- Results -------------------------------------------------------------------------------------------------------


@dataclass
class Outcome:
    """What ensure_fresh did. `reason` explains a missing live/week result in API terms."""

    mapping_state: str
    venue_id: str | None = None
    live_reason: str | None = None
    week_reason: str | None = None
    calls: list[str] = field(default_factory=list)  # upstream operations performed by *this* request
    deduplicated: list[str] = field(default_factory=list)
    backoff: bool = False  # no call because a recent one for this venue failed (internal, never serialized)
    failed: bool = False  # this request's own provider call failed (internal, never serialized)


@dataclass
class CreditBudget:
    """Credits one request may still reserve. Reservations are never returned, so failed calls count."""

    limit: int
    spent: int = 0


Points = dict[uuid.UUID, tuple[float, float]]


@dataclass(frozen=True)
class Demand:
    trigger: str  # destination_view | typical_week | quiet_nearby | coverage_test
    user_id: uuid.UUID | None = None
    ip: str | None = None
    want_live: bool = True
    want_week: bool = False
    enforce_abuse_limits: bool = True
    budget: CreditBudget | None = None  # only safe while the request's calls are sequential
    # (lat, lon) by destination id, already read by this request: saves one query per destination it names.
    points: Points = field(default_factory=dict, compare=False)
    deadline: float | None = None  # `time.monotonic()` value after which no further provider call starts

    def expired(self) -> bool:
        return self.deadline is not None and time.monotonic() >= self.deadline


class DeadlineReached(Exception):
    """The request's time budget ran out before the call: nothing was reserved or sent."""


@asynccontextmanager
async def _provider_slot(session: AsyncSession, deadline: float | None) -> AsyncIterator[None]:
    """One of the per-process upstream slots. Waits without holding a database connection, never past `deadline`."""
    await _end_tx(session)
    sem = _semaphore()
    wait = None if deadline is None else max(deadline - time.monotonic(), 0)
    try:
        async with asyncio.timeout(wait):
            await sem.acquire()
    except TimeoutError:
        raise DeadlineReached from None
    try:
        if deadline is not None and time.monotonic() >= deadline:
            raise DeadlineReached
        yield
    finally:
        sem.release()


# --- Helpers ---------------------------------------------------------------------------------------------------------


def _country_name(code: str) -> str:
    try:
        from app.domains.discovery.venues.config import registry

        return registry().countries[code].name
    except Exception:  # noqa: BLE001 - unknown country: use the code (never invent a name)
        return code


async def rova_venue(session: AsyncSession, dest: Destination, points: Points | None = None) -> RovaVenue:
    point = (points or {}).get(dest.id)
    if point is None:
        point = (
            await session.execute(
                select(lat_expr(Destination.location), lon_expr(Destination.location)).where(Destination.id == dest.id)
            )
        ).one()
    return _rova_venue(dest, *point)


def _rova_venue(dest: Destination, lat: float, lon: float) -> RovaVenue:
    return RovaVenue(
        destination_id=str(dest.id),
        name=dest.name,
        category=dest.category,
        lat=float(lat),
        lon=float(lon),
        country_code=dest.country_code,
        country_name=_country_name(dest.country_code),
        alt_names=tuple(dest.alt_names or ()),
        localized_names=dict(dest.localized_names or {}),
        subcategory=dest.subcategory,
        admin_region=dest.admin_region,
        locality=dest.locality,
        has_boundary=dest.boundary_type != "none",
        boundary_area_m2=dest.boundary_area_m2,
    )


def week_to_json(week: WeekProfile) -> dict[str, Any]:
    return asdict(week)


def _end_of_hour(now: datetime) -> datetime:
    return now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)


async def _attribution_source(session: AsyncSession) -> Any:
    from app.core import refcache
    from app.core.models import DataSource

    src = await refcache.cache.source_by_key(session, SOURCE["key"])
    if src is not None:
        return src
    # First use on this database: create the row and read it back on this session. The cache may still hold a
    # snapshot taken by a concurrent request before the row existed, so it is not consulted here.
    query = select(DataSource).where(DataSource.key == SOURCE["key"])
    src = await session.scalar(query)
    if src is None:
        await session.execute(insert(DataSource).values(**SOURCE).on_conflict_do_nothing(index_elements=["key"]))
        src = await session.scalar(query)
    refcache.cache.invalidate()
    return src


async def attribution(session: AsyncSession) -> Any:
    from app.domains.discovery.service import attribution as to_attr

    src = await _attribution_source(session)
    return to_attr(src)


# --- Cache reads (never call the provider) ---------------------------------------------------------------------------


async def mappings_for(session: AsyncSession, dest_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[Any, Any]]:
    if not dest_ids:
        return {}
    rows = (
        await session.execute(
            select(BestTimeMapping, BestTimeVenue)
            .outerjoin(BestTimeVenue, BestTimeVenue.venue_id == BestTimeMapping.besttime_venue_id)
            .where(BestTimeMapping.destination_id.in_(dest_ids))
            .execution_options(populate_existing=True)
        )
    ).all()
    return {m.destination_id: (m, v) for m, v in rows}


# --- Single flight ---------------------------------------------------------------------------------------------------


async def _acquire(session: AsyncSession, key: str, ttl_s: float) -> bool:
    now = utcnow()
    res = await session.execute(
        insert(BestTimeInflight)
        .values(key=key, owner=_OWNER, expires_at=now + timedelta(seconds=ttl_s))
        .on_conflict_do_update(
            index_elements=["key"],
            set_={"owner": _OWNER, "expires_at": now + timedelta(seconds=ttl_s)},
            where=BestTimeInflight.expires_at < now,
        )
        .returning(BestTimeInflight.key)
    )
    got = res.scalar_one_or_none() is not None
    await session.commit()
    return got


async def _release(session: AsyncSession, key: str) -> None:
    try:
        await _end_tx(session)
        await session.execute(
            delete(BestTimeInflight).where(BestTimeInflight.key == key, BestTimeInflight.owner == _OWNER)
        )
        await session.commit()
    except Exception:  # noqa: BLE001 - the marker expires on its own
        log.exception("besttime_inflight_release_failed")


async def _end_tx(session: AsyncSession) -> None:
    """End the current transaction without expiring loaded objects (rollback would expire them)."""
    try:
        await session.commit()
    except Exception:  # noqa: BLE001
        await session.rollback()


_POLL_FIRST_S = 0.1  # cross-process follower: first poll of the leader's marker
_POLL_MAX_S = 1.0  # longest pause between polls


async def _marker_gone(session: AsyncSession, key: str) -> bool:
    """One short read-only transaction per poll. The transaction is ended before the caller sleeps, so a waiting
    follower returns its connection to the pool between polls instead of sitting idle in a transaction (P0-4)."""
    await _end_tx(session)
    n = await session.scalar(
        select(func.count()).where(BestTimeInflight.key == key, BestTimeInflight.expires_at > utcnow())
    )
    await _end_tx(session)
    return not n


async def single_flight(
    session: AsyncSession, key: str, run: Callable[[], Awaitable[str]], op: str
) -> tuple[str, bool]:
    """Run `run()` at most once per key across processes. Returns (result, deduplicated).

    Followers in this process await the leader's future. A result that concerns only the leader (`request_limited`) is
    not shared: a follower then runs the lookup under its own allowance. Followers in other processes wait until the
    leader's `besttime_inflight` marker disappears (finished) or expires (crashed), up to the configured wait, then read
    the cache; they never call the provider themselves for that key while the marker is live."""
    s = get_settings()
    while (fut := _local.get(key)) is not None:
        await _end_tx(session)  # a waiting follower holds no pooled connection (the leader may need it)
        shared = await asyncio.shield(fut)
        if shared != "request_limited":
            await credits.count(session, op, "deduplicated")
            return shared, True
    fut = asyncio.get_running_loop().create_future()
    _local[key] = fut
    try:
        if await _acquire(session, key, credits.flight_ttl_seconds()):
            try:
                result = await run()
            finally:
                await _release(session, key)
            fut.set_result(result)
            return result, False
        deadline = time.monotonic() + s.besttime_singleflight_wait_seconds
        result = "pending"
        pause = _POLL_FIRST_S
        while (left := deadline - time.monotonic()) > 0:
            # Capped backoff: a short provider call is noticed within about 0.1-0.3 s, while a long one (forecasts take
            # up to 19 s) costs about one short query per second instead of five.
            await asyncio.sleep(min(pause, left))
            pause = min(pause * 1.5, _POLL_MAX_S)
            if await _marker_gone(session, key):
                result = "deduplicated"
                break
        await credits.count(session, op, "deduplicated")
        fut.set_result(result)
        return result, True
    except BaseException as exc:
        if not fut.done():
            fut.set_exception(exc)
            fut.exception()  # retrieved: followers re-raise it, nobody logs "never retrieved"
        raise
    finally:
        _local.pop(key, None)


# --- Provider calls through the ledger --------------------------------------------------------------------------


async def _close(session: AsyncSession, usage_id: int, **record: Any) -> None:
    """Write the completion record. If that fails the reservation stays open, so it keeps counting and `held()`
    blocks another paid call for the venue. A separate session leaves this request's loaded objects usable."""
    if record["charged"] is None:  # held until a person reconciles it
        log.warning("besttime_outcome_unknown", extra={"usage_id": usage_id})
    await _end_tx(session)
    try:
        async with get_sessionmaker()() as ledger:
            await credits.complete(ledger, usage_id, **record)
    except Exception:  # noqa: BLE001 - never turn an unrecorded outcome into a retry
        log.exception("besttime_completion_write_failed", extra={"usage_id": usage_id})


async def _reserve_when_free(
    session: AsyncSession,
    op: credits.Operation,
    trigger: str,
    dest: Destination | None,
    provider_venue_id: str | None,
    deadline: float | None,
) -> int:
    """Reserve credits, waiting (without a transaction) while the global in-flight limit is reached. Gives up with
    DeadlineReached, nothing sent, at the request deadline or after the single-flight wait when there is none."""
    s = get_settings()
    give_up = deadline if deadline is not None else time.monotonic() + s.besttime_singleflight_wait_seconds
    pause = _POLL_FIRST_S
    while True:
        try:
            return await credits.reserve(
                session,
                op,
                trigger=trigger,
                destination_id=dest.id if dest else None,
                provider_venue_id=provider_venue_id,
                country_code=dest.country_code if dest else None,
            )
        except credits.ProviderBusy:
            left = give_up - time.monotonic()
            if left <= 0:
                log.info("besttime_provider_busy", extra={"error_code": op})
                raise DeadlineReached from None
            await asyncio.sleep(min(pause, left))
            pause = min(pause * 1.5, _POLL_MAX_S)


async def _paid_blocked(session: AsyncSession, op: credits.Operation) -> bool:
    """Emergency stop or no configured budget. Checked before the caller's trigger allowance is used, so a blocked
    demand costs the user nothing; `credits.reserve()` enforces the same rule again."""
    if credits.paid_calls_allowed(credits.cost(op).bucket) is None:
        return False
    await credits.count(session, op, "blocked_budget")
    return True


async def _billable(
    session: AsyncSession,
    op: credits.Operation,
    call: Callable[[], Awaitable[Any]],
    save: Callable[[Any], Awaitable[str]],
    *,
    trigger: str,
    dest: Destination | None,
    provider_venue_id: str | None,
    budget: CreditBudget | None,
    deadline: float | None = None,
) -> str:
    """Reserve -> call -> save -> complete. Returns what `save` returns. Raises BudgetExceeded, Unresolved or
    DeadlineReached (nothing sent) or BestTimeError (after accounting). A call that has started is never cancelled for
    the deadline. If `save` fails the reservation is left open on purpose."""
    async with _provider_slot(session, deadline):
        if not circuit.allow() or await _shared_circuit_open(session):
            await credits.count(session, op, "blocked_circuit")
            raise BestTimeError("server", "circuit open", charged=False)
        cost = credits.cost(op).reserve
        if budget is not None and budget.spent + cost > budget.limit:
            await credits.count(session, op, "blocked_budget")
            raise credits.BudgetExceeded("request", budget.spent, budget.limit)
        usage_id = await _reserve_when_free(session, op, trigger, dest, provider_venue_id, deadline)
        if budget is not None:
            budget.spent += cost
        t0 = time.monotonic()
        try:
            result = await call()
        except BestTimeError as err:
            await _close(
                session,
                usage_id,
                op=op,
                outcome=f"error_{err.kind}",
                charged=err.charged,
                http_status=err.http_status,
                duration_ms=round((time.monotonic() - t0) * 1000),
                failure_reason=err.kind,
            )
            metrics.registry.inc(f"provider_{op}_error_{err.kind}"[:48])
            if err.kind != "bad_request":
                circuit.failure(err)
            raise
        except BaseException:
            await _close(
                session,
                usage_id,
                op=op,
                outcome="error_internal",
                charged=None,
                http_status=None,
                duration_ms=round((time.monotonic() - t0) * 1000),
                failure_reason="internal",
            )
            raise
    circuit.success()
    outcome = getattr(result, "outcome", None) or ("ok" if getattr(result, "available", True) else "live_unavailable")
    metrics.registry.provider_calls.observe((time.monotonic() - t0) * 1000)
    metrics.registry.inc(f"provider_{op}_{outcome}"[:48])
    venue = getattr(result, "venue", None)
    duration_ms = getattr(result, "latency_ms", None) or round((time.monotonic() - t0) * 1000)
    saved = await save(result)
    await _close(
        session,
        usage_id,
        op=op,
        outcome=outcome,
        charged=True,
        http_status=getattr(result, "http_status", None),
        duration_ms=duration_ms,
        provider_venue_id=venue.venue_id if venue else None,
    )
    return saved


async def _backed_off(session: AsyncSession, op: str, venue_ids: list[str]) -> set[str]:
    """Venues whose `op` call failed or timed out within the temporary cooldown (read from the ledger, so it holds
    across processes and never touches cached data). Calls that were never sent leave no row."""
    if not venue_ids:
        return set()
    since = utcnow() - timedelta(minutes=get_settings().besttime_temporary_cooldown_minutes)
    rows = await session.scalars(
        select(BestTimeUsage.provider_venue_id).where(
            BestTimeUsage.operation == op,
            BestTimeUsage.provider_venue_id.in_(venue_ids),
            BestTimeUsage.created_at >= since,
            BestTimeUsage.status.in_(("failed", "unknown")) | BestTimeUsage.outcome.like("error\\_%"),
        )
    )
    return set(rows.all())


async def _no_new_week(session: AsyncSession, venue_id: str) -> bool:
    """BestTime recently answered a week refresh of this venue with no forecast. That answer is billed and leaves
    the cached week as it was, so asking again on the next demand would only pay again."""
    since = utcnow() - timedelta(days=get_settings().besttime_unsupported_cooldown_days)
    row = await session.scalar(
        select(BestTimeUsage.id)
        .where(
            BestTimeUsage.operation == "forecast_refresh",
            BestTimeUsage.provider_venue_id == venue_id,
            BestTimeUsage.outcome.in_(("forecast_unavailable", "not_found")),
            BestTimeUsage.created_at >= since,
        )
        .limit(1)
    )
    return row is not None


# --- Persistence -----------------------------------------------------------------------------------------------------


async def _upsert_venue(session: AsyncSession, v: ProviderVenue, week: WeekProfile | None, status: str) -> None:
    now = utcnow()
    values: dict[str, Any] = {
        "venue_id": v.venue_id,
        "name": v.name,
        "address": v.address,
        "lat": v.lat,
        "lon": v.lon,
        "timezone": v.timezone or (week.timezone if week else None),
        "venue_type": v.venue_type,
        "venue_types": list(v.venue_types) or None,
        "dwell_min": v.dwell_min,
        "dwell_max": v.dwell_max,
        "dwell_avg": v.dwell_avg,
        "forecast_status": status,
        "updated_at": now,
    }
    if week is not None:
        values["week"] = week_to_json(week)
        values["week_fetched_at"] = now
    update_set = {k: v2 for k, v2 in values.items() if k != "venue_id" and (v2 is not None or k in ("week",))}
    if week is None:
        update_set.pop("week", None)
    await session.execute(
        insert(BestTimeVenue).values(**values).on_conflict_do_update(index_elements=["venue_id"], set_=update_set)
    )


async def _save_live(session: AsyncSession, venue_id: str, r: LiveReading, prev: dict[str, Any] | None) -> None:
    """`prev` is the live payload the single-flight leader read just before the call."""
    s = get_settings()
    now = utcnow()
    # Until the end of the venue's current local hour (BestTime refreshes live data per clock hour), never longer
    # than the configured maximum; a closed venue may be cached until it reopens (at most 12 h).
    cap = now + (timedelta(hours=12) if r.reason == "closed" else timedelta(minutes=s.besttime_live_max_age_minutes))
    valid_until = max(min(r.valid_until, cap), now + timedelta(minutes=1))
    level = level_for(r.live_busyness) if r.available else None
    streak = 0
    if not r.available and r.reason == "live_unavailable":
        streak = int((prev or {}).get("unavailable_streak") or 0) + 1
        if streak >= s.besttime_live_unavailable_streak:
            # BestTime keeps having no live data for this open venue: stop paying for hourly checks for a while.
            valid_until = now + timedelta(hours=s.besttime_live_unavailable_cooldown_hours)
    payload = {
        "unavailable_streak": streak,
        "available": r.available,
        "reason": r.reason,
        "live_busyness": r.live_busyness if r.available else None,
        "forecasted_busyness": r.forecasted_busyness,
        "delta": r.delta if r.available else None,
        "hour_start": r.hour_start.isoformat() if r.hour_start else None,
        "hour_end": r.hour_end.isoformat() if r.hour_end else None,
        "venue_open": r.venue_open,
        "next_open": r.next_open.isoformat() if r.next_open else None,
    }
    await session.execute(
        update(BestTimeVenue)
        .where(BestTimeVenue.venue_id == venue_id)
        .values(
            live=payload,
            live_available=bool(r.available and level is not None),
            live_level=level,
            live_fetched_at=now,
            live_valid_until=valid_until,
            updated_at=now,
            **({"timezone": r.timezone} if r.timezone else {}),
        )
    )
    await session.commit()


async def _load_mapping(session: AsyncSession, dest_id: uuid.UUID) -> tuple[BestTimeMapping, BestTimeVenue | None]:
    """The destination's mapping (created `unmapped` if missing) and its cached venue, freshly read."""
    created = await session.scalar(
        insert(BestTimeMapping)
        .values(destination_id=dest_id, state="unmapped")
        .on_conflict_do_nothing()
        .returning(BestTimeMapping)
        .execution_options(populate_existing=True)
    )
    await session.commit()
    if created is not None:
        return created, None
    return (await mappings_for(session, [dest_id]))[dest_id]


async def _get_mapping(session: AsyncSession, dest_id: uuid.UUID) -> BestTimeMapping:
    return (await _load_mapping(session, dest_id))[0]


async def _set_mapping(session: AsyncSession, dest_id: uuid.UUID, **values: Any) -> None:
    values["updated_at"] = utcnow()
    await session.execute(update(BestTimeMapping).where(BestTimeMapping.destination_id == dest_id).values(**values))
    await session.commit()


async def record_demand(session: AsyncSession, dest_id: uuid.UUID) -> None:
    await session.execute(
        insert(BestTimeDemand)
        .values(destination_id=dest_id, day=utcnow().date(), requests=1)
        .on_conflict_do_update(index_elements=["destination_id", "day"], set_={"requests": BestTimeDemand.requests + 1})
    )
    await session.commit()


async def demand_7d(session: AsyncSession, dest_id: uuid.UUID) -> int:
    since: date = utcnow().date() - timedelta(days=7)
    n = await session.scalar(
        select(func.coalesce(func.sum(BestTimeDemand.requests), 0)).where(
            BestTimeDemand.destination_id == dest_id, BestTimeDemand.day > since
        )
    )
    return int(n or 0)


# --- Abuse limits (only checked right before a possible paid call) -------------------------------------------------


async def _abuse_ok(session: AsyncSession, demand: Demand) -> bool:
    if not demand.enforce_abuse_limits:
        return True
    s = get_settings()
    try:
        # Counted in PostgreSQL, so the allowance holds across API processes and restarts (DEF-02). Only reached when
        # a paid call may follow, never for cache hits, so the extra round trip is rare.
        # Same connection as the caller, after ending its read transaction (no second pooled connection).
        await _end_tx(session)
        hits = []
        if demand.user_id is not None:
            hits.append((Limit("besttime_user", s.besttime_user_daily_triggers, 86_400), str(demand.user_id)))
        if demand.ip:
            hits.append((Limit("besttime_ip", s.besttime_ip_hourly_triggers, 3_600), demand.ip))
        await enforce_persistent(session, hits)
    except ApiError:
        return False
    except Exception:  # noqa: BLE001 - an uncountable trigger is not paid for (fail closed)
        log.warning("besttime_trigger_count_failed", exc_info=True)
        await _end_tx(session)
        return False
    return True


# --- Matching ---------------------------------------------------------------------------------------------------


def _error_reason(err: BestTimeError) -> str:
    return (
        "provider_outage"
        if err.kind in ("server", "timeout", "network", "malformed", "rate_limited", "auth")
        else ("provider_error")
    )


async def _match(
    session: AsyncSession,
    dest: Destination,
    m: BestTimeMapping,
    demand: Demand,
    out: Outcome,
    aliases: Aliases | None = None,
) -> BestTimeVenue | None:
    """Match the destination to a provider venue. Returns the cached venue when it ends up matched."""
    s = get_settings()
    now = utcnow()
    seen_attempts = m.attempts
    rv = await rova_venue(session, dest, demand.points)
    ok, why = matching.is_eligible(rv)
    if not ok:
        await _set_mapping(session, dest.id, state="unsupported", last_error=why, retry_after=None)
        out.mapping_state, out.live_reason, out.week_reason = "unsupported", "unsupported_venue", "unsupported_venue"
        return None
    q = matching.build_query(rv)
    if q is None:
        await _set_mapping(
            session,
            dest.id,
            state="unmapped",
            last_error="insufficient_address",
            retry_after=now + timedelta(days=s.besttime_unsupported_cooldown_days),
        )
        out.mapping_state = "unmapped"
        out.live_reason = out.week_reason = "insufficient_information"
        return None
    reused = False

    async def run() -> str:
        nonlocal reused
        # Re-check as leader: another request may have finished the match after our cache read (no second charge).
        await _end_tx(session)
        m_now = await session.get(BestTimeMapping, dest.id, populate_existing=True)
        if m_now is not None and (m_now.attempts > seen_attempts or m_now.state == "matched"):
            await credits.count(session, "forecast_new", "deduplicated")
            return "deduplicated"
        if aliases and await _reuse_alias_answer(session, dest, q, demand):
            reused = True
            await credits.count(session, "forecast_new", "deduplicated")
            return "deduplicated"
        if await credits.held(session, "forecast_new", destination_id=dest.id, provider_venue_id=None):
            out.backoff = True
            return "provider_outage"
        if await _paid_blocked(session, "forecast_new"):
            return "provider_disabled"
        if not await _abuse_ok(session, demand):
            return "request_limited"
        common = {
            "attempts": BestTimeMapping.attempts + 1,
            "last_attempt_at": now,
            "query_name": q.name[:256],
            "query_address": q.address[:1024],
            "last_error": None,
        }

        async def save(res: ForecastResult) -> str:
            if res.outcome != "ok" or res.venue is None:
                await _set_mapping(
                    session,
                    dest.id,
                    state="unsupported",
                    last_error=res.outcome,
                    candidate_venue_id=res.venue.venue_id if res.venue else None,
                    retry_after=now + timedelta(days=s.besttime_unsupported_cooldown_days),
                    **{k: v for k, v in common.items() if k != "last_error"},
                )
                return "unsupported_venue"
            decision: MatchDecision = matching.evaluate(rv, res.venue)
            if decision.state == "matched":
                decision = await _check_shared(session, dest, rv, res.venue.venue_id, decision)
            evidence = {
                "match_score": decision.score,
                "match_reasons": list(decision.reasons)[:20],
                "match_checks": _jsonable(decision.checks),
            }
            if decision.state == "matched":
                await _upsert_venue(session, res.venue, res.week, "ok")
                await _set_mapping(
                    session,
                    dest.id,
                    state="matched",
                    besttime_venue_id=res.venue.venue_id,
                    candidate_venue_id=None,
                    matched_at=now,
                    retry_after=None,
                    **evidence,
                    **common,
                )
                return "matched"
            state = "ambiguous" if decision.state == "ambiguous" else "unsupported"
            days = s.besttime_ambiguous_cooldown_days if state == "ambiguous" else s.besttime_unsupported_cooldown_days
            await _set_mapping(
                session,
                dest.id,
                state=state,
                besttime_venue_id=None,
                candidate_venue_id=res.venue.venue_id,
                retry_after=now + timedelta(days=days),
                **evidence,
                **common,
            )
            return "ambiguous_match" if state == "ambiguous" else "no_reliable_match"

        try:
            return await _billable(
                session,
                "forecast_new",
                lambda: get_client().forecast_new(q),
                save,
                trigger=demand.trigger,
                dest=dest,
                provider_venue_id=None,
                budget=demand.budget,
                deadline=demand.deadline,
            )
        except DeadlineReached:
            return "pending"
        except credits.Unresolved:
            out.backoff = True
            return "provider_outage"
        except credits.BudgetExceeded:
            return "budget_limited"
        except BestTimeError as err:
            out.failed = True
            retry = now + timedelta(seconds=max(err.retry_after_s or 0, s.besttime_temporary_cooldown_minutes * 60))
            await _set_mapping(
                session,
                dest.id,
                state="temporarily_unavailable",
                last_error=f"{err.kind}"[:200],
                retry_after=retry,
                attempts=BestTimeMapping.attempts + 1,
                last_attempt_at=now,
                query_name=q.name,
                query_address=q.address,
            )
            return _error_reason(err)

    # Two records of one place (aliases with the same name) share the marker, so concurrent requests for them pay for
    # one match. `held()` looks the marker up by the row's own destination; it only needs it for a second operation on
    # an already matched destination.
    flight = min([dest.id, *(a.destination_id for a in aliases or [] if a.same_name)])
    result, dedup = await single_flight(session, f"match:{flight}", run, "forecast_new")
    if not reused:
        (out.deduplicated if dedup else out.calls).append("forecast_new")
    m, venue = (await mappings_for(session, [dest.id]))[dest.id]
    if dedup and aliases and m.state != "matched" and await _reuse_alias_answer(session, dest, q, demand):
        m, venue = (await mappings_for(session, [dest.id]))[dest.id]
    out.mapping_state = m.state
    out.venue_id = m.besttime_venue_id
    if m.state != "matched":
        reason = {
            "unsupported": "unsupported_venue",
            "ambiguous": "ambiguous_match",
            "temporarily_unavailable": "provider_outage",
        }.get(m.state, result if result not in ("matched", "deduplicated") else "pending")
        if result in ("budget_limited", "pending", "provider_error", "provider_disabled", "request_limited"):
            reason = result
        out.live_reason = out.week_reason = reason
    return venue


def _jsonable(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, float):
            out[k] = None if math.isnan(v) or math.isinf(v) else round(v, 4)
        elif isinstance(v, (str, int, bool)) or v is None:
            out[k] = v
        else:
            out[k] = str(v)
    return out


async def _check_shared(
    session: AsyncSession, dest: Destination, rv: RovaVenue, venue_id: str, decision: MatchDecision
) -> MatchDecision:
    """A BestTime venue already mapped to another destination may be reused only by a true alias."""
    others = (
        await session.execute(
            select(Destination, lat_expr(Destination.location), lon_expr(Destination.location))
            .join(BestTimeMapping, BestTimeMapping.destination_id == Destination.id)
            .where(
                BestTimeMapping.besttime_venue_id == venue_id,
                BestTimeMapping.state == "matched",
                Destination.id != dest.id,
            )
            .options(defer(Destination.boundary))
        )
    ).all()
    for o, lat, lon in others:
        if not matching.are_aliases(rv, _rova_venue(o, lat, lon)):
            return MatchDecision(
                state="ambiguous",
                score=decision.score,
                reasons=(*decision.reasons, "provider_venue_shared"),
                checks={**decision.checks, "shared_with": str(o.id)},
            )
    return decision


ALIAS_SCAN_M = 3000


@dataclass(frozen=True)
class Alias:
    destination_id: uuid.UUID
    mapping: BestTimeMapping | None
    same_name: bool  # identical normalised name, so a match for either would ask BestTime about the same words


Aliases = list[Alias]


async def aliases_of(session: AsyncSession, dest: Destination, points: Points | None = None) -> Aliases:
    """Nearby destinations that are the same real place as `dest`, with their mappings (matched ones first)."""
    rv = await rova_venue(session, dest, points)
    rows = (
        await session.execute(
            select(Destination, BestTimeMapping, lat_expr(Destination.location), lon_expr(Destination.location))
            .outerjoin(BestTimeMapping, BestTimeMapping.destination_id == Destination.id)
            .where(Destination.id != dest.id, func.ST_DWithin(Destination.location, dest.location, ALIAS_SCAN_M))
            .order_by(
                (BestTimeMapping.state == "matched").desc().nulls_last(),
                func.ST_Distance(Destination.location, dest.location),
                Destination.id,
            )
            .limit(50)
            .options(defer(Destination.boundary))
            .execution_options(populate_existing=True)
        )
    ).all()
    own = matching.name_keys((rv.name, *rv.alt_names, *rv.localized_names.values()))
    out = []
    for o, m, lat, lon in rows:
        other = _rova_venue(o, lat, lon)
        if matching.are_aliases(rv, other):
            theirs = matching.name_keys((other.name, *other.alt_names, *other.localized_names.values()))
            out.append(Alias(o.id, m, bool(own & theirs)))
    return out


async def _reuse_match(session: AsyncSession, dest: Destination, aliases: Aliases) -> bool:
    for alias in aliases:
        m = alias.mapping
        if m is not None and m.state == "matched":
            await _set_mapping(
                session,
                dest.id,
                state="matched",
                besttime_venue_id=m.besttime_venue_id,
                matched_at=utcnow(),
                match_reasons=["alias_of_mapped_destination"],
                match_checks={"alias_of": str(alias.destination_id)},
                retry_after=None,
            )
            return True
    return False


async def reuse_alias_mapping(session: AsyncSession, dest: Destination, points: Points | None = None) -> bool:
    """Free alias reuse: if a nearby destination that is the same real place is already matched, share its
    BestTime venue without any provider call. Returns True when a mapping was created."""
    return await _reuse_match(session, dest, await aliases_of(session, dest, points))


async def _reuse_alias_answer(session: AsyncSession, dest: Destination, q: ForecastQuery, demand: Demand) -> bool:
    """Take over what an alias already learned, free: its venue, or the provider's negative answer to the very query
    this destination would send, until the alias's cooldown ends. Returns True when the mapping was written."""
    aliases = await aliases_of(session, dest, demand.points)
    if await _reuse_match(session, dest, aliases):
        return True
    now = utcnow()
    asked = (q.name[:256], q.address[:1024])
    for alias in aliases:
        m = alias.mapping
        if (
            m is not None
            and m.state in ("unsupported", "ambiguous")
            and m.retry_after is not None
            and m.retry_after > now
            and (m.query_name, m.query_address) == asked
        ):
            await _set_mapping(
                session,
                dest.id,
                state=m.state,
                retry_after=m.retry_after,
                last_error="alias_of_unmatched_destination",
                match_checks={"alias_of": str(alias.destination_id)},
                query_name=asked[0],
                query_address=asked[1],
            )
            return True
    return False


# --- Typical week and live ---------------------------------------------------------------------------------------


def week_refresh_due(venue: BestTimeVenue, hot: bool, now: datetime) -> bool:
    s = get_settings()
    if venue.week is None or venue.week_fetched_at is None:
        return True
    days = s.besttime_typical_refresh_days_hot if hot else s.besttime_typical_refresh_days
    return venue.week_fetched_at < now - timedelta(days=days)


async def _refresh_week(
    session: AsyncSession, dest: Destination, venue: BestTimeVenue, demand: Demand, out: Outcome
) -> None:
    now = utcnow()
    seen_week = venue.week_fetched_at
    vid = venue.venue_id

    async def run() -> str:
        await _end_tx(session)
        v_now = await session.get(BestTimeVenue, vid, populate_existing=True)
        if v_now is not None and v_now.week_fetched_at != seen_week:
            await credits.count(session, "forecast_refresh", "deduplicated")
            return "ok"
        if await _backed_off(session, "forecast_refresh", [vid]):
            out.backoff = True
            return "provider_outage"
        if await _no_new_week(session, vid):
            await credits.count(session, "forecast_refresh", "blocked_cooldown")
            return "forecast_unavailable"
        if await credits.held(session, "forecast_refresh", destination_id=dest.id, provider_venue_id=vid):
            out.backoff = True
            return "provider_outage"
        if await _paid_blocked(session, "forecast_refresh"):
            return "provider_disabled"
        if not await _abuse_ok(session, demand):
            return "request_limited"

        async def save(res: ForecastResult) -> str:
            if res.outcome == "ok" and res.venue is not None and res.week is not None:
                await _upsert_venue(session, res.venue, res.week, "ok")
                await session.commit()
                return "ok"
            # Keep the previous week (labelled stale by age); remember that BestTime has no forecast right now.
            await session.execute(
                update(BestTimeVenue)
                .where(BestTimeVenue.venue_id == vid)
                .values(
                    week_fetched_at=func.coalesce(BestTimeVenue.week_fetched_at, now),
                    updated_at=now,
                    forecast_status="forecast_unavailable" if venue.week is None else BestTimeVenue.forecast_status,
                )
            )
            await session.commit()
            return "forecast_unavailable"

        try:
            return await _billable(
                session,
                "forecast_refresh",
                lambda: get_client().forecast_refresh(vid),
                save,
                trigger=demand.trigger,
                dest=dest,
                provider_venue_id=vid,
                budget=demand.budget,
                deadline=demand.deadline,
            )
        except DeadlineReached:
            return "pending"
        except credits.Unresolved:
            out.backoff = True
            return "provider_outage"
        except credits.BudgetExceeded:
            return "budget_limited"
        except BestTimeError as err:
            out.failed = True
            return _error_reason(err)

    result, dedup = await single_flight(session, f"week:{vid}", run, "forecast_refresh")
    (out.deduplicated if dedup else out.calls).append("forecast_refresh")
    if result not in ("ok", "deduplicated"):
        out.week_reason = result if result != "forecast_unavailable" else None


async def _refresh_live(
    session: AsyncSession, dest: Destination, venue: BestTimeVenue, demand: Demand, out: Outcome
) -> None:
    vid = venue.venue_id

    async def run() -> str:
        await _end_tx(session)
        v_now = await session.get(BestTimeVenue, vid, populate_existing=True)
        if v_now is not None and v_now.live_valid_until is not None and v_now.live_valid_until > utcnow():
            await credits.count(session, "live", "deduplicated")
            return "ok"
        prev = v_now.live if v_now is not None else None
        if await _backed_off(session, "live", [vid]):
            out.backoff = True
            return "provider_outage"
        if await credits.held(session, "live", destination_id=dest.id, provider_venue_id=vid):
            out.backoff = True
            return "provider_outage"
        if await _paid_blocked(session, "live"):
            return "provider_disabled"
        if not await _abuse_ok(session, demand):
            return "request_limited"

        async def save(r: LiveReading) -> str:
            await _save_live(session, vid, r, prev)
            return "ok"

        try:
            return await _billable(
                session,
                "live",
                lambda: get_client().live(vid),
                save,
                trigger=demand.trigger,
                dest=dest,
                provider_venue_id=vid,
                budget=demand.budget,
                deadline=demand.deadline,
            )
        except DeadlineReached:
            return "pending"
        except credits.Unresolved:
            out.backoff = True
            return "provider_outage"
        except credits.BudgetExceeded:
            return "budget_limited"
        except BestTimeError as err:
            out.failed = True
            return _error_reason(err)

    result, dedup = await single_flight(session, f"live:{vid}", run, "live")
    (out.deduplicated if dedup else out.calls).append("live")
    if result not in ("ok", "deduplicated"):
        out.live_reason = result


async def _query_changed(
    session: AsyncSession, dest: Destination, m: BestTimeMapping, points: Points | None = None
) -> bool:
    """True when matching would now send something else than last time (name or address corrected)."""
    if m.query_name is None:
        return False
    q = matching.build_query(await rova_venue(session, dest, points))
    return q is not None and (q.name[:256], q.address[:1024]) != (m.query_name, m.query_address)


async def ensure_fresh(session: AsyncSession, dest: Destination, demand: Demand) -> Outcome:
    """Bring the shared cache for one destination up to date for an explicit demand. May spend credits."""
    s = get_settings()
    now = utcnow()
    if not configured():
        return Outcome("unmapped", live_reason="provider_disabled", week_reason="provider_disabled")
    # Last gate before money is spent: callers already filter, and no path may pay for an unpublished destination.
    if publication.publication_filter_enabled() and not await publication.is_eligible(session, dest.id):
        return Outcome("unmapped", live_reason="unsupported_venue", week_reason="unsupported_venue")
    await record_demand(session, dest.id)
    m, venue = await _load_mapping(session, dest.id)
    out = Outcome(m.state, venue_id=m.besttime_venue_id)
    if m.state != "matched":
        if m.retry_after is not None and m.retry_after > now:
            await credits.count(session, "forecast_new", "blocked_cooldown")
            reason = {
                "unsupported": "unsupported_venue",
                "ambiguous": "ambiguous_match",
                "temporarily_unavailable": "provider_outage",
                "unmapped": "insufficient_information" if m.last_error == "insufficient_address" else "pending",
                "invalidated": "no_reliable_match",
            }[m.state]
            out.live_reason = out.week_reason = reason
            return out
        # An incorrect match is never reattached automatically; an ambiguous one may still reuse a validated alias.
        aliases = await aliases_of(session, dest, demand.points) if m.state != "invalidated" else []
        if await _reuse_match(session, dest, aliases):
            m, venue = await _load_mapping(session, dest.id)
            out.mapping_state, out.venue_id = m.state, m.besttime_venue_id
        elif m.state in ("ambiguous", "invalidated") and not await _query_changed(session, dest, m, demand.points):
            # Ambiguous or incorrect: paying again for the same query would give the same answer.
            await credits.count(session, "forecast_new", "blocked_cooldown")
            out.live_reason = out.week_reason = "ambiguous_match" if m.state == "ambiguous" else "no_reliable_match"
            return out
        else:
            venue = await _match(session, dest, m, demand, out, aliases)
            if out.mapping_state != "matched":
                return out
    if venue is None:
        out.live_reason = out.week_reason = "insufficient_information"
        return out
    if demand.want_week and "forecast_new" not in out.calls:
        hot = await demand_7d(session, dest.id) >= s.besttime_hot_venue_requests_7d
        if week_refresh_due(venue, hot, now):
            await _refresh_week(session, dest, venue, demand, out)
            venue = await session.get(BestTimeVenue, venue.venue_id, populate_existing=True)
        else:
            await credits.count(session, "forecast_refresh", "cache_hits")
    if demand.want_live and venue is not None:
        if not s.besttime_live_enabled:
            out.live_reason = "live_not_enabled"
        elif venue.live_valid_until is not None and venue.live_valid_until > now:
            await credits.count(session, "live", "cache_hits")
        elif (hour := week_hour(venue, now)) is not None and hour.value is None:
            # Typical week says closed this hour: no request; cache the closed state until the hour ends.
            await session.execute(
                update(BestTimeVenue)
                .where(BestTimeVenue.venue_id == venue.venue_id)
                .values(
                    live={"available": False, "reason": "typically_closed", "source": "typical_week_hours"},
                    live_available=False,
                    live_level=None,
                    live_fetched_at=now,
                    live_valid_until=hour.hour_end,
                )
            )
            await session.commit()
            await credits.count(session, "live", "cache_hits")
        else:
            await credits.count(session, "live", "cache_misses")
            await _refresh_live(session, dest, venue, demand, out)
    return out


# --- Quiet Nearby enrichment ------------------------------------------------------------------------------------------


async def claim_hour(
    session: AsyncSession, origin: Destination, hour_start: datetime, hour_end: datetime
) -> str | None:
    """Marker allowing one Quiet Nearby provider run per origin per local hour, across users and processes. Returns
    the key to `release()` if the run turns out to use nothing, or None when the hour is already taken."""
    key = f"qn:{origin.id}:{hour_start:%Y%m%dT%H}"
    return key if await _acquire(session, key, (hour_end - utcnow()).total_seconds()) else None


async def release(session: AsyncSession, key: str) -> None:
    await _release(session, key)


async def fetchable_live(
    session: AsyncSession, dests: list[Destination], points: Points | None = None
) -> list[Destination]:
    """The destinations for which `ensure_fresh` could make a live call now, in the given order. Cache reads only."""
    now = utcnow()
    maps = await mappings_for(session, [d.id for d in dests])
    backed_off = await _backed_off(
        session, "live", [v.venue_id for m, v in maps.values() if m.state == "matched" and v is not None]
    )
    out = []
    for d in dests:
        m, v = maps.get(d.id, (None, None))
        if m is not None and m.state == "matched":
            if v is None or v.venue_id in backed_off:
                continue
            if v.live_valid_until is not None and v.live_valid_until > now:
                continue
            hour = week_hour(v, now)
            if hour is not None and hour.value is None:
                continue
        elif d.category in matching.UNSUPPORTED_CATEGORIES:
            continue
        elif m is not None:
            if m.retry_after is not None and m.retry_after > now:
                continue
            if m.state in ("ambiguous", "invalidated") and not await _query_changed(session, d, m, points):
                continue
        out.append(d)
    return out


async def enrich(session: AsyncSession, dests: list[Destination], demand: Demand, slots: int) -> tuple[bool, bool]:
    """Fetch current data for candidates in rank order until one is quiet or a limit is reached. Calls are
    sequential. Returns (anything tried, joined another request's call)."""
    tried = joined = False
    budget = demand.budget
    for d in await fetchable_live(session, dests, demand.points):
        if slots <= 0 or demand.expired() or (budget is not None and budget.spent >= budget.limit):
            break
        before = budget.spent if budget else 0
        out = await ensure_fresh(session, d, demand)
        tried = True
        joined = joined or bool(out.deduplicated)
        if out.deduplicated or (budget is not None and budget.spent > before):
            slots -= 1
        reading = (await cached_live(session, [d.id])).get(d.id)
        if reading is not None and reading.status == "estimated" and reading.level == "low":
            break
        if out.live_reason in ("budget_limited", "request_limited", "provider_disabled"):
            break
        if out.failed or not circuit.allow():
            break
    return tried, joined


# --- Housekeeping and optional proactive plan -------------------------------------------------------------------------


async def purge(session: AsyncSession, now: datetime | None = None) -> dict[str, int]:
    """Retention: drop expired live readings after a day, typical weeks not refreshed for 60 days, demand rows
    after 90 days and expired single-flight markers. Nothing is archived."""
    now = now or utcnow()
    a = await session.execute(
        update(BestTimeVenue)
        .where(BestTimeVenue.live_valid_until < now - timedelta(days=1))
        .values(live=None, live_available=None, live_level=None, live_valid_until=None)
    )
    b = await session.execute(
        update(BestTimeVenue)
        .where(BestTimeVenue.week_fetched_at < now - timedelta(days=60))
        .values(week=None, forecast_status="unknown")
    )
    c = await session.execute(delete(BestTimeDemand).where(BestTimeDemand.day < now.date() - timedelta(days=90)))
    d = await session.execute(delete(BestTimeInflight).where(BestTimeInflight.expires_at < now))
    await session.commit()
    expired = await credits.expire_stale(session, now)
    return {
        "live_cleared": a.rowcount or 0,
        "weeks_cleared": b.rowcount or 0,
        "demand_deleted": c.rowcount or 0,
        "inflight_deleted": d.rowcount or 0,
        "reservations_expired": expired,
        "held_unreconciled": await credits.held_count(session, now),
        "held_summary": {k: v for k, v in (await credits.held_summary(session, now)).items() if k != "rows"},
    }


def relevant_hours(day: dict[str, Any], n: int) -> list[int]:
    """The n open local hours with the highest typical busyness (optional proactive live plan)."""
    hours = day.get("hours") or []
    ranked = sorted((v, h) for h, v in enumerate(hours) if v is not None)
    return sorted(h for _, h in ranked[-n:])


async def proactive_candidates(session: AsyncSession, now: datetime | None = None) -> list[str]:
    """Venues the optional proactive live plan would poll now. Disabled by default; returns [] unless enabled.

    Eligible: matched, requested in the last 7 days at least `besttime_hot_venue_requests_7d` times, live cache
    expired, and the current local hour is one of its `besttime_proactive_hours_per_day` busiest open hours."""
    s = get_settings()
    if not (s.besttime_proactive_live_enabled and configured()) or credits.paid_calls_allowed():
        return []
    now = now or utcnow()
    since = now.date() - timedelta(days=7)
    # Demand recorded for a destination that was deactivated or withdrawn since must not be paid for.
    served = BestTimeMapping.destination_id.in_(select(Destination.id).where(publication.eligible()))
    rows = (
        (
            await session.execute(
                select(BestTimeVenue)
                .join(BestTimeMapping, BestTimeMapping.besttime_venue_id == BestTimeVenue.venue_id)
                .join(BestTimeDemand, BestTimeDemand.destination_id == BestTimeMapping.destination_id)
                .where(
                    served,
                    BestTimeMapping.state == "matched",
                    BestTimeDemand.day > since,
                    (BestTimeVenue.live_valid_until.is_(None)) | (BestTimeVenue.live_valid_until <= now),
                )
                .group_by(BestTimeVenue.venue_id)
                .having(func.sum(BestTimeDemand.requests) >= s.besttime_hot_venue_requests_7d)
            )
        )
        .scalars()
        .all()
    )
    out = []
    for v in rows:
        if not v.week or not v.timezone:
            continue
        local = now.astimezone(ZoneInfo(v.timezone))
        day = v.week["days"][local.weekday()]
        if local.hour in relevant_hours(day, s.besttime_proactive_hours_per_day):
            out.append(v.venue_id)
    return out
