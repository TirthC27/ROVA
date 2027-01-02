from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Coroutine
from datetime import UTC, datetime, time, timedelta
from time import monotonic
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import defer

from app.core.config import get_settings
from app.core.db import get_sessionmaker, utcnow
from app.core.deps import DB, OPTIONAL_AUTH_OPENAPI, CurrentUser, OptionalUser, PlusUser, ServiceCaller, service_scope
from app.core.errors import ApiError, ErrorResponse, FieldError, conflict, forbidden, not_configured, not_found
from app.core.geo import bbox_envelope, lat_expr, lon_expr, parse_bbox
from app.core.ratelimit import Limit, client_ip, enforce
from app.core.schemas import Freshness, GeoPoint
from app.domains.crowds import engine, presence, quiet
from app.domains.crowds.besttime import read as bt_read
from app.domains.crowds.besttime import service as besttime
from app.domains.crowds.models import CrowdAlertSubscription, CrowdCondition, CrowdSourceReading
from app.domains.crowds.schemas import (
    AlertCreate,
    AlertSubscription,
    BestTime,
    CommunityPresence,
    ConditionsResponse,
    HeatCell,
    HeatmapResponse,
    ObservationBatch,
    ObservationResult,
    PredictionResponse,
    PredictionWindow,
    PresenceEventIn,
    PresenceEventResult,
    ProviderHeatCell,
    QuietAlternative,
    QuietNearbyResponse,
    SourceReadingBatch,
    TypicalWeekResponse,
)
from app.domains.crowds.schemas import CrowdCondition as CrowdConditionOut
from app.domains.discovery import publication
from app.domains.discovery import service as discovery
from app.domains.discovery.models import Destination
from app.domains.users import location
from app.domains.users.service import ensure_preferences, has_consent

log = logging.getLogger("rova.crowds")
router = APIRouter(tags=["crowds"])
E = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}
CROWD_MAX_AGE = 120


def _fresh(as_of: datetime | None) -> Freshness:
    now = utcnow()
    return Freshness(
        generated_at=now, as_of=as_of, stale_after=now + timedelta(seconds=CROWD_MAX_AGE), max_age_seconds=CROWD_MAX_AGE
    )


@router.post(
    "/crowds/observations",
    response_model=ObservationResult,
    responses=E,
    operation_id="submitCrowdObservations",
    deprecated=True,
    summary="Location fixes for anonymised crowd intelligence (automatic while location is authorized)",
)
async def submit_observations(body: ObservationBatch, p: CurrentUser, session: DB) -> ObservationResult:
    """Requires the unified location authorization (`GET/PUT /me/location-authorization`, status `granted` under
    the current disclosure version); otherwise 403 `location_authorization_required`. There is no separate
    contribution setting. Each fix is matched to a destination geofence and reduced
    to (destination, 15-minute window, per-day keyed contributor hash). Coordinates and user id are not
    stored; unmatched fixes are discarded. Duplicate submissions in the same window are ignored.
    Limit: 60 fixes per user per hour.

    Superseded by `POST /crowds/presence` since 0.9.0, which takes no coordinates. Disabled by default: returns
    503 `coordinate_observations_not_configured`."""
    if not get_settings().legacy_coordinate_observations_enabled:
        raise not_configured("coordinate_observations")
    await enforce(Limit("crowd_obs", 60, 3600), str(p.user_id))
    await location.lock_presence_account(session, p.user_id)
    await location.require_authorized(session, p.user_id)
    return await engine.ingest_observations(session, p.user_id, body)


@router.post(
    "/crowds/presence",
    response_model=PresenceEventResult,
    responses={**E, 409: {"model": ErrorResponse}},
    operation_id="submitPresenceEvent",
    summary="Confirm or reconfirm presence inside an eligible venue (no coordinates)",
)
async def submit_presence(body: PresenceEventIn, p: CurrentUser, session: DB) -> PresenceEventResult:
    """The device validates the polygon locally; the server receives its claim, not proof of physical presence.

    Requires location authorization `granted` (403 `location_authorization_required`) and `adult_confirmed`
    (403 `age_confirmation_required`). An event whose
    `consent_generation` is not the account's current one is answered 200 `stale` and does not count.
    Errors: 404 `not_found` (venue); 422 `venue_not_eligible`; 409
    `boundary_version_mismatch` (refetch the cell); 422 `observation_time_invalid` (not bucket-aligned or in the
    future); 429 `rate_limited` (30 per user per hour); 503 `crowd_contributions_not_configured`.

    One current record per user and venue, updated by heartbeats. A newer confirmation at another venue replaces
    the user's earlier record. A record counts for 45 minutes from the `observation_window` of the last accepted
    confirmation."""
    await enforce(Limit("presence", get_settings().presence_rate_per_hour, 3600), str(p.user_id))
    return await presence.ingest(session, p.user_id, body)


