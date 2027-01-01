"""Which destinations may take first-party crowd data, and which one a contributed location fix belongs to.
`engine.ingest_observations` calls `destination_for_fix`; the rules for radius, overlap and accuracy live here.

The SQL fragments are shared with `discovery/geofences.py` (venue presence), so both paths exclude the same places.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.domains.discovery import publication
from app.domains.discovery.venues.config import rules

# Who may take first-party crowd data at all, whatever its shape. Sensitive kinds are those of the venue rules
# (`geo_validation.is_sensitive`: sensitive categories and memorials). A reviewed private residence or non-visitor
# place is excluded whatever its publication status.
CONTRIBUTION_SQL = """
    d.crowd_contribution_eligible
    AND d.category <> ALL(CAST(:disabled_categories AS text[]))
    AND NOT (d.category = 'monument' AND d.subcategory IS NOT NULL)
    AND d.id <> ALL(CAST(:disabled_ids AS uuid[]))
    AND NOT EXISTS (SELECT 1 FROM destination_publication vs WHERE vs.destination_id = d.id
                    AND vs.visitor_suitability IN ('private_residence', 'not_visitor'))
"""
# A boundary good enough to decide containment. Points and low-confidence outlines do not qualify.
POLYGON_SQL = """
    (d.boundary_type = 'mapped' AND d.boundary_confidence IN ('high', 'medium')
     OR d.boundary_type = 'associated' AND d.boundary_confidence = 'medium' AND CAST(:associated AS boolean))
    AND ST_IsValid(d.boundary::geometry)
"""
# The app's overlap rule (VenueShape.selectVenue): two containing venues of similar size cannot be told apart.
OVERLAP_AREA_RATIO = 1.5
MAX_GEOFENCE_RADIUS_M = 3000  # the `geofence` check constraint on destinations


def contribution_params() -> dict[str, Any]:
    """Bind parameters of CONTRIBUTION_SQL and POLYGON_SQL."""
    s = get_settings()
    sensitive = [code for code, rule in rules().categories.items() if rule.sensitive]
    return {
        "associated": s.presence_associated_enabled,
        "disabled_categories": [*s.presence_disabled_categories, *sensitive],
        "disabled_ids": s.presence_disabled_venue_ids,
    }


async def contribution_ids(session: AsyncSession, ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    """The subset of `ids` that may take first-party crowd data now."""
    wanted = list(ids)
    if not wanted:
        return set()
    query = text(f"SELECT d.id FROM destinations d WHERE d.id = ANY(CAST(:ids AS uuid[])) AND {CONTRIBUTION_SQL}")  # noqa: S608 - constants only
    return set((await session.execute(query, {**contribution_params(), "ids": wanted})).scalars())


def _candidates_sql() -> str:
    return f"""
    WITH fix AS (SELECT ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS g)
    SELECT d.id, p.polygon, d.geofence_radius_m AS radius_m,
           CASE WHEN p.polygon THEN ST_Area(d.boundary) END AS area_m2,
           -- polygon: distance to its edge (holes included); point: distance to the point
           CASE WHEN p.polygon THEN ST_Distance(ST_Boundary(d.boundary::geometry)::geography, fix.g::geography)
                ELSE ST_Distance(d.location, fix.g::geography) END AS metres
    FROM destinations d CROSS JOIN fix
         CROSS JOIN LATERAL (SELECT ({POLYGON_SQL}) IS TRUE AS polygon) p
    WHERE {publication.eligible_sql("d")} AND {CONTRIBUTION_SQL}
      AND ST_DWithin(d.location, fix.g::geography, :reach_m)
      AND CASE WHEN p.polygon THEN ST_Covers(d.boundary::geometry, fix.g)
               ELSE ST_DWithin(d.location, fix.g::geography, d.geofence_radius_m) END
    """  # noqa: S608 - constants only; values are bound


async def destination_for_fix(session: AsyncSession, lat: float, lon: float, accuracy_m: float) -> uuid.UUID | None:
    """The destination a fix can be credited to, or None when that is uncertain. The fix is not stored.

    A destination with a usable boundary counts only when the boundary holds the fix; one without counts by its
    geofence radius. In both cases the whole accuracy circle must lie inside, as in the app's polygon rule. The
    smallest containing boundary wins over larger ones and over radius circles, unless the next boundary is less than
    OVERLAP_AREA_RATIO times its size. Without a boundary match, two radius circles holding the fix are ambiguous.
    """
    params = {
        **contribution_params(),
        "lat": lat,
        "lon": lon,
        "reach_m": max(2 * get_settings().presence_max_monitor_radius_m, MAX_GEOFENCE_RADIUS_M),
    }
    rows = (await session.execute(text(_candidates_sql()), params)).all()
    polygons = sorted((r for r in rows if r.polygon), key=lambda r: r.area_m2)
    if polygons:
        best = polygons[0]
        ambiguous = len(polygons) > 1 and polygons[1].area_m2 < OVERLAP_AREA_RATIO * best.area_m2
        return None if ambiguous or best.metres < accuracy_m else best.id
    if len(rows) == 1 and rows[0].metres + accuracy_m <= rows[0].radius_m:
        return rows[0].id
    return None
