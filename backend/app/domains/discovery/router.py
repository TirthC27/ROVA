from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Header, Query, Request, Response
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.deps import DB, OPTIONAL_AUTH_OPENAPI, OptionalUser, PlusUser
from app.core.errors import ApiError, ErrorResponse, FieldError, not_found
from app.core.geo import parse_bbox, validate_radius
from app.core.ratelimit import Limit as RateLimit
from app.core.ratelimit import client_ip, enforce
from app.core.schemas import (
    Availability,
    GeoPoint,
    cursor_float,
    cursor_int,
    cursor_uuid,
    decode_cursor,
    encode_cursor,
)
from app.domains.billing.service import has_active_plus
from app.domains.discovery import geofences, publication, service
from app.domains.discovery.models import DestinationCategory
from app.domains.discovery.schemas import (
    DestinationBoundary,
    DestinationDetail,
    DestinationPage,
    ExploreResponse,
    ExploreSection,
    GeofenceCellResponse,
    PlaceRef,
    SearchResponse,
    SearchResult,
)
from app.domains.users.service import ensure_preferences

router = APIRouter(tags=["explore"])
E = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}

Lat = Annotated[float | None, Query(ge=-90, le=90, description="WGS84 latitude of the user or map centre")]
Lon = Annotated[float | None, Query(ge=-180, le=180)]
Radius = Annotated[int, Query(ge=50, le=50_000, description="Search radius in metres")]
Limit = Annotated[int, Query(ge=1, le=50)]


def _need_point(lat: float | None, lon: float | None) -> tuple[float, float]:
    if lat is None or lon is None:
        raise ApiError(
            422,
            "location_required",
            "lat and lon are required.",
            [FieldError(field="lat", code="missing", message="lat and lon are required together")],
        )
    return lat, lon


async def _resolve_origin(session: DB, lat: float | None, lon: float | None, place_id: uuid.UUID | None):  # noqa: ANN202
    if place_id:
        pc = await service.place_center(session, place_id)
        if pc is None:
            raise not_found("place")
        return pc[1], pc[2], pc[0]
    if lat is not None and lon is not None:
        return lat, lon, None
    if (lat is None) != (lon is None):
        _need_point(lat, lon)
    return None, None, None


@router.get(
    "/explore",
    response_model=ExploreResponse,
    responses=E,
    operation_id="getExplore",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    summary="Explore home: Nearby Favourites and discovery around a location or place",
)
async def explore(
    session: DB,
    p: OptionalUser,
    lat: Lat = None,
    lon: Lon = None,
    place_id: uuid.UUID | None = None,
    radius_m: Radius = 25_000,
    limit: Limit = 20,
) -> ExploreResponse:
    """Location is never assumed. Without `lat`/`lon` or `place_id` the sections are returned empty with
    `availability.reason = location_not_provided` so the app can show its location-permission state."""
    validate_radius(radius_m)
    olat, olon, place = await _resolve_origin(session, lat, lon, place_id)
    plus = bool(p and await has_active_plus(session, p.user_id))
    gems = "available" if plus else "plus_required"
    if olat is None:
        none = Availability(status="unavailable", reason="location_not_provided")
        return ExploreResponse(
            origin=None,
            place=None,
            hidden_gems=gems,
            freshness=service.freshness(),
            sections=[
                ExploreSection(
                    key="nearby_favourites",
                    title="Nearby Favourites",
                    ranking_basis="community_favourites",
                    availability=none,
                    items=[],
                ),
                ExploreSection(key="discover", title="Discover", ranking_basis="distance", availability=none, items=[]),
            ],
        )
    rows = await service.nearby(session, olat, olon, radius_m, 200)
    counts = await service.favourite_counts(session, [r[0].id for r in rows], get_settings().community_min_cohort)
    fav_rows = sorted([r for r in rows if r[0].id in counts], key=lambda r: (-counts[r[0].id], r[3]))[:limit]
    fav = ExploreSection(
        key="nearby_favourites",
        title="Nearby Favourites",
        ranking_basis="community_favourites",
        availability=Availability(status="available")
        if fav_rows
        else Availability(status="unavailable", reason="insufficient_community_signal"),
        items=await service.summaries(session, fav_rows),
    )

    theme = None
    if p:
        theme = (await ensure_preferences(session, p.user_id)).travel_theme
    basis: Literal["distance", "theme_then_distance"] = "distance"
    disc_rows = rows
    if theme:
        cats = await service.category_map(session)
        disc_rows = sorted(rows, key=lambda r: (cats[r[0].category].theme != theme, r[3]))
        basis = "theme_then_distance"
    disc_rows = [r for r in disc_rows if r[0].id not in {f[0].id for f in fav_rows}][:limit]
    disc = ExploreSection(
        key="discover",
        title="Discover",
        ranking_basis=basis,
        availability=Availability(status="available")
        if disc_rows
        else Availability(status="unavailable", reason="no_destinations_in_area"),
        items=await service.summaries(session, disc_rows),
    )
    attributions = await service.attributions_for(
        session, [r[0] for r in (*fav_rows, *disc_rows)], place_ids=[place.id] if place else []
    )
    await session.commit()
    return ExploreResponse(
        origin=GeoPoint(lat=olat, lon=olon),
        place=PlaceRef(
            id=place.id, name=place.name, admin_name=place.admin_name, country_code=place.country_code, kind=place.kind
        )
        if place
        else None,
        sections=[fav, disc],
        hidden_gems=gems,
        freshness=service.freshness(),
        attributions=attributions,
    )