@router.get(
    "/crowds/presence",
    response_model=CommunityPresence,
    responses=E,
    operation_id="getCommunityPresence",
    summary="Aggregated recent ROVA participant presence at one venue (public display disabled by default)",
)
async def get_community_presence(destination_id: uuid.UUID, request: Request, session: DB) -> CommunityPresence:
    """`insufficient_data` with `display_disabled` while public display is off (the default), and with
    `below_threshold` under 10 distinct contributors. Never merged into crowd conditions, the heatmap or BestTime
    data. Limit: 120 requests per IP per hour."""
    await enforce(Limit("presence_read", get_settings().presence_read_rate_per_hour, 3600), client_ip(request))
    return await presence.community(session, destination_id)


def _with_reason(c: CrowdConditionOut, outcome: besttime.Outcome) -> CrowdConditionOut:
    """Say why this demand got no current reading, without hiding that the venue is closed."""
    if c.status != "unavailable" or not outcome.live_reason or c.reason in ("closed", "typically_closed"):
        return c
    return c.model_copy(update={"reason": outcome.live_reason})


@router.get(
    "/crowds/conditions",
    response_model=ConditionsResponse,
    responses=E,
    operation_id="getCrowdConditions",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    summary="Current crowd conditions (free)",
)
async def get_conditions(
    request: Request,
    session: DB,
    p: OptionalUser,
    destination_id: Annotated[list[uuid.UUID] | None, Query(max_length=100)] = None,
    bbox: str | None = None,
    fetch: Annotated[
        Literal["cache", "demand"],
        Query(
            description="cache (default): only data ROVA already holds; never triggers a provider request. demand: "
            "the user opened crowd information for exactly one destination; ROVA may fetch current provider data "
            "for it (shared by all users, budget-limited). Only allowed with a single destination_id. Fetching needs a "
            "signed-in caller; anonymous requests get cached data."
        ),
    ] = "cache",
) -> ConditionsResponse:
    """Pass up to 100 `destination_id` values, or a `bbox` (min_lon,min_lat,max_lon,max_lat). Destinations
    without reliable current evidence are returned as `unavailable` (never as quiet). Lists and map viewports must
    use `fetch=cache`."""
    if fetch == "demand" and (bbox or not destination_id or len(set(destination_id)) != 1):
        raise ApiError(
            422,
            "demand_requires_single_destination",
            "fetch=demand is only allowed for exactly one destination_id.",
            [FieldError(field="fetch", code="invalid", message="single destination_id required")],
        )
    if destination_id:
        ids = list(dict.fromkeys(destination_id))
    elif bbox:
        b = parse_bbox(bbox)
        ids = list(
            (
                await session.scalars(
                    select(Destination.id)
                    .where(publication.recommendable(), func.ST_Intersects(Destination.location, bbox_envelope(*b)))
                    .limit(500)
                )
            ).all()
        )
    else:
        raise ApiError(
            422,
            "validation_failed",
            "destination_id or bbox is required.",
            [FieldError(field="destination_id", code="missing", message="destination_id or bbox")],
        )
    outcome = None
    # Paid retrieval needs a signed-in caller; anonymous demand is served from the cache.
    if fetch == "demand" and p is not None:
        dest = await session.get(Destination, ids[0])
        if dest is None or not await publication.is_eligible(session, ids[0]):
            raise not_found("destination")
        # A current authorized-source reading outranks BestTime, so a lookup would be paid for and never shown.
        if not await engine.has_operator_reading(session, dest.id):
            outcome = await besttime.ensure_fresh(
                session,
                dest,
                besttime.Demand(trigger="destination_view", user_id=p.user_id, ip=client_ip(request), want_live=True),
            )
    conds = await engine.conditions_for(session, ids)
    if outcome is not None:
        conds[ids[0]] = _with_reason(conds[ids[0]], outcome)
    if publication.publication_filter_enabled():
        # An unpublished id answers like an unknown one: no level, reason or source.
        visible = await publication.eligible_ids(session, ids)
        conds.update({i: engine.unavailable(i, "no_recent_data") for i in ids if i not in visible})
    attributions = [await besttime.attribution(session)] if any(c.source == "besttime" for c in conds.values()) else []
    await session.commit()
    as_of = max((c.as_of for c in conds.values() if c.as_of), default=None)
    return ConditionsResponse(items=[conds[i] for i in ids], freshness=_fresh(as_of), attributions=attributions)


