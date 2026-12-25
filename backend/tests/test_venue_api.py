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


# --- Attribution (ODbL 4.3 notices; docs/backend/venues/OSM_LICENSING.md) ------------------------------------

OSM_COPYRIGHT = "https://www.openstreetmap.org/copyright"


def _osm_only(attributions: list[dict]) -> dict:
    """Exactly one OpenStreetMap entry (venues and places share it), with the copyright link and ODbL notice."""
    assert [a["source_name"] for a in attributions] == ["OpenStreetMap"], attributions
    a = attributions[0]
    assert a["text"] == "© OpenStreetMap contributors" and a["license_name"] == "ODbL 1.0"
    assert a["attribution_url"] == OSM_COPYRIGHT
    assert a["license_url"] == "https://opendatacommons.org/licenses/odbl/1-0/"
    assert a["license_notice"].startswith("Contains information from OpenStreetMap")
    assert "Open Database License (ODbL)" in a["license_notice"]
    return a


async def test_list_endpoints_carry_one_openstreetmap_attribution(client, imported):
    page = (await client.get(API, params={"lat": 10.3, "lon": 70.3, "radius_m": 50_000, "limit": 50})).json()
    assert len(page["items"]) > 6 and any(i["place"] for i in page["items"])  # venues and their OSM places
    a = _osm_only(page["attributions"])
    assert a["database_url"] is None  # ROVA_OPEN_DATA_URL is not set: no claim that the database is offered
    assert "ROVA" not in a["license_notice"]
    viewport = (await client.get(API, params={"bbox": "70.14,10.10,70.16,10.16"})).json()
    _osm_only(viewport["attributions"])
    explore = (await client.get("/api/v1/explore", params={"lat": 10.15, "lon": 70.15, "radius_m": 5000})).json()
    assert explore["sections"][1]["items"]
    _osm_only(explore["attributions"])
    found = (await client.get("/api/v1/search", params={"q": "TEST Sunny Beach"})).json()
    assert any(i["type"] == "destination" for i in found["items"])
    _osm_only(found["attributions"])
    towns = (await client.get("/api/v1/search", params={"q": "TEST Town", "type": "place"})).json()
    assert towns["items"] and all(i["type"] == "place" for i in towns["items"])
    _osm_only(towns["attributions"])  # places imported from OSM boundaries are attributed too


async def test_empty_responses_have_no_attribution(client, imported):
    explore = (await client.get("/api/v1/explore")).json()  # no location: empty sections
    assert explore["attributions"] == []
    empty = (await client.get(API, params={"lat": -40.0, "lon": -100.0, "radius_m": 1000})).json()
    assert empty["items"] == [] and empty["attributions"] == []


async def test_quiet_nearby_carries_attributions(client, session, imported):
    """Quiet Nearby lists catalogue venues (contract 0.7.0): OpenStreetMap once, for a point origin and for a venue
    origin; no alternatives and no origin venue means no attribution."""
    near = (await client.get("/api/v1/quiet-nearby", params={"lat": 10.15, "lon": 70.15, "radius_m": 5000})).json()
    assert near["alternatives"]
    _osm_only(near["attributions"])
    beach = await _id(session, "TEST Sunny Beach")
    from_venue = (await client.get("/api/v1/quiet-nearby", params={"destination_id": beach, "radius_m": 5000})).json()
    assert from_venue["origin_destination_id"] == beach
    _osm_only(from_venue["attributions"])
    empty = (await client.get("/api/v1/quiet-nearby", params={"lat": -40.0, "lon": -100.0, "radius_m": 1000})).json()
    assert empty["alternatives"] == [] and empty["attributions"] == []


async def test_quiet_nearby_lists_each_source_once(client, session, imported):
    await f.destination(session, "Other Source Cove", 10.1502, 70.1502)
    near = (await client.get("/api/v1/quiet-nearby", params={"lat": 10.15, "lon": 70.15, "radius_m": 2000})).json()
    assert "TEST Other Source Cove" in {a["name"] for a in near["alternatives"]}
    assert [a["source_name"] for a in near["attributions"]] == ["OpenStreetMap", "TEST source test-fixture"]


