"""Sprint 4.5 Stage B: validation of the restored venue catalogue, all 14 countries. Read-only.

Skipped unless ROVA_CATALOGUE_DATABASE_URL names a database holding the catalogue (docs/backend/DATABASE_RESTORE.md):

    scripts/with_local_pg.sh sh -c 'ROVA_CATALOGUE_DATABASE_URL="$ROVA_DATABASE_URL" uv run pytest -q \
      tests/test_sprint4_5_catalogue.py'

Set ROVA_S45_REPORT_DIR to also write the country report, the venue samples and the query plans as JSON.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.db import get_session
from app.domains.discovery import geofences

CATALOGUE = os.environ.get("ROVA_CATALOGUE_DATABASE_URL")
pytestmark = pytest.mark.skipif(not CATALOGUE, reason="ROVA_CATALOGUE_DATABASE_URL (restored catalogue) is not set")

COUNTRIES = ["IN", "US", "GB", "CA", "AU", "AE", "SG", "MY", "PH", "FR", "DE", "NL", "ES", "IT"]
FINGERPRINT = "SELECT md5(string_agg(id::text, ',' ORDER BY id)) FROM destinations"


def report(name: str, value: object) -> None:
    out = os.environ.get("ROVA_S45_REPORT_DIR")
    if out:
        Path(out, f"{name}.json").write_text(json.dumps(value, indent=1, default=str) + "\n")


@pytest.fixture
async def catalogue(client):  # noqa: ANN201
    """Routes the API to the catalogue database in read-only transactions and records the statements."""
    from app.main import app

    engine = create_async_engine(CATALOGUE, connect_args={"server_settings": {"default_transaction_read_only": "on"}})
    maker = async_sessionmaker(engine, expire_on_commit=False)
    statements: list[tuple[str, object]] = []

    @event.listens_for(engine.sync_engine, "before_cursor_execute")
    def record(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001, ANN202
        statements.append((statement, parameters))

    async def override():  # noqa: ANN202
        async with maker() as s:
            yield s

    app.dependency_overrides[get_session] = override
    async with maker() as session:
        session.info["statements"] = statements
        session.info["engine"] = engine
        yield session
    app.dependency_overrides.pop(get_session)
    await engine.dispose()


async def rows(session, sql: str, **params):  # noqa: ANN001, ANN201
    return [dict(r) for r in (await session.execute(text(sql), params)).mappings().all()]


async def test_country_coverage_and_integrity(catalogue):
    fingerprint = await catalogue.scalar(text(FINGERPRINT))
    countries = await rows(
        catalogue,
        """
        SELECT country_code,
          count(*) FILTER (WHERE status = 'active') AS active,
          count(*) FILTER (WHERE status <> 'active') AS inactive,
          count(DISTINCT category) AS categories,
          count(*) FILTER (WHERE status = 'active' AND boundary_type = 'mapped') AS mapped,
          count(*) FILTER (WHERE status = 'active' AND boundary_type = 'associated') AS associated,
          count(*) FILTER (WHERE status = 'active' AND boundary_type = 'none') AS point_only,
          count(*) FILTER (WHERE status = 'active' AND crowd_contribution_eligible AND boundary_type = 'mapped'
                           AND boundary_confidence IN ('high', 'medium')) AS eligible_by_flags,
          count(*) FILTER (WHERE status = 'active' AND timezone IS NULL) AS missing_timezone,
          count(*) FILTER (WHERE boundary IS NOT NULL AND NOT ST_IsValid(boundary::geometry)) AS invalid_boundaries,
          count(*) FILTER (WHERE NOT ST_IsValid(location::geometry)
                           OR abs(ST_Y(location::geometry)) > 90 OR abs(ST_X(location::geometry)) > 180)
            AS invalid_points,
          count(*) - count(DISTINCT id) AS duplicate_ids,
          count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM destination_osm_refs r WHERE r.destination_id = d.id))
            AS without_source_ref
        FROM destinations d GROUP BY country_code ORDER BY country_code
        """,
    )
    categories = await rows(
        catalogue,
        "SELECT country_code, category, count(*) AS n FROM destinations WHERE status = 'active' "
        "GROUP BY 1, 2 ORDER BY 1, 2",
    )
    integrity = (
        await rows(
            catalogue,
            """
            SELECT
              (SELECT count(*) FROM destination_osm_refs r
                 LEFT JOIN destinations d ON d.id = r.destination_id WHERE d.id IS NULL) AS orphaned_osm_refs,
              (SELECT count(*) FROM destinations d LEFT JOIN data_sources s ON s.id = d.source_id
                 WHERE s.id IS NULL) AS unknown_data_source,
              (SELECT count(*) FROM (SELECT 1 FROM destinations GROUP BY source_id, source_ref
                 HAVING count(*) > 1) x) AS duplicate_source_refs,
              (SELECT count(*) FROM (SELECT 1 FROM destination_osm_refs WHERE role = 'primary'
                 GROUP BY destination_id HAVING count(*) > 1) x) AS multiple_primary_refs,
              (SELECT count(*) FROM destinations WHERE boundary_type = 'mapped'
                 AND NOT ST_Intersects(boundary, location)) AS mapped_point_outside_boundary,
              (SELECT count(*) FROM destinations d LEFT JOIN places p ON p.id = d.place_id
                 WHERE d.place_id IS NOT NULL AND p.id IS NULL) AS orphaned_places,
              (SELECT count(*) FROM pg_index WHERE indrelid = 'destinations'::regclass AND indisvalid) AS valid_indexes,
              (SELECT count(*) FROM pg_index WHERE indrelid = 'destinations'::regclass) AS indexes
            """,
        )
    )[0]
    served = (
        await catalogue.execute(
            text(
                f"SELECT count(*) FILTER (WHERE r <= :max_radius) AS served, count(*) AS valid_geometry FROM "  # noqa: S608
                f"(SELECT {geofences._RADIUS_M} AS r FROM destinations d WHERE {geofences._ELIGIBLE} OFFSET 0) x"
            ),
            geofences._eligibility_params(),
        )
    ).one()
    totals = {k: sum(c[k] for c in countries) for k in countries[0] if k != "country_code"}
    report(
        "catalogue_report",
        {
            "venue_id_fingerprint": fingerprint,
            "fingerprint_query": FINGERPRINT,
            "countries": countries,
            "categories": categories,
            "totals": totals,
            "integrity": integrity,
            "served_eligibility": {
                "after_geometry_filter": served.valid_geometry,
                "after_radius_filter": served.served,
            },
        },
    )
    assert sorted(c["country_code"] for c in countries) == sorted(COUNTRIES)  # China and others absent
    assert totals["active"] == 1_199_311
    assert totals["eligible_by_flags"] == 604_905
    assert totals["invalid_boundaries"] == totals["invalid_points"] == totals["duplicate_ids"] == 0
    assert totals["without_source_ref"] == 0
    assert integrity.pop("valid_indexes") == integrity.pop("indexes")
    assert not any(integrity.values()), integrity


# Each picks one venue of a boundary class in a country; {order} makes the choice deterministic.
_SAMPLES = {
    "mapped_polygon": "boundary_type = 'mapped' AND ST_NumGeometries(boundary::geometry) = 1",
    "multipolygon": "boundary_type = 'mapped' AND ST_NumGeometries(boundary::geometry) > 1",
    "polygon_with_hole": "boundary_type = 'mapped' "
    "AND ST_NRings(boundary::geometry) > ST_NumGeometries(boundary::geometry)",
    "large_boundary": "boundary_type = 'mapped' AND boundary_area_m2 > 5000000",
    "associated": "boundary_type = 'associated'",
    "point_only": "boundary_type = 'none'",
}


async def test_representative_venues_per_country(client, catalogue):
    out: dict[str, dict] = {}
    failures: list[str] = []
    for cc in COUNTRIES:
        picked: dict[uuid.UUID, str] = {}
        missing = []
        for label, where in _SAMPLES.items():
            row = (
                await catalogue.execute(
                    text(
                        f"SELECT id FROM destinations WHERE country_code = :cc AND status = 'active' AND {where} "  # noqa: S608
                        "ORDER BY md5(id::text) LIMIT 1"
                    ),
                    {"cc": cc},
                )
            ).first()
            if row is None:
                missing.append(label)
            else:
                picked.setdefault(row.id, label)
        for row in await rows(
            catalogue,
            "SELECT DISTINCT ON (category) id, category FROM destinations WHERE country_code = :cc "
            "AND status = 'active' ORDER BY category, md5(id::text)",
            cc=cc,
        ):
            if len(picked) >= 14:
                break
            picked.setdefault(row["id"], f"category:{row['category']}")
        venues = []
        for venue_id, label in picked.items():
            d = (
                await rows(
                    catalogue,
                    "SELECT category, boundary_type, boundary_confidence, crowd_contribution_eligible AS flag, "
                    "ST_Y(location::geometry) AS lat, ST_X(location::geometry) AS lon "
                    "FROM destinations WHERE id = :id",
                    id=venue_id,
                )
            )[0]
            detail = await client.get(f"/api/v1/destinations/{venue_id}")
            boundary = await client.get(f"/api/v1/destinations/{venue_id}/boundary", params={"detail": "full"})
            simple = await client.get(f"/api/v1/destinations/{venue_id}/boundary")
            near = await client.get(
                "/api/v1/destinations",
                params={"lat": d["lat"], "lon": d["lon"], "radius_m": 50, "limit": 50, "category": d["category"]},
            )
            box = f"{d['lon'] - 0.0005},{d['lat'] - 0.0005},{d['lon'] + 0.0005},{d['lat'] + 0.0005}"
            bbox = await client.get(
                "/api/v1/destinations", params={"bbox": box, "limit": 50, "category": d["category"]}
            )
            eligible, version = await geofences.venue_eligibility(catalogue, venue_id)
            ok = {
                "detail": detail.status_code == 200,
                "boundary": boundary.status_code == 200
                and simple.status_code == 200
                and boundary.json()["boundary"]["type"] == d["boundary_type"]
                and (boundary.json()["geometry"] is None) == (d["boundary_type"] == "none"),
                "nearby": near.status_code == 200 and str(venue_id) in {i["id"] for i in near.json()["items"]},
                "bbox": bbox.status_code == 200 and str(venue_id) in {i["id"] for i in bbox.json()["items"]},
                "not_automatic": eligible is False
                if d["boundary_type"] != "mapped" or not d["flag"] or d["boundary_confidence"] == "low"
                else True,
            }
            failures += [f"{cc} {venue_id} {k}" for k, v in ok.items() if not v]
            venues.append(
                {
                    "id": venue_id,
                    "sample": label,
                    **{k: d[k] for k in ("category", "boundary_type", "boundary_confidence")},
                    "automatic_geofence": eligible,
                    "boundary_version": version,
                    "checks": ok,
                }
            )
        out[cc] = {"venues": venues, "missing_boundary_categories": missing}
    report("representative_venues", out)
    assert all(len(v["venues"]) >= 10 for v in out.values())
    assert not failures, failures


async def test_spatial_limits_cells_borders_and_plans(client, catalogue):
    point = {"lat": 15.5553, "lon": 73.7517}
    for bad in ({"radius_m": 49}, {"radius_m": 50_001}, {"limit": 51}):
        assert (await client.get("/api/v1/destinations", params={**point, **bad})).status_code == 422, bad
    for bad in ("0,0,3,3", "179,0,-179,1", "1,1,0,0", "a,b,c,d"):
        assert (await client.get("/api/v1/destinations", params={"bbox": bad})).status_code in (400, 422), bad

    cells = await rows(
        catalogue,
        "SELECT 'g1:' || floor((ST_Y(location::geometry) + 90) * 10) || ':' || "  # noqa: S608
        "floor((ST_X(location::geometry) + 180) * 10) AS cell, count(*) AS eligible FROM destinations d "
        "WHERE status = 'active' AND crowd_contribution_eligible AND boundary_type = 'mapped' "
        "AND boundary_confidence IN ('high', 'medium') GROUP BY 1 ORDER BY 2 DESC, 1",
    )
    cell_results = []
    for c in (cells[0], cells[len(cells) // 2], cells[-1]):  # densest, median, sparsest
        r = await client.get("/api/v1/geofences", params={"cell": c["cell"]})
        assert r.status_code == 200
        body = r.json()
        assert len(body["venues"]) <= 1000
        assert all(v["boundary_type"] == "mapped" and v["monitoring"]["radius_m"] <= 2500 for v in body["venues"])
        for v in body["venues"][:20]:
            assert await geofences.venue_eligibility(catalogue, uuid.UUID(v["venue_id"])) == (
                True,
                v["boundary_version"],
            )
        again = await client.get(
            "/api/v1/geofences", params={"cell": c["cell"]}, headers={"If-None-Match": r.headers["etag"]}
        )
        assert again.status_code == 304 and again.content == b""
        cell_results.append(
            {**c, "served": len(body["venues"]), "truncated": body["truncated"], "bytes": len(r.content)}
        )

    borders = {}
    for name, lat, lon, expected in (
        ("SG-MY Woodlands causeway", 1.4520, 103.7690, {"SG", "MY"}),
        ("US-CA Niagara Falls", 43.0840, -79.0740, {"US", "CA"}),
        ("FR-DE Strasbourg/Kehl", 48.5740, 7.8000, {"FR", "DE"}),
    ):
        r = await client.get("/api/v1/destinations", params={"lat": lat, "lon": lon, "radius_m": 5000, "limit": 50})
        seen: set[str] = set()
        cursor = r.json()["next_cursor"]
        items = r.json()["items"]
        for _ in range(60):
            if not cursor:
                break
            r = await client.get(
                "/api/v1/destinations",
                params={"lat": lat, "lon": lon, "radius_m": 5000, "limit": 50, "cursor": cursor},
            )
            items += r.json()["items"]
            cursor = r.json()["next_cursor"]
        ids = [uuid.UUID(i["id"]) for i in items]
        assert len(ids) == len(set(ids)), f"{name}: duplicated venue across pages"
        found = await rows(catalogue, "SELECT DISTINCT country_code FROM destinations WHERE id = ANY(:ids)", ids=ids)
        seen = {f["country_code"] for f in found}
        borders[name] = {"venues": len(ids), "countries": sorted(seen)}
        assert expected <= seen, (name, seen)

    statements = catalogue.info["statements"]
    plans = {}
    for name, url, params, marker in (
        ("nearby", "/api/v1/destinations", {**point, "radius_m": 10_000}, "ST_DWithin"),
        ("bbox", "/api/v1/destinations", {"bbox": "73.70,15.50,73.80,15.60"}, "ST_Intersects"),
        ("search", "/api/v1/search", {"q": "baga", **point}, "similarity"),
        ("geofence_cell", "/api/v1/geofences", {"cell": "g1:1055:2537"}, "WITH candidates"),
    ):
        geofences._cell_cache.clear()
        statements.clear()
        assert (await client.get(url, params=params)).status_code == 200
        matching = [s for s in statements if marker.lower() in s[0].lower() and "destinations" in s[0]]
        if not matching:
            plans[name] = {"error": f"no statement containing {marker}"}
            continue
        statement, parameters = matching[0]
        async with catalogue.info["engine"].connect() as conn:
            plan = await conn.exec_driver_sql("EXPLAIN (ANALYZE, BUFFERS) " + statement, parameters)
            plans[name] = {"sql": statement, "plan": [r[0] for r in plan.all()]}
    report("spatial", {"cells": cell_results, "cell_count": len(cells), "borders": borders, "query_plans": plans})
    for name in ("nearby", "bbox", "geofence_cell"):
        assert any("idx_destinations_location" in line for line in plans[name]["plan"]), name