@router.get(
    "/crowds/typical-week",
    response_model=TypicalWeekResponse,
    responses=E,
    operation_id="getTypicalWeek",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    summary="Typical weekly busyness by hour (provider pattern, not live)",
)
async def typical_week(
    request: Request,
    session: DB,
    p: OptionalUser,
    destination_id: uuid.UUID,
    fetch: Annotated[
        Literal["cache", "demand"],
        Query(
            description="demand = the user opened this destination's typical week; ROVA may fetch it once. Fetching "
            "needs a signed-in caller; anonymous requests get cached data."
        ),
    ] = "cache",
) -> TypicalWeekResponse:
    """BestTime's typical week for the destination, by venue-local weekday and hour, with busy and quiet hours.
    It describes usual patterns from past weeks; it is never current conditions and never a visitor count."""
    dest = await session.get(Destination, destination_id)
    if dest is None or not await publication.is_eligible(session, destination_id):
        raise not_found("destination")
    reason = None
    if fetch == "demand" and p is not None:
        outcome = await besttime.ensure_fresh(
            session,
            dest,
            besttime.Demand(
                trigger="typical_week",
                user_id=p.user_id,
                ip=client_ip(request),
                want_live=False,
                want_week=True,
            ),
        )
        reason = outcome.week_reason
    elif not besttime.configured():
        reason = "provider_disabled"
    m, v = (await besttime.mappings_for(session, [destination_id])).get(destination_id, (None, None))
    attrs = [await besttime.attribution(session)] if v is not None and v.week else []
    await session.commit()
    return bt_read.typical_response(destination_id, m, v, reason, attrs)


@router.get(
    "/crowds/heatmap",
    response_model=HeatmapResponse,
    responses=E,
    operation_id="getCrowdHeatmap",
    summary="Anonymised venue-level crowd map for a bounding box",
)
async def heatmap(session: DB, bbox: str) -> HeatmapResponse:
    b = parse_bbox(bbox)
    now = utcnow()
    rows = (
        await session.execute(
            select(CrowdCondition, lat_expr(Destination.location), lon_expr(Destination.location))
            .join(Destination, Destination.id == CrowdCondition.destination_id)
            .where(
                publication.recommendable(),
                func.ST_Intersects(Destination.location, bbox_envelope(*b)),
                CrowdCondition.status.in_(("observed", "estimated")),
                CrowdCondition.valid_until > now,
            )
            .limit(1000)
        )
    ).all()
    cells = [
        HeatCell(
            destination_id=c.destination_id,
            location=GeoPoint(lat=la, lon=lo),
            level=c.level,
            status=c.status,
            confidence=c.confidence,
        )
        for c, la, lo in rows
    ]
    operator = {c.destination_id for c, *_ in rows if c.basis in engine.OPERATOR_BASES}
    provider_cells = await _provider_cells(session, b, now, operator)
    # A live provider reading replaces the legacy ROVA contributor sample for the same place.
    replaced = {p.destination_id for p in provider_cells}
    cells = [c for c in cells if c.destination_id not in replaced]
    rows = [r for r in rows if r[0].destination_id not in replaced]
    attrs = [await besttime.attribution(session)] if provider_cells else []
    await session.commit()
    return HeatmapResponse(
        cells=cells,
        freshness=_fresh(max((c.as_of for c, *_ in rows if c.as_of), default=None)),
        provider_cells=provider_cells,
        attributions=attrs,
    )


