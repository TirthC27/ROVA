"""Venue presence eligibility and regional geofence delivery (Sprint 3).

One SQL predicate decides which venues are delivered to devices and which venues presence ingestion accepts.
The server receives a coarse grid cell id (about 11 km) or a venue id, never a device position.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import uuid
from collections import OrderedDict
from typing import Any, NamedTuple

from sqlalchemy import TextClause, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.models import DataSource
from app.core.schemas import GeoPoint
from app.domains.discovery import publication
from app.domains.discovery.osm_ingestion import OSM_SOURCE
from app.domains.discovery.schemas import GeofenceCellResponse, GeofenceVenue, MonitoringCircle, PresencePolicy
from app.domains.discovery.service import _osm_source, attribution

CELL_PAD_DEG = 0.001  # covers the difference between geography (great circle) and grid (parallel) cell edges
METRES_PER_DEGREE = 111_320
FULL_GEOMETRY_MAX_POINTS = 64

# Cheap column filters come first; the radius cut walks every vertex and is applied to the survivors.
_ELIGIBLE = """
    d.status = 'active' AND d.crowd_contribution_eligible
    AND (d.boundary_type = 'mapped' AND d.boundary_confidence IN ('high', 'medium')
         OR d.boundary_type = 'associated' AND d.boundary_confidence = 'medium' AND CAST(:associated AS boolean))
    AND ST_IsValid(d.boundary::geometry)
    AND d.category <> ALL(CAST(:disabled_categories AS text[]))
    AND d.id <> ALL(CAST(:disabled_ids AS uuid[]))
"""
# Greatest geodesic distance from the centroid to any vertex, plus 50 m, at least 100 m. The farthest vertex is on
# the convex hull, so only hull vertices are measured. OFFSET 0 keeps the centroid and hull computed once per venue.
_RADIUS_M = """
    greatest(100, ceil((SELECT max(ST_Distance(h.c, dp.geom::geography))
                        FROM (SELECT ST_Centroid(d.boundary::geometry)::geography AS c,
                                     ST_ConvexHull(d.boundary::geometry) AS hull OFFSET 0) AS h,
                             ST_DumpPoints(h.hull) AS dp)) + 50)
"""
_VERSION = "left(md5(ST_AsBinary(d.boundary)), 16)"


def _eligible_sql() -> str:
    """`_ELIGIBLE` plus the publication condition. Only used while the publication filter is on."""
    return f"{publication.eligible_sql('d')} AND {_ELIGIBLE}"


def _venue_sql(eligible: str) -> TextClause:
    return text(f"""
    SELECT CASE WHEN {eligible} THEN {_RADIUS_M} <= :max_radius ELSE false END AS eligible,
           {_VERSION} AS boundary_version
    FROM destinations d WHERE d.id = :venue_id
""")  # noqa: S608 - module constants only; values are bound


def _cell_sql(eligible: str) -> TextClause:
    return text(f"""
    WITH candidates AS MATERIALIZED (
        SELECT d.id, d.category, d.boundary_type, d.boundary_confidence, {_VERSION} AS boundary_version,
               ST_Y(d.location::geometry) AS lat, ST_X(d.location::geometry) AS lon,
               d.boundary::geometry AS g, ST_Centroid(d.boundary::geometry) AS c, {_RADIUS_M} AS radius_m
        FROM destinations d
        WHERE ST_Intersects(d.location,
                            ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326)::geography)
          AND floor((ST_Y(d.location::geometry) + 90) * 10) = :cell_lat
          AND floor((ST_X(d.location::geometry) + 180) * 10) = :cell_lon
          AND {eligible}
    ), page AS (
        SELECT * FROM candidates WHERE radius_m <= :max_radius ORDER BY id LIMIT :row_limit
    )
    SELECT p.id, p.category, p.boundary_type, p.boundary_confidence, p.boundary_version, p.lat, p.lon,
           ST_Y(p.c) AS center_lat, ST_X(p.c) AS center_lon, p.radius_m,
           -- The intersection keeps a simplified outline from ever covering ground outside the stored one.
           ST_AsGeoJSON(CASE WHEN s.g IS NOT NULL AND NOT ST_IsEmpty(s.g) AND ST_NPoints(s.g) < ST_NPoints(p.g)
                             THEN s.g ELSE p.g END, 6) AS geometry
    FROM page p
    LEFT JOIN LATERAL (
        SELECT ST_Multi(ST_CollectionExtract(
                   ST_Intersection(ST_SimplifyPreserveTopology(p.g, :tolerance_deg), p.g), 3)) AS g
        WHERE ST_NPoints(p.g) > {FULL_GEOMETRY_MAX_POINTS}
    ) s ON true
    ORDER BY p.id
""")  # noqa: S608 - module constants only; values are bound


_VENUE_SQL = _venue_sql(_ELIGIBLE)
CELL_SQL = _cell_sql(_ELIGIBLE)


# Changes whenever a row that a cell body is built from is added, updated or removed (xmin is the row version).
FINGERPRINT_SQL = text("""
    SELECT md5(coalesce(string_agg(d.id::text || ':' || d.xmin::text, ',' ORDER BY d.id), ''))
           || coalesce((SELECT s.xmin::text FROM data_sources s WHERE s.key = :source_key), '')
    FROM destinations d
    WHERE ST_Intersects(d.location, ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326)::geography)
