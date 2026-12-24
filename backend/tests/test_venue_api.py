"""Geospatial discovery API on pipeline-imported venues: nearby, category filters, pagination, map viewport,
venue details, boundary retrieval, input validation and spatial index use."""

from __future__ import annotations

import json
import math

import pytest
from sqlalchemy import text

from app.domains.discovery.venues import pipeline
from tests import factories as f
from tests.test_venue_pipeline import REG, world

pytest.importorskip("osmium")
API = "/api/v1/destinations"


@pytest.fixture
async def imported(tmp_path):  # noqa: ANN201
    pbf = world().write(tmp_path / "api.osm")
    await pipeline.run(
        pipeline.Options(extract="test", pbf=str(pbf), work_dir=str(tmp_path / "w")), progress=lambda _m: None, reg=REG
    )


async def _id(session, name: str) -> str:  # noqa: ANN001
    return (await f.raw(session, "select id::text from destinations where name = :n limit 1", n=name))[0][0]


async def test_nearby_returns_summary_fields_without_geometry(client, imported):
    r = await client.get(API, params={"lat": 10.15, "lon": 70.15, "radius_m": 2000})
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert [i["name"] for i in items][:2] == ["TEST Sunny Beach", "TEST Art Wall"]
    beach = items[0]
    assert beach["boundary_type"] == "mapped" and beach["country_code"] == "IN" and beach["distance_m"] < 100
    assert "geometry" not in beach and "boundary" not in beach  # polygons only via /boundary
    assert beach["crowd"]["status"] == "unavailable"  # discovery never implies a crowd level
    dists = [i["distance_m"] for i in items]
    assert dists == sorted(dists)


async def test_category_filter(client, imported):
    r = await client.get(API, params={"lat": 10.3, "lon": 70.3, "radius_m": 50_000, "category": ["beach"]})
    assert {i["category"] for i in r.json()["items"]} == {"beach"}
    r = await client.get(
        API, params={"lat": 10.3, "lon": 70.3, "radius_m": 50_000, "category": ["religious_site", "museum"]}
    )
    assert {i["name"] for i in r.json()["items"]} == {"TEST Shiva Temple", "TEST Old Church", "TEST City Museum"}
    r = await client.get(API, params={"lat": 10.3, "lon": 70.3, "category": ["not_a_category"]})
    assert r.status_code == 422 and r.json()["field_errors"][0]["field"] == "category"