async def _provider_cells(session, b, now: datetime, skip: set[uuid.UUID]) -> list[ProviderHeatCell]:  # noqa: ANN001
    """Cached BestTime live readings inside the box. Cache only: the map never triggers provider requests."""
    from app.domains.crowds.besttime.models import BestTimeMapping, BestTimeVenue

    rows = (
        await session.execute(
            select(
                BestTimeMapping.destination_id,
                BestTimeVenue,
                lat_expr(Destination.location),
                lon_expr(Destination.location),
            )
            .join(BestTimeVenue, BestTimeVenue.venue_id == BestTimeMapping.besttime_venue_id)
            .join(Destination, Destination.id == BestTimeMapping.destination_id)
            .where(
                BestTimeMapping.state == "matched",
                publication.recommendable(),
                func.ST_Intersects(Destination.location, bbox_envelope(*b)),
                BestTimeVenue.live_available.is_(True),
                BestTimeVenue.live_valid_until > now,
            )
            .limit(1000)
        )
    ).all()
    out = []
    for dest_id, v, la, lo in rows:
        if dest_id in skip or v.live is None or v.live.get("live_busyness") is None:
            continue
        hs = v.live.get("hour_start")
        out.append(
            ProviderHeatCell(
                destination_id=dest_id,
                location=GeoPoint(lat=la, lon=lo),
                level=v.live_level,
                relative_busyness=v.live["live_busyness"],
                as_of=datetime.fromisoformat(hs) if hs else v.live_fetched_at,
                valid_until=v.live_valid_until,
            )
        )
    return out


@router.get(
    "/crowds/predictions",
    response_model=PredictionResponse,
    responses=E,
    operation_id="getCrowdPredictions",
    summary="ROVA Plus: expected crowd by hour and best time to visit",
)
async def predictions(
    session: DB,
    p: PlusUser,
    destination_id: uuid.UUID,
    day: Annotated[str, Query(pattern="^(today|tomorrow)$")] = "today",
) -> PredictionResponse:
    """Only served when a model trained on real history passed hold-out validation; otherwise
    `status = unavailable` with reason `insufficient_history` or `failed_validation`."""
    dest = await session.get(Destination, destination_id)
    if dest is None or not await publication.is_eligible(session, destination_id):
        raise not_found("destination")
    model = await engine.latest_model(session, destination_id)
    if model is None or model.status != "ready":
        reason = "failed_validation" if model and model.status == "failed_validation" else "insufficient_history"
        return PredictionResponse(
            destination_id=destination_id,
            status="unavailable",
            reason=reason,
            method=None,
            holdout_accuracy=None,
            windows=[],
            best_time=None,
            trained_at=model.trained_at if model else None,
        )
    tz = ZoneInfo(dest.timezone) if dest.timezone else UTC
    local_day = utcnow().astimezone(tz).date() + timedelta(days=1 if day == "tomorrow" else 0)
    start = datetime.combine(local_day, time.min, tz).astimezone(UTC)
    rows = await engine.prediction_windows(session, model.id, start, start + timedelta(days=1))
    windows = [
        PredictionWindow(
            window_start=r.window_start,
            window_end=r.window_start + timedelta(minutes=60),
            level=r.level,
            confidence=r.confidence,
        )
        for r in rows
    ]
    return PredictionResponse(
        destination_id=destination_id,
        status="predicted" if windows else "unavailable",
        reason=None if windows else "outside_prediction_horizon",
        method=model.method,
        holdout_accuracy=round(model.holdout_accuracy or 0, 3),
        windows=windows,
        best_time=_best_time(windows),
        trained_at=model.trained_at,
    )


def _best_time(windows: list[PredictionWindow]) -> BestTime | None:
    if not windows:
        return None
    best_rank = min(engine.LEVEL_RANK[w.level] for w in windows)
    best: tuple[int, int] | None = None
    i = 0
    while i < len(windows):
        if engine.LEVEL_RANK[windows[i].level] == best_rank:
            j = i
            while (
                j + 1 < len(windows)
                and engine.LEVEL_RANK[windows[j + 1].level] == best_rank
                and windows[j + 1].window_start == windows[j].window_end
            ):
                j += 1
            if best is None or (j - i) > (best[1] - best[0]):
                best = (i, j)
            i = j + 1
        else:
            i += 1
    assert best is not None
    return BestTime(start=windows[best[0]].window_start, end=windows[best[1]].window_end, level=windows[best[0]].level)


# Provider work still running after its request answered (kept referenced until it has recorded its outcome).
_late: set[asyncio.Task] = set()


