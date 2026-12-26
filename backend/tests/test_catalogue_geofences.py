"""Geofence delivery against the restored venue catalogue (Goa and Mumbai). Read-only.

Skipped unless ROVA_CATALOGUE_DATABASE_URL names a database holding the catalogue (docs/backend/DATABASE_RESTORE.md):

    scripts/with_local_pg.sh sh -c 'ROVA_CATALOGUE_DATABASE_URL="$ROVA_DATABASE_URL" uv run pytest -q \
      tests/test_catalogue_geofences.py'
"""

from __future__ import annotations

import json
import os
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.db import get_session
from app.domains.discovery.geofences import venue_eligibility

CATALOGUE = os.environ.get("ROVA_CATALOGUE_DATABASE_URL")
pytestmark = pytest.mark.skipif(not CATALOGUE, reason="ROVA_CATALOGUE_DATABASE_URL (restored catalogue) is not set")

BAGA = uuid.UUID("61945ea9-b0b8-4c42-8ba6-e9cd60bfa64f")
CALANGUTE = uuid.UUID("ab33fed5-fc5d-491d-9846-15890f92fff4")
SNOW_PARK_POINT_ONLY = uuid.UUID("b939c579-2f7e-4267-9ddf-65e9658d6a0b")
MONUMENT_INELIGIBLE = uuid.UUID("a6a049d8-1a8b-4a50-bf9a-f25042912463")
JUHU = uuid.UUID("9828d4bf-a459-4e5a-acd9-8db97aa274af")
GOA_CELL, MUMBAI_CELL = "g1:1055:2537", "g1:1091:2528"


@pytest.fixture
async def catalogue(client):  # noqa: ANN201
    """Routes the API to the catalogue database in read-only transactions."""
    from app.main import app

    engine = create_async_engine(CATALOGUE, connect_args={"server_settings": {"default_transaction_read_only": "on"}})
    maker = async_sessionmaker(engine, expire_on_commit=False)

    async def override():  # noqa: ANN202
        async with maker() as s:
            yield s

    app.dependency_overrides[get_session] = override
    async with maker() as session:
        yield session
    app.dependency_overrides.pop(get_session)
    await engine.dispose()


async def fetch(client, cell: str, **headers):  # noqa: ANN201
    return await client.get("/api/v1/geofences", params={"cell": cell}, headers=headers)


async def test_baga_beach_geometry_and_eligibility(client, catalogue):
    body = (await fetch(client, GOA_CELL)).json()
    venues = {v["venue_id"]: v for v in body["venues"]}
    assert len(venues) == 25 and body["truncated"] is False
    assert str(SNOW_PARK_POINT_ONLY) not in venues and str(MONUMENT_INELIGIBLE) not in venues
    assert str(CALANGUTE) in venues
    baga = venues[str(BAGA)]
    assert (baga["boundary_type"], baga["boundary_confidence"], baga["category"]) == ("mapped", "high", "beach")
    assert baga["monitoring"]["radius_m"] == 727
    assert await venue_eligibility(catalogue, BAGA) == (True, baga["boundary_version"])
    for excluded in (SNOW_PARK_POINT_ONLY, MONUMENT_INELIGIBLE):
        assert (await venue_eligibility(catalogue, excluded))[0] is False

    # The delivered outline is valid, stays inside the stored boundary and contains the beach's own point.
    row = (
        await catalogue.execute(
            text(
                "select ST_IsValid(g), ST_Covers(ST_Buffer(d.boundary::geometry, 0.000002), g), "
                "ST_Covers(g, d.location::geometry) from destinations d, "
                "lateral (select ST_SetSRID(ST_GeomFromGeoJSON(cast(:g as text)), 4326) as g) s where d.id = :id"
            ),
            {"g": json.dumps(baga["geometry"]), "id": BAGA},
        )
    ).one()
    assert tuple(row) == (True, True, True)


async def test_goa_and_mumbai_are_delivered_by_coarse_cell_and_revalidated(client, catalogue):
    goa, mumbai = await fetch(client, GOA_CELL), await fetch(client, MUMBAI_CELL)
    goa_ids = {v["venue_id"] for v in goa.json()["venues"]}
    mumbai_venues = {v["venue_id"]: v for v in mumbai.json()["venues"]}
    assert len(mumbai_venues) == 149 and not goa_ids & set(mumbai_venues)
    assert mumbai_venues[str(JUHU)]["monitoring"]["radius_m"] == 2302
    for response in (goa, mumbai):
        for v in response.json()["venues"]:
            assert await venue_eligibility(catalogue, uuid.UUID(v["venue_id"])) == (True, v["boundary_version"])
        again = await fetch(client, response.json()["cell"], **{"If-None-Match": response.headers["etag"]})
        assert again.status_code == 304 and again.content == b""
