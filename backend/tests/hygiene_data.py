"""TEST-ONLY synthetic geography for the catalogue hygiene tests."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.discovery.models import Destination, DestinationOsmRef, LaunchArea, Place
from tests import factories as f


def box(lon: float, lat: float, half: float) -> str:
    return rectangle(lon - half, lat - half, lon + half, lat + half)


def rectangle(west: float, south: float, east: float, north: float) -> str:
    return f"MULTIPOLYGON((({west} {south},{east} {south},{east} {north},{west} {north},{west} {south})))"


async def destination(
    s: AsyncSession,
    name: str,
    lat: float,
    lon: float,
    category: str = "beach",
    *,
    boundary: str | None = None,
    **values: object,
) -> uuid.UUID:
    d = Destination(
        name=name,
        category=category,
        location=f"SRID=4326;POINT({lon} {lat})",
        country_code="IN",
        source_id=await f.source(s),
        source_ref=values.pop("source_ref", f"test:{uuid.uuid4()}"),
        **values,
    )
    if boundary:
        d.boundary, d.boundary_type, d.boundary_confidence = f"SRID=4326;{boundary}", "mapped", "high"
    s.add(d)
    await s.commit()
    return d.id


async def state(s: AsyncSession, name: str, boundary: str, kind: str = "state") -> None:
    s.add(
        Place(
            kind=kind,
            name=name,
            country_code="IN",
            location="SRID=4326;POINT(70.1 10.1)",
            boundary=f"SRID=4326;{boundary}",
            source_id=await f.source(s, "test-places", "places"),
            source_ref=f"test:{uuid.uuid4()}",
        )
    )
    await s.commit()


async def launch_area(
    s: AsyncSession,
    code: str,
    *,
    country: str = "IN",
    center: tuple[float, float] | None = None,
    radius_m: int | None = None,
    boundary: str | None = None,
) -> None:
    s.add(
        LaunchArea(
            code=code,
            name=code,
            country_code=country,
            center=f"SRID=4326;POINT({center[1]} {center[0]})" if center else None,
            radius_m=radius_m,
            boundary=f"SRID=4326;{boundary}" if boundary else None,
        )
    )
    await s.commit()


async def osm_ref(s: AsyncSession, osm_type: str, osm_id: int, destination_id: uuid.UUID) -> None:
    s.add(DestinationOsmRef(osm_type=osm_type, osm_id=osm_id, destination_id=destination_id, role="merged"))
    await s.commit()