async def test_mixed_sources_are_listed_once_each(client, session, imported):
    await f.destination(session, "Other Source Cove", 10.1502, 70.1502)
    await f.destination(session, "Other Source Bay", 10.1503, 70.1503)
    page = (await client.get(API, params={"lat": 10.15, "lon": 70.15, "radius_m": 2000})).json()
    assert {i["name"] for i in page["items"]} >= {"TEST Sunny Beach", "TEST Other Source Cove"}
    names = [a["source_name"] for a in page["attributions"]]
    assert names == ["OpenStreetMap", "TEST source test-fixture"]  # distinct, sorted, no duplicates
    other = page["attributions"][1]
    assert other["license_notice"] is None and other["database_url"] is None  # not an ODbL source


async def test_detail_attributions_and_open_data_url(client, session, imported, monkeypatch):
    from app.core.config import get_settings

    beach = await _id(session, "TEST Sunny Beach")
    d = (await client.get(f"{API}/{beach}")).json()
    _osm_only(d["attributions"])
    assert d["provenance"]["attribution_url"] == OSM_COPYRIGHT and d["provenance"]["license_notice"]
    assert d["provenance"]["source_url"] == "https://www.openstreetmap.org/way/1"  # unchanged
    url = "https://github.com/TEST-owner/ROVA-OpenData"
    monkeypatch.setattr(get_settings(), "open_data_url", url)
    d = (await client.get(f"{API}/{beach}")).json()
    for a in (d["provenance"], d["attributions"][0]):
        assert a["database_url"] == url and a["license_notice"].endswith(f"available under the ODbL at {url}.")
    b = (await client.get(f"{API}/{beach}/boundary")).json()
    assert b["attribution"]["database_url"] == url and b["attribution"]["attribution_url"] == OSM_COPYRIGHT
    page = (await client.get(API, params={"lat": 10.15, "lon": 70.15, "radius_m": 2000})).json()
    assert page["attributions"][0]["database_url"] == url


async def test_wikidata_destination_enriched_by_osm_credits_both(client, session, tmp_path):
    """A Wikidata destination that the venue pipeline linked to an OSM object shows OSM-derived fields (names,
    subcategory, boundary): OpenStreetMap must be credited next to Wikidata, and the boundary is OSM's."""
    from app.core.models import DataSource
    from app.domains.discovery.ingestion import SOURCES
    from tests.test_venue_pipeline import run as run_pipeline

    session.add(DataSource(key="wikidata", **SOURCES["wikidata"]))
    await session.commit()
    wd = (await f.raw(session, "select id from data_sources where key = 'wikidata'"))[0][0]
    await f.raw(
        session,
        """insert into destinations (id, name, category, location, country_code, source_id, source_ref) values
           ('00000000-0000-0000-0000-00000000a001', 'TEST Shiva Temple (Wikidata)', 'religious_site',
            'SRID=4326;POINT(70.41 10.41)', 'IN', :wd, 'Q123')""",
        wd=wd,
    )
    await session.commit()
    await run_pipeline(tmp_path, world(), "attr")
    did = "00000000-0000-0000-0000-00000000a001"
    d = (await client.get(f"{API}/{did}")).json()
    assert d["provenance"]["source_name"] == "Wikidata" and d["venue"]["osm"]
    names = [a["source_name"] for a in d["attributions"]]
    assert names.count("OpenStreetMap") == 1 and names.count("Wikidata") == 1
    wiki = next(a for a in d["attributions"] if a["source_name"] == "Wikidata")
    assert wiki["license_name"] == "CC0 1.0" and wiki["license_notice"] is None
    b = (await client.get(f"{API}/{did}/boundary")).json()
    assert b["boundary"]["type"] == "associated" and b["attribution"]["source_name"] == "OpenStreetMap"
    page = (await client.get(API, params={"lat": 10.41, "lon": 70.41, "radius_m": 500})).json()
    assert [i["id"] for i in page["items"]] == [did]
    assert sorted(a["source_name"] for a in page["attributions"]) == ["OpenStreetMap", "Wikidata"]