async def test_pagination_is_complete_and_stable(client, imported):
    full = (await client.get(API, params={"lat": 10.3, "lon": 70.3, "radius_m": 50_000, "limit": 50})).json()
    seen, cursor = [], None
    while True:
        p = {"lat": 10.3, "lon": 70.3, "radius_m": 50_000, "limit": 3} | ({"cursor": cursor} if cursor else {})
        page = (await client.get(API, params=p)).json()
        seen += [i["id"] for i in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert seen == [i["id"] for i in full["items"]] and len(seen) == len(set(seen)) > 6


async def test_map_viewport(client, imported):
    bbox = "70.14,10.10,70.16,10.16"
    r = await client.get(API, params={"bbox": bbox})
    assert r.status_code == 200, r.text
    names = [i["name"] for i in r.json()["items"]]
    assert set(names) == {"TEST Sunny Beach", "TEST Art Wall"}
    assert all(i["distance_m"] is None for i in r.json()["items"])  # no point supplied
    r = await client.get(API, params={"bbox": bbox, "lat": 10.15, "lon": 70.15})
    assert all(i["distance_m"] is not None for i in r.json()["items"])
    big = "70.0,10.0,70.9,10.9"
    seen, cursor = [], None
    while True:
        page = (await client.get(API, params={"bbox": big, "limit": 4} | ({"cursor": cursor} if cursor else {}))).json()
        seen += [i["id"] for i in page["items"]]
        if not (cursor := page["next_cursor"]):
            break
    assert len(seen) == len(set(seen)) and len(seen) > 8
    r = await client.get(API, params={"bbox": big, "category": ["viewpoint"]})
    assert {i["category"] for i in r.json()["items"]} == {"viewpoint"}


@pytest.mark.parametrize(
    "params,code",
    [
        ({"bbox": "70,10,75,15"}, 422),  # > 4 deg²
        ({"bbox": "71,10,70,11"}, 422),  # inverted
        ({"bbox": "a,b,c,d"}, 422),
        ({"bbox": "70,10,70.1,10.1", "lat": 10.0}, 422),  # lat without lon
        ({}, 422),  # neither point nor bbox
        ({"lat": 10, "lon": 70, "radius_m": 10}, 422),
        ({"lat": 10, "lon": 70, "radius_m": 60_000}, 422),
        ({"lat": 91, "lon": 70}, 422),
        ({"lat": 10, "lon": 181}, 422),
        ({"lat": 10, "lon": 70, "limit": 51}, 422),
        ({"lat": 10, "lon": 70, "cursor": "not-a-cursor"}, 400),
    ],
)
async def test_invalid_inputs(client, params, code):
    r = await client.get(API, params=params)
    assert r.status_code == code, r.text


async def test_details_include_venue_metadata_and_attribution(client, session, imported):
    r = await client.get(f"{API}/{await _id(session, 'TEST Sunny Beach')}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["provenance"]["source_name"] == "OpenStreetMap" and "OpenStreetMap" in d["provenance"]["text"]
    assert d["provenance"]["source_url"] == "https://www.openstreetmap.org/way/1"
    v = d["venue"]
    assert v["admin_region"] == "TEST State" and v["locality"] == "TEST Town"
    assert {(o["osm_type"], o["osm_id"], o["role"]) for o in v["osm"]} == {
        ("way", 1, "primary"),
        ("node", 101, "merged"),
    }
    assert v["boundary"]["type"] == "mapped" and v["boundary"]["confidence"] == "high"
    assert v["boundary"]["source_ref"] == "way/1" and v["boundary"]["area_m2"] > 10_000
    assert d["opening_hours"]["status"] == "unknown"


async def test_boundary_endpoint(client, session, imported):
    beach = await _id(session, "TEST Sunny Beach")
    r = await client.get(f"{API}/{beach}/boundary")
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["detail"] == "simplified" and b["tolerance_m"] == 5.0
    assert b["geometry"]["type"] in ("Polygon", "MultiPolygon") and b["vertex_count"] >= 4
    assert b["boundary"]["type"] == "mapped" and b["attribution"]["text"] == "© OpenStreetMap contributors"
    park = await _id(session, "TEST Ring Park")
    full = (await client.get(f"{API}/{park}/boundary", params={"detail": "full"})).json()
    assert full["tolerance_m"] is None and len(full["geometry"]["coordinates"][0]) == 2  # outer ring + hole
    temple = (await client.get(f"{API}/{await _id(session, 'TEST Shiva Temple')}/boundary")).json()
    assert temple["boundary"]["type"] == "associated" and temple["boundary"]["confidence"] == "medium"
    assert temple["boundary"]["source_url"] == "https://www.openstreetmap.org/way/2"
    point = (await client.get(f"{API}/{await _id(session, 'TEST City Museum')}/boundary")).json()
    assert point["boundary"]["type"] == "none" and point["geometry"] is None and point["vertex_count"] is None
    assert (await client.get(f"{API}/00000000-0000-0000-0000-000000000000/boundary")).status_code == 404
    assert (await client.get(f"{API}/{beach}/boundary", params={"detail": "huge"})).status_code == 422
    assert (await client.get(f"{API}/{beach}/boundary", params={"tolerance_m": 0})).status_code == 422
    await f.raw(session, "update destinations set status = 'inactive' where id = :i", i=beach)
    await session.commit()
    assert (await client.get(f"{API}/{beach}/boundary")).status_code == 404


async def test_simplified_boundary_has_fewer_vertices(client, session):
    sid = await f.source(session)
    ring = ", ".join(
        f"{70 + 0.01 * math.cos(t / 50 * 2 * math.pi)} {10 + 0.01 * math.sin(t / 50 * 2 * math.pi)}" for t in range(50)
    )
    await f.raw(
        session,
        f"""insert into destinations (id, name, category, location, country_code, source_id, source_ref, boundary,
              boundary_type, boundary_confidence) values (gen_random_uuid(), 'TEST Round Park', 'park',
              'SRID=4326;POINT(70 10)', 'IN', :src, 'test:round',
              ST_Multi(ST_MakePolygon(ST_AddPoint(ST_GeomFromText('LINESTRING({ring})', 4326),
                ST_PointN(ST_GeomFromText('LINESTRING({ring})', 4326), 1))))::geography, 'mapped', 'high')""",
        src=sid,
    )
    await session.commit()
    did = await _id(session, "TEST Round Park")
    full = (await client.get(f"{API}/{did}/boundary", params={"detail": "full"})).json()
    simp = (await client.get(f"{API}/{did}/boundary", params={"tolerance_m": 200})).json()
    assert full["vertex_count"] == 51 and simp["vertex_count"] < full["vertex_count"]


async def test_geospatial_queries_use_the_gist_index(session):
    sid = await f.source(session)
    await session.execute(
        text("""insert into destinations (id, name, category, location, country_code, source_id, source_ref)
                select gen_random_uuid(), 'TEST idx ' || g, 'beach',
                       geography(ST_SetSRID(ST_MakePoint(68 + random() * 29, 8 + random() * 27), 4326)), 'IN', :s,
                       'idx:' || g from generate_series(1, 20000) g"""),
        {"s": sid},
    )
    await session.commit()
    await session.execute(text("analyze destinations"))
    point = "geography(ST_SetSRID(ST_MakePoint(74, 15), 4326))"
    plans = []
    for where in (
        f"ST_DWithin(location, {point}, 10000)",
        "ST_Intersects(location, geography(ST_MakeEnvelope(73.5, 14.5, 74.5, 15.5, 4326)))",
    ):
        plan = (
            await session.execute(
                text(
                    f"explain (format json) select id from destinations where status = 'active' and {where} "
                    f"order by ST_Distance(location, {point}) limit 21"
                )
            )
        ).scalar()
        plans.append(json.dumps(plan))
    assert all("idx_destinations_location" in p for p in plans), plans