@router.get(
    "/explore/hidden-gems",
    response_model=DestinationPage,
    responses=E,
    operation_id="getHiddenGems",
    summary="ROVA Plus: curated Hidden Gems near a location",
)
async def hidden_gems(
    session: DB,
    p: PlusUser,
    lat: Lat = None,
    lon: Lon = None,
    radius_m: Radius = 50_000,
    limit: Limit = 20,
    cursor: str | None = None,
) -> DestinationPage:
    lat, lon = _need_point(lat, lon)
    c = decode_cursor(cursor)
    rows = await service.nearby(
        session,
        lat,
        lon,
        radius_m,
        limit + 1,
        (cursor_float(c, "d"), str(cursor_uuid(c))) if c else None,
        hidden_gems_only=True,
    )
    return await _page(session, rows, limit)


async def _page(session: DB, rows: list, limit: int) -> DestinationPage:
    """rows: (Destination, lat, lon, distance[, order_distance]); the cursor uses the ordering distance."""
    nxt = None
    if len(rows) > limit:
        rows = rows[:limit]
        last = rows[-1]
        nxt = encode_cursor({"d": last[4] if len(last) > 4 else last[3], "id": str(last[0].id)})
    return DestinationPage(
        items=await service.summaries(session, [r[:4] for r in rows]),
        next_cursor=nxt,
        freshness=service.freshness(),
        attributions=await service.attributions_for(session, [r[0] for r in rows]),
    )


@router.get(
    "/destinations",
    response_model=DestinationPage,
    responses=E,
    operation_id="listDestinations",
    summary="Destinations near a point or inside a map viewport (bbox), nearest first",
)
async def list_destinations(
    session: DB,
    lat: Lat = None,
    lon: Lon = None,
    radius_m: Radius = 10_000,
    category: Annotated[list[str] | None, Query()] = None,
    bbox: Annotated[
        str | None,
        Query(
            description="Map viewport `min_lon,min_lat,max_lon,max_lat` (at most 4 deg², no antimeridian "
            "crossing). Replaces the radius filter. Results are ordered by distance from lat/lon when given, "
            "otherwise from the box centre; distance_m is only reported when lat/lon are given."
        ),
    ] = None,
    limit: Limit = 20,
    cursor: str | None = None,
) -> DestinationPage:
    """Point mode needs `lat` and `lon` (`radius_m` 50-50,000). Viewport mode needs `bbox`. Both use the GiST
    index on `destinations.location`. Items carry `boundary_type`; polygons are served only by
    GET /destinations/{id}/boundary."""
    if bbox is None:
        lat, lon = _need_point(lat, lon)
    elif (lat is None) != (lon is None):
        _need_point(lat, lon)
    if category:
        known = set((await session.scalars(select(DestinationCategory.code))).all())
        bad = [c for c in category if c not in known]
        if bad:
            raise ApiError(
                422,
                "validation_failed",
                "Unknown category.",
                [FieldError(field="category", code="unknown", message=", ".join(bad))],
            )
    c = decode_cursor(cursor)
    after = (cursor_float(c, "d"), str(cursor_uuid(c))) if c else None
    if bbox is not None:
        b = parse_bbox(bbox)
        has_point = lat is not None and lon is not None
        olat, olon = (lat, lon) if has_point else ((b[1] + b[3]) / 2, (b[0] + b[2]) / 2)
        rows = await service.nearby(
            session, olat, olon, radius_m, limit + 1, after, categories=category, bbox=b, report_distance=has_point
        )
    else:
        assert lat is not None and lon is not None
        rows = await service.nearby(session, lat, lon, radius_m, limit + 1, after, categories=category)
    return await _page(session, rows, limit)


