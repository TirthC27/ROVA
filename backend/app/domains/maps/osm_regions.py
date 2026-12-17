"""Import authorized OSM administrative boundaries (ODbL) as places + offline-map regions.

Source: Nominatim `lookup` (OpenStreetMap data, © OpenStreetMap contributors, ODbL 1.0). Usage policy:
max 1 request/second, identifying User-Agent, no bulk use. Each boundary is one request; any region can
be added the same way (Goa is the first validation region).
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import DataSource
from app.domains.discovery.models import Place
from app.domains.maps.models import MapRegion

NOMINATIM = "https://nominatim.openstreetmap.org/lookup"
USER_AGENT = "ROVA-backend/0.1 (https://github.com/TirthC27/ROVA; boundary import)"
OSM_SOURCE = dict(
    key="osm-boundaries",
    name="OpenStreetMap",
    kind="boundaries",
    license_name="ODbL 1.0",
    license_url="https://opendatacommons.org/licenses/odbl/1-0/",
    attribution_text="© OpenStreetMap contributors",
    terms_url="https://www.openstreetmap.org/copyright",
)


@dataclass(frozen=True)
class RegionSpec:
    osm_relation: int
    slug: str
    name: str
    kind: str  # state | district
    country_code: str


# First validation region. Districts per current OSM (Goa has three since 2025: North Goa, South Goa, Kushavati).
GOA = [
    RegionSpec(11251493, "goa", "Goa", "state", "IN"),
    RegionSpec(1997193, "north-goa", "North Goa", "district", "IN"),
    RegionSpec(1997194, "south-goa", "South Goa", "district", "IN"),
    RegionSpec(20712447, "kushavati", "Kushavati", "district", "IN"),
]
REGIONS = {"goa": GOA}


async def fetch_boundaries(specs: list[RegionSpec], client: httpx.AsyncClient) -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    for spec in specs:
        r = await client.get(
            NOMINATIM, params={"osm_ids": f"R{spec.osm_relation}", "format": "jsonv2", "polygon_geojson": 1}
        )
        r.raise_for_status()
        rows = r.json()
        if not rows or rows[0].get("geojson", {}).get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError(f"OSM relation {spec.osm_relation} has no polygon")
        out[spec.osm_relation] = rows[0]["geojson"]
        await asyncio.sleep(1.1)  # Nominatim usage policy
    return out


async def upsert_regions(
    session: AsyncSession, specs: list[RegionSpec], geojson: dict[int, dict[str, Any]]
) -> dict[str, Any]:
    """Create/refresh Place + MapRegion rows. Returns {slug: place_id}."""
    await session.execute(insert(DataSource).values(**OSM_SOURCE).on_conflict_do_nothing())
    src = await session.scalar(select(DataSource.id).where(DataSource.key == OSM_SOURCE["key"]))
    ids: dict[str, Any] = {}
    for spec in specs:
        g = json.dumps(geojson[spec.osm_relation])
        geom = func.ST_Multi(func.ST_MakeValid(func.ST_SetSRID(func.ST_GeomFromGeoJSON(g), 4326)))
        boundary = func.geography(func.ST_CollectionExtract(geom, 3))
        centre = func.geography(func.ST_PointOnSurface(func.ST_CollectionExtract(geom, 3)))
        envelope = func.geography(func.ST_Envelope(func.ST_CollectionExtract(geom, 3)))
        values = dict(
            kind=spec.kind,
            name=spec.name,
            admin_name="Goa" if spec.kind == "district" else None,
            country_code=spec.country_code,
            location=centre,
            boundary=boundary,
            source_id=src,
            source_ref=f"relation/{spec.osm_relation}",
        )
        pid = (
            await session.execute(
                insert(Place)
                .values(**values)
                .on_conflict_do_update(
                    constraint="uq_places_source_ref", set_={k: v for k, v in values.items() if k != "source_ref"}
                )
                .returning(Place.id)
            )
        ).scalar_one()
        ids[spec.slug] = pid
        rvalues = dict(
            name=spec.name,
            kind=spec.kind,
            country_code=spec.country_code,
            place_id=pid,
            boundary=boundary,
            bounds=envelope,
            boundary_quality="osm",
            boundary_source_id=src,
        )
        await session.execute(
            insert(MapRegion)
            .values(slug=spec.slug, **rvalues)
            .on_conflict_do_update(index_elements=["slug"], set_=rvalues)
        )
    return ids


async def import_region(session: AsyncSession, key: str, client: httpx.AsyncClient | None = None) -> dict[str, Any]:
    specs = REGIONS[key]
    own = client is None
    client = client or httpx.AsyncClient(timeout=60, headers={"User-Agent": USER_AGENT})
    try:
        geo = await fetch_boundaries(specs, client)
    finally:
        if own:
            await client.aclose()
    return await upsert_regions(session, specs, geo)
