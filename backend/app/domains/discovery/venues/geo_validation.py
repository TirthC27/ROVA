"""Geographic and category validation of destinations (T05). Checks only: nothing here changes a record.

Points are (latitude, longitude) in Python and (longitude, latitude) in PostGIS. Region membership is decided with
mapped boundary polygons (`places`, launch areas), never with a bounding box. Distances use `geography` (metres).
Nothing here defines a geofence radius.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.discovery.venues.config import rules

# The importer attributes venues this far outside a land boundary to it (beaches, islets; staging.assign_admin).
COASTAL_TOLERANCE_M = 1000
# Destination category codes of migration 0002 that only the Wikidata source uses (no OSM rule maps to them).
WIKIDATA_ONLY_CATEGORIES = frozenset({"hill_station", "river", "forest", "village"})
# Boundary classes that promise a reviewed polygon (DESTINATION_BOUNDARY_STRATEGY.md).
CLASSES_NEEDING_POLYGON = frozenset({"A", "B"})


@dataclass(frozen=True, slots=True)
class Blocker:
    code: str  # stable machine-readable code
    detail: str  # for the operator; no personal data


def coordinate_problems(lat: float, lon: float) -> list[Blocker]:
    """Basic checks of a WGS 84 point given as (latitude, longitude). A swap that stays in range cannot be seen
    here; `location_problems` detects it against the region boundary."""
    if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        if math.isfinite(lat) and math.isfinite(lon) and abs(lon) <= 90 and abs(lat) <= 180:
            return [Blocker("coordinates_swapped", "latitude is out of range; latitude and longitude look swapped")]
        return [Blocker("coordinates_out_of_range", "latitude must be in [-90, 90] and longitude in [-180, 180]")]
    if lat == 0 and lon == 0:
        return [Blocker("coordinates_null_island", "(0, 0) is a placeholder, not a location")]
    return []


def category_problems(category: str) -> list[Blocker]:
    if category in rules().categories or category in WIKIDATA_ONLY_CATEGORIES:
        return []
    return [Blocker("unknown_category", "the category is not a destination category")]


def is_sensitive(category: str, subcategory: str | None = None) -> bool:
    """Whether the venue rules exclude this kind of destination from first-party crowd contribution: a sensitive
    category (religious sites), or a memorial (a monument with a subcategory; plain monuments have none)."""
    known = rules().categories.get(category)
    return bool(known and known.sensitive) or (category == "monument" and subcategory is not None)


# A boundary of the claimed country, or of the claimed state/region, within the coastal tolerance of the point.
_REGION_SQL = text("""
    SELECT p.kind,
           bool_or(ST_DWithin(p.boundary, CAST(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS geography), :tol)),
           bool_or(CAST(:swappable AS boolean) AND ST_DWithin(p.boundary,
               CAST(ST_SetSRID(ST_MakePoint(:swap_lon, :swap_lat), 4326) AS geography), :tol))
    FROM places p
    WHERE p.country_code = :cc AND p.boundary IS NOT NULL
      AND (p.kind = 'country' OR (p.kind = 'state' AND p.name = CAST(:region AS text)))
    GROUP BY p.kind
""")


async def location_problems(
    session: AsyncSession, lat: float, lon: float, country_code: str, admin_region: str | None = None
) -> list[Blocker]:
    """Coordinate checks, then membership of the claimed country and state/region. A level without a stored boundary
    cannot be verified and reports nothing (the recorded geographic check covers it)."""
    if problems := coordinate_problems(lat, lon):
        return problems
    swappable = abs(lon) <= 90
    rows = await session.execute(
        _REGION_SQL,
        {
            "lat": lat,
            "lon": lon,
            "swappable": swappable,
            "swap_lat": lon if swappable else 0.0,
            "swap_lon": lat if swappable else 0.0,
            "cc": country_code,
            "region": admin_region,
            "tol": COASTAL_TOLERANCE_M,
        },
    )
    outside = {kind: swapped for kind, inside, swapped in rows if not inside}
    if any(outside.values()):
        return [Blocker("coordinates_swapped", "outside the region, but inside it with latitude and longitude swapped")]
    codes = {"country": "outside_country", "state": "outside_admin_region"}
    return [
        Blocker(codes[kind], f"the point is not within the mapped {kind} boundary it claims")
        for kind in sorted(outside)
    ]


_GEOMETRY_SQL = text("""
    SELECT b.valid,
           CASE WHEN b.valid THEN ST_Distance(d.boundary, d.location) END
    FROM destinations d
    CROSS JOIN LATERAL (
        SELECT ST_IsValid(CAST(d.boundary AS geometry)) AND NOT ST_IsEmpty(CAST(d.boundary AS geometry)) AS valid
    ) b
    WHERE d.id = :id AND d.boundary IS NOT NULL
""")


async def geometry_problems(
    session: AsyncSession, destination_id: uuid.UUID, boundary_class: str | None = None
) -> list[Blocker]:
    """The stored polygon or multipolygon: valid, consistent with the representative point, and present when the
    boundary class promises one. Point-only destinations are otherwise fine; the boundary is never changed."""
    row = (await session.execute(_GEOMETRY_SQL, {"id": destination_id})).first()
    if row is None:
        if boundary_class in CLASSES_NEEDING_POLYGON:
            return [Blocker("boundary_missing", f"boundary class {boundary_class} needs a mapped polygon")]
        return []
    valid, offset_m = row
    if not valid:
        return [Blocker("boundary_invalid", "the stored boundary is not a valid polygon")]
    # The distance at which the importer still treats two sources as one place.
    tolerance = rules().cross_source_radius_m
    if offset_m > tolerance:
        return [
            Blocker(
                "point_outside_boundary",
                f"the representative point is {offset_m:.0f} m from the mapped boundary (limit {tolerance:.0f} m)",
            )
        ]
    return []


_LAUNCH_AREA_SQL = text("""
    SELECT a.country_code <> d.country_code,
           CASE
             WHEN a.boundary IS NOT NULL THEN
               CASE WHEN ST_IsValid(CAST(a.boundary AS geometry)) THEN ST_Intersects(a.boundary, d.location) END
             WHEN a.center IS NOT NULL AND a.radius_m IS NOT NULL THEN ST_DWithin(a.center, d.location, a.radius_m)
             ELSE true
           END
    FROM destinations d JOIN launch_areas a ON a.code = :code
    WHERE d.id = :id
""")


async def launch_area_problems(session: AsyncSession, destination_id: uuid.UUID, code: str | None) -> list[Blocker]:
    """The curated launch area of the publication record, when one is set. An area without geometry is a label."""
    if code is None:
        return []
    row = (await session.execute(_LAUNCH_AREA_SQL, {"id": destination_id, "code": code})).first()
    if row is None:
        return []
    other_country, inside = row
    if other_country:
        return [Blocker("launch_area_country_mismatch", f"launch area {code} is in another country")]
    if inside is None:
        return [Blocker("launch_area_boundary_invalid", f"the boundary of launch area {code} is not a valid polygon")]
    if not inside:
        return [Blocker("outside_launch_area", f"the point is outside launch area {code}")]
    return []