def _late_done(task: asyncio.Task) -> None:
    _late.discard(task)
    if not task.cancelled() and task.exception() is not None:
        log.error("quiet_nearby_late_fetch_failed", exc_info=task.exception())


async def _within[T](work: Coroutine[Any, Any, T], deadline: float) -> T | None:
    """The result of `work`, or None if it is not ready by `deadline`. It is never cancelled: a provider call that may
    have been charged must finish and be recorded (its own timeout bounds it)."""
    task = asyncio.create_task(work)
    _late.add(task)
    task.add_done_callback(_late.discard)
    done, _ = await asyncio.wait({task}, timeout=max(deadline - monotonic(), 0))
    if done:
        return task.result()
    task.add_done_callback(_late_done)
    return None


async def drain_late_fetches() -> None:
    """Shutdown and tests: wait until no provider work is left running."""
    while _late:
        await asyncio.wait(set(_late))


async def _fetch_quiet_nearby(
    origin: Destination,
    olat: float,
    olon: float,
    radius_m: int,
    theme: str | None,
    limit: int,
    demand: besttime.Demand,
    user: tuple[float, float] | None,
) -> tuple[CrowdConditionOut, quiet.Candidates, list[QuietAlternative]] | None:
    """The paid path, on its own session because it may outlive the request. None if this origin's hour is taken."""
    async with get_sessionmaker()() as session:
        origin = await session.merge(origin, load=False)  # the request's row, without reading it again
        hour = bt_read.hour_window(utcnow(), bt_read.zone(origin.timezone) or ZoneInfo("UTC"))
        marker = await besttime.claim_hour(session, origin, *hour)
        if marker is None:
            return None
        budget = demand.budget
        assert budget is not None
        joined = False
        try:
            out = await besttime.ensure_fresh(session, origin, demand)
            joined = bool(out.deduplicated)
            origin_crowd = _with_reason((await engine.conditions_for(session, [origin.id]))[origin.id], out)
            found = await quiet.candidates(session, olat, olon, radius_m, origin, user)
            demand.points.update(found.points)
            ranked = await quiet.rank(session, found, radius_m, origin, origin_crowd, theme, 30)
            s = get_settings()
            # Paid enrichment only when the cache offers no verified alternative.
            if s.besttime_live_enabled and all(a.verification == "unverified" for a in ranked):
                # Provider matching needs full entities; ranking used a column projection.
                ents = await discovery.destinations_by_ids(session, [a.destination_id for a in ranked])
                tried, shared = await besttime.enrich(
                    session,
                    [ents[a.destination_id] for a in ranked if a.destination_id in ents],
                    demand,
                    s.besttime_quiet_nearby_max_enrichments,
                )
                joined = joined or shared
                if tried:
                    ranked = await quiet.rank(session, found, radius_m, origin, origin_crowd, theme, 30)
            await session.commit()
            return origin_crowd, found, ranked[:limit]
        finally:
            if budget.spent == 0 and not joined:
                await besttime.release(session, marker)