""")
# With the publication filter on, publishing or withdrawing a venue changes the fingerprint too.
PUBLISHED_FINGERPRINT_SQL = text("""
    SELECT md5(coalesce(string_agg(d.id::text || ':' || d.xmin::text || ':' || coalesce(dp.xmin::text, ''), ','
                                   ORDER BY d.id), ''))
           || coalesce((SELECT s.xmin::text FROM data_sources s WHERE s.key = :source_key), '')
    FROM destinations d LEFT JOIN destination_publication dp ON dp.destination_id = d.id
    WHERE ST_Intersects(d.location, ST_MakeEnvelope(:min_lon, :min_lat, :max_lon, :max_lat, 4326)::geography)
""")


class CellPayload(NamedTuple):
    body: bytes
    gzipped: bytes
    etag: str  # quoted strong validator of `body`


CELL_CACHE_MAX_BYTES = 32 * 1024 * 1024  # per process; the densest catalogue cell takes about 1.3 MB
_cell_cache: OrderedDict[str, tuple[tuple[str, ...], CellPayload]] = OrderedDict()


def _eligibility_params() -> dict[str, Any]:
    s = get_settings()
    return {
        "associated": s.presence_associated_enabled,
        "disabled_categories": s.presence_disabled_categories,
        "disabled_ids": s.presence_disabled_venue_ids,
        "max_radius": s.presence_max_monitor_radius_m,
    }


async def venue_eligibility(session: AsyncSession, venue_id: uuid.UUID) -> tuple[bool, str | None] | None:
    """(eligible, current boundary version), or None when the venue does not exist."""
    query = _venue_sql(_eligible_sql()) if publication.publication_filter_enabled() else _VENUE_SQL
    row = (await session.execute(query, {**_eligibility_params(), "venue_id": venue_id})).first()
    return None if row is None else (bool(row.eligible), row.boundary_version)


def cell_params(cell: str) -> dict[str, Any]:
    """Bind parameters for CELL_SQL from a `g1:A:B` id (format validated by the route)."""
    _, a, b = cell.split(":")
    cell_lat, cell_lon = int(a), int(b)
    lat, lon = cell_lat / 10 - 90, cell_lon / 10 - 180
    s = get_settings()
    return {
        **_eligibility_params(),
        "cell_lat": cell_lat,
        "cell_lon": cell_lon,
        "min_lat": max(-90.0, lat - CELL_PAD_DEG),
        "max_lat": min(90.0, lat + 0.1 + CELL_PAD_DEG),
        "min_lon": max(-180.0, lon - CELL_PAD_DEG),
        "max_lon": min(180.0, lon + 0.1 + CELL_PAD_DEG),
        "tolerance_deg": s.presence_geometry_tolerance_m / METRES_PER_DEGREE,
        "row_limit": s.presence_cell_max_venues + 1,
    }


def _policy() -> PresencePolicy:
    s = get_settings()
    return PresencePolicy(
        min_dwell_seconds=s.presence_min_dwell_seconds,
        heartbeat_interval_seconds=s.presence_heartbeat_seconds,
        fresh_window_seconds=s.presence_fresh_seconds,
        expiry_grace_seconds=s.presence_grace_seconds,
        queue_expiry_seconds=s.presence_queue_expiry_seconds,
        observation_bucket_seconds=s.presence_bucket_seconds,
        max_accuracy_m=s.presence_max_accuracy_m,
    )


def encode_payload(response: GeofenceCellResponse) -> CellPayload:
    body = response.model_dump_json().encode()
    return CellPayload(body, gzip.compress(body, 6, mtime=0), f'"{hashlib.sha256(body).hexdigest()[:32]}"')


async def cell_payload(session: AsyncSession, cell: str) -> CellPayload:
    """The serialized cell, rebuilt only when its rows or the settings it depends on change.

    Every call reads the row fingerprint, so a cached body is never served after a committed change. The
    fingerprint is read before the body: a concurrent commit can only cause one extra rebuild.
    """
    params = cell_params(cell)
    filtered = publication.publication_filter_enabled()
    query = PUBLISHED_FINGERPRINT_SQL if filtered else FINGERPRINT_SQL
    fingerprint = await session.scalar(query, {**params, "source_key": OSM_SOURCE["key"]})
    key = (
        str(fingerprint),
        repr(params),
        _policy().model_dump_json(),
        get_settings().open_data_url or "",
        str(filtered),
    )
    cached = _cell_cache.get(cell)
    if cached and cached[0] == key:
        _cell_cache.move_to_end(cell)
        return cached[1]
    payload = encode_payload(await cell_response(session, cell))
    _cell_cache[cell] = (key, payload)
    _cell_cache.move_to_end(cell)
    while sum(len(p.body) + len(p.gzipped) for _, p in _cell_cache.values()) > CELL_CACHE_MAX_BYTES:
        _cell_cache.popitem(last=False)
    return payload


async def cell_response(session: AsyncSession, cell: str) -> GeofenceCellResponse:
    s = get_settings()
    query = _cell_sql(_eligible_sql()) if publication.publication_filter_enabled() else CELL_SQL
    rows = (await session.execute(query, cell_params(cell))).all()
    osm = await _osm_source(session) or DataSource(**OSM_SOURCE)
    return GeofenceCellResponse(
        cell=cell,
        venues=[
            GeofenceVenue(
                venue_id=r.id,
                category=r.category,
                location=GeoPoint(lat=r.lat, lon=r.lon),
                geometry=json.loads(r.geometry),
                boundary_type=r.boundary_type,
                boundary_confidence=r.boundary_confidence,
                boundary_version=r.boundary_version,
                contribution_eligible=True,
                monitoring=MonitoringCircle(
                    center=GeoPoint(lat=r.center_lat, lon=r.center_lon), radius_m=int(r.radius_m)
                ),
            )
            for r in rows[: s.presence_cell_max_venues]
        ],
        truncated=len(rows) > s.presence_cell_max_venues,
        policy=_policy(),
        attributions=[attribution(osm)],
    )
