"""FINDING-1007: a footprint is verified against the destination's geofence, not a circle widened by accuracy.

Every destination and position here is synthetic. Real PostGIS."""

from __future__ import annotations

import uuid

from app.core.config import get_settings
from tests import factories as f
from tests.conftest import consent, sign_in
from tests.test_engagement import fix
from tests.test_geofences import LAT, LON, square, venue

# At LAT, 0.001 degrees is about 111 m north-south and 107 m east-west.


async def user(client, sub: str = "fv") -> dict:
    return (await sign_in(client, sub))["headers"]


async def verified(client, headers, destination_id: uuid.UUID, lat: float, lon: float, acc: float = 10, **kw) -> bool:
    body = {"destination_id": str(destination_id), **fix(lat, lon, acc=acc, **kw)}
    r = await client.post("/api/v1/footprints", json=body, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["location_verified"]


async def test_mapped_polygon_decides_not_the_radius(client, session):
    d = await venue(session)  # half-side 0.001 degrees, radius 200 m
    h = await user(client)
    assert await verified(client, h, d, LAT, LON)
    assert await verified(client, h, d, LAT + 0.0009, LON + 0.0009)  # corner of the polygon
    assert not await verified(client, h, d, LAT, LON + 0.0015)  # 160 m from the point, outside the polygon
    assert not await verified(client, h, d, LAT + 0.01, LON)  # outside both
    assert not await verified(client, h, d, LAT, LON, minutes_ago=90)  # inside, but an old fix


async def test_large_site_far_from_its_representative_point(client, session):
    d = await venue(session, "Large site", polygons=square(LAT, LON, 0.02))  # about 4 km across, radius 200 m
    h = await user(client)
    assert await verified(client, h, d, LAT + 0.018, LON + 0.018)  # about 2.8 km from the point
    assert await verified(client, h, d, LAT + 0.018, LON, acc=200)  # whole accuracy circle inside
    assert not await verified(client, h, d, LAT + 0.021, LON)


async def test_multipolygon_parts_verify_and_the_gap_and_holes_do_not(client, session):
    west, east = square(LAT, LON, 0.001), square(LAT, LON + 0.005, 0.001)
    parts = await venue(session, "Two parts", polygons=f"{west},{east}")
    hole = (
        f"(({LON - 0.003} {LAT - 0.003},{LON + 0.003} {LAT - 0.003},{LON + 0.003} {LAT + 0.003},"
        f"{LON - 0.003} {LAT + 0.003},{LON - 0.003} {LAT - 0.003}),"
        f"({LON - 0.001} {LAT - 0.001},{LON - 0.001} {LAT + 0.001},{LON + 0.001} {LAT + 0.001},"
        f"{LON + 0.001} {LAT - 0.001},{LON - 0.001} {LAT - 0.001}))"
    )
    ring = await venue(session, "Ring", polygons=hole)
    h = await user(client)
    assert await verified(client, h, parts, LAT, LON)
    assert await verified(client, h, parts, LAT, LON + 0.005)  # second part, outside the radius
    assert not await verified(client, h, parts, LAT, LON + 0.0025)  # between the parts
    assert await verified(client, h, ring, LAT + 0.002, LON)
    assert not await verified(client, h, ring, LAT, LON)  # in the hole


async def test_point_only_place_uses_its_radius(client, session):
    d = await f.destination(session, "Point", LAT, LON)  # radius 200 m
    h = await user(client)
    assert await verified(client, h, d, LAT + 0.0016, LON)  # 177 m
    assert not await verified(client, h, d, LAT + 0.002, LON, acc=30)  # 221 m: accuracy does not widen the circle


async def test_unusable_boundaries_fall_back_to_the_radius(client, session, monkeypatch):
    low = await venue(session, "Low confidence", confidence="low")
    associated = await venue(session, "Associated", boundary_type="associated", confidence="medium")
    h = await user(client)
    in_circle_outside_polygon = (LAT, LON + 0.0015)
    for d in (low, associated):
        assert await verified(client, h, d, *in_circle_outside_polygon)
        assert not await verified(client, h, d, LAT, LON + 0.003)
    monkeypatch.setattr(get_settings(), "presence_associated_enabled", True)
    assert not await verified(client, h, associated, *in_circle_outside_polygon)
    assert await verified(client, h, low, *in_circle_outside_polygon)


async def test_a_coarse_fix_must_lie_wholly_inside(client, session):
    d = await venue(session)  # centre is about 107 m from the nearest edge
    point = await f.destination(session, "Point", LAT + 0.05, LON)
    h = await user(client)
    good = get_settings().presence_max_accuracy_m
    assert await verified(client, h, d, LAT, LON + 0.0009, acc=good)  # about 11 m inside the edge, good fix
    assert not await verified(client, h, d, LAT, LON + 0.0009, acc=good + 1)
    assert await verified(client, h, d, LAT, LON, acc=100)  # coarse, but wholly inside
    assert not await verified(client, h, d, LAT, LON, acc=150)
    assert not await verified(client, h, d, LAT, LON + 0.0011, acc=200)  # just outside, any accuracy
    assert await verified(client, h, point, LAT + 0.05, LON, acc=200)
    assert not await verified(client, h, point, LAT + 0.051, LON, acc=150)  # 111 m + 150 m > 200 m


async def test_overlapping_destinations_are_judged_separately(client, session):
    outer = await venue(session, "Outer", polygons=square(LAT, LON, 0.004))
    inner = await venue(session, "Inner", polygons=square(LAT, LON, 0.001))
    h = await user(client)
    assert await verified(client, h, inner, LAT, LON)
    assert await verified(client, h, outer, LAT, LON)
    assert await verified(client, h, outer, LAT, LON + 0.003)
    assert not await verified(client, h, inner, LAT, LON + 0.003)


async def test_a_nearby_road_is_not_a_visit_and_cannot_be_shared(client, session):
    d = await venue(session)  # its east edge is at LON + 0.001; the road runs about 21 m beyond it
    u = await sign_in(client, "road")
    await consent(client, u, "community_sharing")
    road = (LAT, LON + 0.0012)
    assert not await verified(client, u["headers"], d, *road)
    body = {"destination_id": str(d), **fix(*road, acc=200), "share_with_community": True}
    r = await client.post("/api/v1/footprints", json=body, headers=u["headers"])
    assert (r.status_code, r.json()["code"]) == (422, "location_not_verified")