@router.get(
    "/quiet-nearby",
    response_model=QuietNearbyResponse,
    responses=E,
    operation_id="getQuietNearby",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    summary="Quieter alternatives near a destination or location (free)",
)
async def quiet_nearby(
    request: Request,
    session: DB,
    p: OptionalUser,
    destination_id: uuid.UUID | None = None,
    lat: Annotated[
        float | None,
        Query(
            ge=-90,
            le=90,
            description="With `lon` and no `destination_id`: the point to search around. With `destination_id` and "
            "`lon`: the user's own position, used only to measure `distance_m`; the search stays around the "
            "destination. Send it together with `destination_id` only when it is the user's real position.",
        ),
    ] = None,
    lon: Annotated[float | None, Query(ge=-180, le=180, description="See `lat`.")] = None,
    radius_m: Annotated[int, Query(ge=500, le=50_000)] = 15_000,
    limit: Annotated[int, Query(ge=1, le=30)] = 10,
    fetch: Annotated[
        Literal["cache", "demand"],
        Query(
            description="cache (default): only data ROVA already holds; never triggers a provider request. demand: "
            "the user asked for quieter alternatives to `destination_id`; ROVA may fetch current provider data for it "
            "and a few alternatives (shared by all users, budget-limited). Since 0.11.0 it must be sent explicitly. "
            "Fetching needs a signed-in caller; anonymous requests get cached data. The response arrives within "
            "about 18 seconds: provider data that is not ready by then is left out and cached for later requests."
        ),
    ] = "cache",
) -> QuietNearbyResponse:
    deadline = monotonic() + get_settings().quiet_nearby_deadline_seconds
    origin = None
    origin_crowd = None
    if destination_id:
        row = (
            await session.execute(
                select(Destination, lat_expr(Destination.location), lon_expr(Destination.location))
                # The user named this place: a recommendation hold does not hide it, a reviewed exclusion does.
                .where(Destination.id == destination_id, publication.eligible(), publication.visitor_allowed())
                .options(defer(Destination.boundary))
            )
        ).first()
        if row is None:
            raise not_found("destination")
        origin, olat, olon = row
    elif lat is not None and lon is not None:
        olat, olon = lat, lon
    else:
        raise ApiError(422, "location_required", "Provide destination_id or lat/lon.")
    theme = (await ensure_preferences(session, p.user_id)).travel_theme if p else None
    user = (lat, lon) if origin is not None and lat is not None and lon is not None else None
    alts = found = None
    if origin is not None and fetch == "demand" and p is not None and besttime.configured():
        # The user asked for quieter alternatives to a selected place: a meaningful, single-venue demand. One run per
        # origin per local hour, so retries and other users cannot add to the request's credit cap.
        demand = besttime.Demand(
            trigger="quiet_nearby",
            user_id=p.user_id,
            ip=client_ip(request),
            budget=besttime.CreditBudget(besttime.QUIET_NEARBY_CREDIT_CAP),
            points={origin.id: (olat, olon)},
            deadline=deadline,
        )
        await session.commit()  # hold no connection while waiting
        try:
            fetched = await _within(
                _fetch_quiet_nearby(origin, olat, olon, radius_m, theme, limit, demand, user), demand.deadline
            )
        except Exception:  # noqa: BLE001 - provider enrichment is optional: answer from the cache
            log.exception("quiet_nearby_fetch_failed")
            fetched = None
        if fetched is not None:
            origin_crowd, found, alts = fetched
    if alts is None:
        if origin is not None:
            origin_crowd = (await engine.conditions_for(session, [origin.id]))[origin.id]
        found = await quiet.candidates(session, olat, olon, radius_m, origin, user)
        alts = await quiet.rank(session, found, radius_m, origin, origin_crowd, theme, limit)
    alts = await quiet.with_photos(session, alts)
    # The origin's location and every alternative come from the venue catalogue (OpenStreetMap for most), so the
    # response carries the same `attributions` as the discovery lists (B-31).
    shown = [origin] if origin else []
    by_id = found.destinations
    shown += [by_id[a.destination_id] for a in alts]
    attributions = await discovery.attributions_for(session, shown)
    if any(a.crowd.source == "besttime" for a in alts) or (origin_crowd and origin_crowd.source == "besttime"):
        attributions.append(await besttime.attribution(session))
    await session.commit()
    availability = (
        "no_candidates"
        if not alts
        else "available"
        if any(a.verification != "unverified" for a in alts)
        else "unverified_only"
    )
    as_of = max((a.crowd.as_of for a in alts if a.crowd.as_of), default=None)
    return QuietNearbyResponse(
        origin=GeoPoint(lat=olat, lon=olon),
        origin_destination_id=destination_id,
        origin_crowd=origin_crowd,
        alternatives=alts,
        availability=availability,
        freshness=_fresh(as_of),
        attributions=attributions,
    )


# --- Crowd alerts ----------------------------------------------------------------------------


@router.get(
    "/crowd-alerts",
    response_model=list[AlertSubscription],
    responses=E,
    operation_id="listCrowdAlerts",
    summary="My crowd alert subscriptions",
)
async def list_alerts(p: CurrentUser, session: DB) -> list[AlertSubscription]:
    rows = (
        await session.execute(
            select(CrowdAlertSubscription, Destination.name)
            .join(Destination, Destination.id == CrowdAlertSubscription.destination_id)
            .where(CrowdAlertSubscription.user_id == p.user_id)
            .order_by(CrowdAlertSubscription.created_at)
        )
    ).all()
    return [
        AlertSubscription(
            id=s.id,
            destination_id=s.destination_id,
            destination_name=n,
            trigger_level=s.trigger_level,
            created_at=s.created_at,
            last_notified_at=s.last_notified_at,
        )
        for s, n in rows
    ]


