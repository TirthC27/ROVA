"""Whether a device fix proves a visit to a destination (footprints). The fix is bound, never stored.

The geofence is the destination's boundary when it is usable (the presence rule, `attribution.POLYGON_SQL`),
otherwise the circle of `geofence_radius_m` around its point. The reported position must lie inside it, and a fix
coarser than `presence_max_accuracy_m` counts only when its whole accuracy circle does: accuracy never widens a
geofence. Each destination is judged on its own geofence, so overlapping places can each be verified.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.domains.crowds.attribution import POLYGON_SQL

# margin_m: distance from the fix to the edge of the geofence (the boundary's holes are edges too).
_SQL = text(f"""
    WITH fix AS (SELECT ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS g)
    SELECT CASE WHEN p.polygon THEN ST_Covers(d.boundary::geometry, fix.g)
                ELSE ST_Distance(d.location, fix.g::geography) <= d.geofence_radius_m END AS inside,
           CASE WHEN p.polygon THEN ST_Distance(ST_Boundary(d.boundary::geometry)::geography, fix.g::geography)
                ELSE d.geofence_radius_m - ST_Distance(d.location, fix.g::geography) END AS margin_m
    FROM destinations d CROSS JOIN fix
         CROSS JOIN LATERAL (SELECT ({POLYGON_SQL}) IS TRUE AS polygon) p
    WHERE d.id = :destination_id
""")  # noqa: S608 - module constants only; values are bound


async def fix_is_inside(
    session: AsyncSession, destination_id: uuid.UUID, lat: float, lon: float, accuracy_m: float
) -> bool:
    s = get_settings()
    params = {"destination_id": destination_id, "lat": lat, "lon": lon, "associated": s.presence_associated_enabled}
    row = (await session.execute(_SQL, params)).first()
    return bool(row and row.inside and (accuracy_m <= s.presence_max_accuracy_m or accuracy_m <= row.margin_m))