def _accepts_gzip(accept_encoding: str) -> bool:
    for item in accept_encoding.lower().split(","):
        coding, _, params = item.partition(";")
        if coding.strip() == "gzip":
            return params.replace(" ", "") not in ("q=0", "q=0.0", "q=0.00", "q=0.000")
    return False


@router.get(
    "/geofences",
    response_model=GeofenceCellResponse,
    responses={
        304: {"description": "Not modified (If-None-Match matched the current ETag)."},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    operation_id="getGeofenceCell",
    summary="Eligible venue boundaries of one coarse grid cell, for on-device presence detection",
)
async def get_geofence_cell(
    cell: Annotated[
        str,
        Query(
            pattern=r"^g1:(0|[1-9]\d{0,2}|1[0-7]\d{2}):(0|[1-9]\d{0,2}|[12]\d{3}|3[0-5]\d{2})$",
            description="0.1 degree grid cell `g1:{floor((lat+90)*10)}:{floor((lon+180)*10)}`, computed on the device.",
        ),
    ],
    request: Request,
    session: DB,
    if_none_match: Annotated[str | None, Header()] = None,
) -> Response:
    """Public: send no `Authorization` header. The server receives a cell id (about 11 km), never a position. A
    venue belongs to the cell containing its representative point. The response carries `ETag` and
    `Cache-Control: public, max-age=86400`; revalidate with `If-None-Match`. Point-only, sensitive, disabled and
    oversized venues are not returned. Limit: 600 requests per IP per hour.

    The `Date` header of a cached copy (any response carrying `Age`, or one served from a local cache) may be stale:
    do not derive a clock offset from it. Prefer `server_time` from presence responses."""
    await enforce(RateLimit("geofence_cell", get_settings().geofence_cell_rate_per_hour, 3600), client_ip(request))
    payload = await geofences.cell_payload(session, cell)
    gzipped = _accepts_gzip(request.headers.get("accept-encoding", ""))
    headers = {
        # The compressed representation gets the weak form of the same validator.
        "ETag": f"W/{payload.etag}" if gzipped else payload.etag,
        # With the publication filter on, every reuse is revalidated, so a withdrawn venue is not served from a cache.
        "Cache-Control": "public, no-cache" if publication.publication_filter_enabled() else "public, max-age=86400",
        "Vary": "Accept-Encoding",
    }
    if if_none_match and any(t.strip().removeprefix("W/") in (payload.etag, "*") for t in if_none_match.split(",")):
        return Response(status_code=304, headers=headers)
    if gzipped:
        headers["Content-Encoding"] = "gzip"
    return Response(payload.gzipped if gzipped else payload.body, media_type="application/json", headers=headers)


@router.get(
    "/destinations/{destination_id}/boundary",
    response_model=DestinationBoundary,
    responses={**E, 304: {"description": "Not modified (If-None-Match matched the current ETag)."}},
    operation_id="getDestinationBoundary",
    summary="Destination boundary geometry (GeoJSON) with classification, confidence and provenance",
)
async def get_destination_boundary(
    destination_id: uuid.UUID,
    session: DB,
    response: Response,
    detail: Literal["simplified", "full"] = "simplified",
    tolerance_m: Annotated[float, Query(ge=0.5, le=1000, description="Simplification tolerance, metres")] = 5.0,
) -> DestinationBoundary:
    """`simplified` (default) is meant for mobile display; `full` returns the stored source geometry. A
    `boundary.type` of `none` returns `geometry: null`: the venue is point-only and no shape is invented.

    Since 0.14.0: `Cache-Control: public, max-age=3600` and a weak `ETag`; revalidate with `If-None-Match` (304).
    Boundaries change only with a catalogue refresh and hold no personal data."""
    b = await service.destination_boundary(session, destination_id, detail, tolerance_m)
    if b is None:
        raise not_found("destination")
    response.headers["Cache-Control"] = (
        "public, no-cache" if publication.publication_filter_enabled() else f"public, max-age={BOUNDARY_MAX_AGE}"
    )
    return b


@router.get(
    "/destinations/{destination_id}",
    response_model=DestinationDetail,
    responses={**E, 304: {"description": "Not modified (If-None-Match matched the current ETag)."}},
    operation_id="getDestination",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    summary="Destination details with photos, hours, crowd and related",
)
async def get_destination(
    destination_id: uuid.UUID, session: DB, p: OptionalUser, response: Response
) -> DestinationDetail:
    """Since 0.14.0: `Cache-Control: private, max-age=N, must-revalidate` and a weak `ETag`; revalidate with
    `If-None-Match` (304). N is at most 300 s and never beyond the earliest `valid_until` of any crowd condition in the
    response (`no-cache` when one has already expired), so a cached copy never outlives its crowd data. `private`
    because `in_wishlist` depends on the caller; `Vary: Authorization`."""
    d = await service.destination_detail(session, destination_id, p.user_id if p else None)
    if d is None:
        raise not_found("destination")
    response.headers["Cache-Control"] = detail_cache_control(d)
    response.headers["Vary"] = "Authorization"
    return d


BOUNDARY_MAX_AGE = 3600


def detail_cache_control(d: DestinationDetail, now: datetime | None = None) -> str:
    if publication.publication_filter_enabled():
        return "private, no-cache"  # revalidate every time: a withdrawn destination must not outlive the withdrawal
    now = now or utcnow()
    limit = float(service.DISCOVERY_MAX_AGE)
    for c in [d.crowd, *(r.crowd for r in d.related)]:
        if c is not None and c.valid_until is not None:
            limit = min(limit, (c.valid_until - now).total_seconds())
            if c.typical is not None and c.typical.valid_until is not None:
                limit = min(limit, (c.typical.valid_until - now).total_seconds())
    if limit < 1:
        return "private, no-cache"
    return f"private, max-age={int(limit)}, must-revalidate"


@router.get(
    "/search",
    response_model=SearchResponse,
    responses=E,
    operation_id="search",
    summary="Search cities/places and destinations by name",
)
async def search(
    session: DB,
    q: Annotated[str, Query(min_length=2, max_length=80)],
    lat: Lat = None,
    lon: Lon = None,
    type: Literal["all", "place", "destination"] = "all",
    limit: Limit = 20,
    cursor: str | None = None,
) -> SearchResponse:
    """Coordinates are optional and only used to boost nearby results; nothing is assumed without them."""
    if "\x00" in q:  # PostgreSQL text cannot hold NUL; reject here, not as a 500 (Sprint 4.5 E-02)
        raise ApiError(422, "validation_failed", "Search text contains an invalid character.")
    c = decode_cursor(cursor)
    offset = cursor_int(c, "o") if c else 0
    if offset > 200:
        raise ApiError(400, "invalid_cursor", "Search pagination is limited to 200 results.")
    found = await service.search(session, q, lat, lon, type, limit + 1, offset)
    more = len(found) > limit
    found = found[:limit]
    dest_rows = [r for kind, r, _ in found if kind == "destination"]
    dsum = {s.id: s for s in await service.summaries(session, [r[:4] for r in dest_rows])}
    items = []
    for kind, r, score in found:
        if kind == "place":
            pl = r[0]
            items.append(
                SearchResult(
                    type="place",
                    place=PlaceRef(
                        id=pl.id, name=pl.name, admin_name=pl.admin_name, country_code=pl.country_code, kind=pl.kind
                    ),
                    location=GeoPoint(lat=r[1], lon=r[2]),
                    score=round(score, 4),
                )
            )
        else:
            s = dsum[r[0].id]
            items.append(SearchResult(type="destination", destination=s, location=s.location, score=round(score, 4)))
    attributions = await service.attributions_for(
        session, [r[0] for r in dest_rows], places=[r[0] for kind, r, _ in found if kind == "place"]
    )
    return SearchResponse(
        query=q,
        items=items,
        next_cursor=encode_cursor({"o": offset + limit}) if more else None,
        attributions=attributions,
    )