@router.post(
    "/crowd-alerts",
    status_code=201,
    response_model=AlertSubscription,
    responses=E,
    operation_id="createCrowdAlert",
    summary="Opt in to an alert for a destination",
)
async def create_alert(body: AlertCreate, p: CurrentUser, session: DB) -> AlertSubscription:
    """Requires `crowd_alerts` consent. Alerts fire only on valid current evidence, at most once per 3 hours
    per subscription. Maximum 50 subscriptions per user. Creating an existing subscription updates it."""
    if not await has_consent(session, p.user_id, "crowd_alerts"):
        raise forbidden("consent_required", "Crowd alert consent is required.")
    dest = await session.get(Destination, body.destination_id)
    if dest is None or not await publication.is_eligible(session, body.destination_id):
        raise not_found("destination")
    n = await session.scalar(select(func.count()).where(CrowdAlertSubscription.user_id == p.user_id))
    if (n or 0) >= 50:
        raise conflict("alert_limit_reached", "You can follow up to 50 destinations.")
    sub = (
        await session.execute(
            insert(CrowdAlertSubscription)
            .values(user_id=p.user_id, destination_id=body.destination_id, trigger_level=body.trigger_level)
            .on_conflict_do_update(constraint="uq_alert_user_destination", set_={"trigger_level": body.trigger_level})
            .returning(CrowdAlertSubscription)
        )
    ).scalar_one()
    from app.domains.notifications.models import NotificationPreferences

    await session.execute(
        insert(NotificationPreferences)
        .values(user_id=p.user_id, crowd_alerts=True)
        .on_conflict_do_update(index_elements=["user_id"], set_={"crowd_alerts": True})
    )
    await session.commit()
    return AlertSubscription(
        id=sub.id,
        destination_id=sub.destination_id,
        destination_name=dest.name,
        trigger_level=sub.trigger_level,
        created_at=sub.created_at,
        last_notified_at=sub.last_notified_at,
    )


@router.delete("/crowd-alerts/{alert_id}", status_code=204, responses=E, operation_id="deleteCrowdAlert")
async def delete_alert(alert_id: uuid.UUID, p: CurrentUser, session: DB) -> Response:
    sub = await session.get(CrowdAlertSubscription, alert_id)
    if sub is None or sub.user_id != p.user_id:
        raise not_found("alert")
    await session.delete(sub)
    await session.commit()
    return Response(status_code=204)


# --- Ingestion (authorized crowd sources) ------------------------------------------------------


@router.post(
    "/ingest/crowd-readings",
    response_model=ObservationResult,
    responses=E,
    tags=["ingestion"],
    operation_id="ingestCrowdReadings",
    summary="Service: readings from an authorized crowd source",
)
async def ingest_readings(
    body: SourceReadingBatch, session: DB, caller: Annotated[ServiceCaller, Depends(service_scope("ingest:crowd"))]
) -> ObservationResult:
    if caller.data_source_id is None:
        raise forbidden("source_not_bound", "Service key is not bound to a registered crowd data source.")
    now = utcnow()
    ok = bad = 0
    known = set(
        (
            await session.scalars(
                select(Destination.id).where(Destination.id.in_({r.destination_id for r in body.readings}))
            )
        ).all()
    )
    for r in body.readings:
        if r.destination_id not in known or (r.visitor_count is None and r.level is None):
            bad += 1
            continue
        if r.observed_at > now + timedelta(minutes=1) or r.observed_at < now - timedelta(hours=6):
            bad += 1
            continue
        res = await session.execute(
            insert(CrowdSourceReading)
            .values(
                source_id=caller.data_source_id,
                destination_id=r.destination_id,
                observed_at=r.observed_at,
                valid_until=r.observed_at + timedelta(minutes=r.valid_for_minutes),
                visitor_count=r.visitor_count,
                capacity=r.capacity,
                level=r.level,
            )
            .on_conflict_do_nothing()
            .returning(CrowdSourceReading.id)
        )
        if res.scalar_one_or_none() is None:
            bad += 1
        else:
            ok += 1
    await session.commit()
    return ObservationResult(accepted=ok, discarded=bad)
