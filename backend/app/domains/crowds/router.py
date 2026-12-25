from __future__ import annotations

import uuid
from datetime import UTC, datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.core.db import utcnow
from app.core.deps import DB, CurrentUser, OptionalUser, PlusUser, ServiceCaller, service_scope
from app.core.errors import ApiError, ErrorResponse, FieldError, conflict, forbidden, not_found
from app.core.geo import bbox_envelope, lat_expr, lon_expr, parse_bbox
from app.core.ratelimit import Limit, enforce
from app.core.schemas import Freshness, GeoPoint
from app.domains.crowds import engine, quiet
from app.domains.crowds.models import CrowdAlertSubscription, CrowdCondition, CrowdSourceReading
from app.domains.crowds.schemas import (
    AlertCreate,
    AlertSubscription,
    BestTime,
    ConditionsResponse,
    HeatCell,
    HeatmapResponse,
    ObservationBatch,
    ObservationResult,
    PredictionResponse,
    PredictionWindow,
    QuietNearbyResponse,
    SourceReadingBatch,
)
from app.domains.discovery import service as discovery
from app.domains.discovery.models import Destination
from app.domains.users import location
from app.domains.users.service import ensure_preferences, has_consent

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
    summary="Location fixes for anonymised crowd intelligence (automatic while location is authorized)",
)
async def submit_observations(body: ObservationBatch, p: CurrentUser, session: DB) -> ObservationResult:
    """Requires the unified location authorization (`GET/PUT /me/location-authorization`, status `granted` under
    the current disclosure version); otherwise 403 `location_authorization_required`. There is no separate
    contribution setting. Each fix is matched to a destination geofence and reduced
    to (destination, 15-minute window, per-day keyed contributor hash). Coordinates and user id are not
    stored; unmatched fixes are discarded. Duplicate submissions in the same window are ignored.
    Limit: 60 fixes per user per hour."""
    await enforce(Limit("crowd_obs", 60, 3600), str(p.user_id))
    await location.require_authorized(session, p.user_id)
    return await engine.ingest_observations(session, p.user_id, body)


@router.get(
    "/crowds/conditions",
    response_model=ConditionsResponse,
    responses=E,
    operation_id="getCrowdConditions",
    summary="Current crowd conditions (free)",
)
async def get_conditions(
    session: DB,
    destination_id: Annotated[list[uuid.UUID] | None, Query(max_length=100)] = None,
    bbox: str | None = None,
) -> ConditionsResponse:
    """Pass up to 100 `destination_id` values, or a `bbox` (min_lon,min_lat,max_lon,max_lat). Destinations
    without reliable current evidence are returned as `unavailable` (never as quiet)."""
    if destination_id:
        ids = list(dict.fromkeys(destination_id))
    elif bbox:
        b = parse_bbox(bbox)
        ids = list(
            (
                await session.scalars(
                    select(Destination.id)
                    .where(Destination.status == "active", func.ST_Intersects(Destination.location, bbox_envelope(*b)))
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
    conds = await engine.conditions_for(session, ids)
    as_of = max((c.as_of for c in conds.values() if c.as_of), default=None)
    return ConditionsResponse(items=[conds[i] for i in ids], freshness=_fresh(as_of))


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
                Destination.status == "active",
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
    return HeatmapResponse(cells=cells, freshness=_fresh(max((c.as_of for c, *_ in rows if c.as_of), default=None)))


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
    if dest is None or dest.status != "active":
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


@router.get(
    "/quiet-nearby",
    response_model=QuietNearbyResponse,
    responses=E,
    operation_id="getQuietNearby",
    summary="Quieter alternatives near a destination or location (free)",
)
async def quiet_nearby(
    session: DB,
    p: OptionalUser,
    destination_id: uuid.UUID | None = None,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lon: Annotated[float | None, Query(ge=-180, le=180)] = None,
    radius_m: Annotated[int, Query(ge=500, le=50_000)] = 15_000,
    limit: Annotated[int, Query(ge=1, le=30)] = 10,
) -> QuietNearbyResponse:
    origin = None
    origin_crowd = None
    if destination_id:
        origin = await session.get(Destination, destination_id)
        if origin is None or origin.status != "active":
            raise not_found("destination")
        olat, olon = (
            await session.execute(
                select(lat_expr(Destination.location), lon_expr(Destination.location)).where(
                    Destination.id == destination_id
                )
            )
        ).one()
        origin_crowd = (await engine.conditions_for(session, [destination_id]))[destination_id]
    elif lat is not None and lon is not None:
        olat, olon = lat, lon
    else:
        raise ApiError(422, "location_required", "Provide destination_id or lat/lon.")
    theme = (await ensure_preferences(session, p.user_id)).travel_theme if p else None
    alts = await quiet.rank(session, olat, olon, radius_m, origin, origin_crowd, theme, limit)
    # The origin's location and every alternative come from the venue catalogue (OpenStreetMap for most), so the
    # response carries the same `attributions` as the discovery lists (B-31). rank() loaded these rows into this
    # session, so get() reads them from the identity map.
    shown = [origin] if origin else []
    shown += [d for a in alts if (d := await session.get(Destination, a.destination_id)) is not None]
    attributions = await discovery.attributions_for(session, shown)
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
    if dest is None or dest.status != "active":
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
