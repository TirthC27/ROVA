"""Validate an imported region against OpenStreetMap (Stage A: Goa).

    uv run python scripts/venue_validate.py --region goa --out ../docs/backend/venues/goa_validation.json

1. Spot checks: well-known places (list below) looked up by name in the imported catalogue.
2. Representative samples per category (beach, fort, attraction, religious, park) and of point-only venues.
3. Geometry comparison: for a sample of stored boundaries, the current object is fetched from the OSM API
   (`/api/0.6/<type>/<id>/full`, 1 request per second, identifying User-Agent; a handful of requests, not bulk
   use) and rebuilt in PostGIS. Reports the version, the area difference and the Hausdorff distance between
   the stored and the freshly fetched geometry.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import xml.etree.ElementTree as ET  # noqa: S405 - parses responses of api.openstreetmap.org only
from pathlib import Path

import httpx
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import dispose_engine, get_sessionmaker  # noqa: E402
from app.domains.discovery.venues.config import registry  # noqa: E402

UA = "ROVA-backend/0.1 (https://github.com/TirthC27/ROVA; venue validation, a few requests)"
SPOT = {
    "goa": [
        "Baga Beach",
        "Calangute Beach",
        "Anjuna Beach",
        "Palolem Beach",
        "Agonda Beach",
        "Colva Beach",
        "Cola Beach",
        "Arambol Beach",
        "Butterfly Beach",
        "Fort Aguada",
        "Chapora Fort",
        "Cabo de Rama",
        "Reis Magos Fort",
        "Basilica of Bom Jesus",
        "Se Cathedral",
        "Shri Manguesh Temple",
        "Dudhsagar Falls",
        "Mollem National Park",
        "Netravali",
        "Dona Paula",
    ]
}
SAMPLE_CATEGORIES = ["beach", "fort", "tourist_attraction", "religious_site", "park"]


async def fetch_osm(client: httpx.AsyncClient, ref: str) -> tuple[int | None, str | None]:
    """Returns (version, WKT of rebuilt polygon) for a way or multipolygon relation."""
    r = await client.get(f"https://api.openstreetmap.org/api/0.6/{ref}/full")
    await asyncio.sleep(1.1)
    if r.status_code != 200:
        return None, None
    root = ET.fromstring(r.text)  # noqa: S314
    nodes = {n.get("id"): (n.get("lon"), n.get("lat")) for n in root.iter("node")}
    ways = {
        w.get("id"): [nodes[nd.get("ref")] for nd in w.iter("nd") if nd.get("ref") in nodes] for w in root.iter("way")
    }
    otype, oid = ref.split("/")
    obj = next(e for e in root if e.tag == otype and e.get("id") == oid)
    lines = list(ways.values()) if otype == "relation" else [ways[oid]]
    wkt = (
        "GEOMETRYCOLLECTION("
        + ",".join("LINESTRING(" + ",".join(f"{x} {y}" for x, y in ln) + ")" for ln in lines if len(ln) >= 2)
        + ")"
    )
    return int(obj.get("version")), wkt


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="goa")
    ap.add_argument("--out", required=True)
    ap.add_argument("--geometry-samples", type=int, default=12)
    a = ap.parse_args()
    reg = registry().regions[a.region]
    out: dict = {"region": a.region, "country": reg.country, "admin_region": reg.admin_region}
    p = {"cc": reg.country, "r": reg.admin_region}
    scope = "status = 'active' AND country_code = :cc AND admin_region = :r"
    async with get_sessionmaker()() as s:
        q = lambda sql, **kw: s.execute(text(sql), {**p, **kw})  # noqa: E731
        out["totals"] = dict(
            (await q(f"SELECT boundary_type, count(*) FROM destinations WHERE {scope} GROUP BY 1")).all()
        )
        out["by_category"] = {
            c: dict(zip(("venues", "mapped", "associated", "point_only"), r, strict=True))
            for c, *r in (
                await q(f"""
                SELECT category, count(*), count(*) FILTER (WHERE boundary_type = 'mapped'),
                       count(*) FILTER (WHERE boundary_type = 'associated'),
                       count(*) FILTER (WHERE boundary_type = 'none')
                FROM destinations WHERE {scope} GROUP BY 1 ORDER BY 2 DESC""")
            ).all()
        }
        checks = []
        for name in SPOT.get(a.region, []):
            row = (
                await q(
                    f"""
                SELECT name, category, subcategory, boundary_type, boundary_confidence, round(boundary_area_m2),
                       osm_type || '/' || osm_id, locality, ST_Y(location::geometry), ST_X(location::geometry)
                FROM destinations WHERE {scope} AND (lower(name) = lower(:n) OR lower(:n) = ANY(
                  SELECT lower(x) FROM unnest(alt_names) x)) ORDER BY boundary_area_m2 DESC NULLS LAST LIMIT 1""",
                    n=name,
                )
            ).first()
            if row is None:
                row = (
                    await q(
                        f"""
                    SELECT name, category, subcategory, boundary_type, boundary_confidence, round(boundary_area_m2),
                           osm_type || '/' || osm_id, locality, ST_Y(location::geometry), ST_X(location::geometry)
                    FROM destinations WHERE {scope} AND similarity(lower(name), lower(:n)) >= 0.5
                    ORDER BY similarity(lower(name), lower(:n)) DESC LIMIT 1""",
                        n=name,
                    )
                ).first()
            checks.append(
                {"query": name, "found": row is not None}
                | (
                    {}
                    if row is None
                    else dict(
                        zip(
                            (
                                "name",
                                "category",
                                "subcategory",
                                "boundary_type",
                                "confidence",
                                "area_m2",
                                "osm_ref",
                                "locality",
                                "lat",
                                "lon",
                            ),
                            row,
                            strict=True,
                        )
                    )
                )
            )
        out["spot_checks"] = checks
        samples = {}
        for cat in SAMPLE_CATEGORIES:
            samples[cat] = [
                dict(zip(("name", "subcategory", "boundary_type", "area_m2", "osm_ref", "merged_refs"), r, strict=True))
                for r in (
                    await q(
                        f"""
                SELECT d.name, d.subcategory, d.boundary_type, round(d.boundary_area_m2), d.osm_type || '/' || d.osm_id,
                       (SELECT count(*) FROM destination_osm_refs r WHERE r.destination_id = d.id AND r.role = 'merged')
                FROM destinations d WHERE {scope.replace("status", "d.status")} AND d.category = :c
                ORDER BY d.boundary_area_m2 DESC NULLS LAST, d.name LIMIT 5""",
                        c=cat,
                    )
                ).all()
            ]
        samples["point_only"] = [
            dict(zip(("name", "category", "osm_ref"), r, strict=True))
            for r in (
                await q(f"""
            SELECT name, category, osm_type || '/' || osm_id FROM destinations WHERE {scope}
              AND boundary_type = 'none' ORDER BY name LIMIT 10""")
            ).all()
        ]
        out["samples"] = samples
        merges = (
            await q(f"""
            SELECT d.name, d.category, d.osm_type || '/' || d.osm_id, r.osm_type || '/' || r.osm_id
            FROM destination_osm_refs r JOIN destinations d ON d.id = r.destination_id
            WHERE r.role = 'merged' AND {
                scope.replace("status", "d.status")
                .replace("country_code", "d.country_code")
                .replace("admin_region", "d.admin_region")
            }""")
        ).all()
        out["merged_examples"] = [dict(zip(("name", "category", "primary", "merged"), m, strict=True)) for m in merges]
        refs = (
            await q(
                f"""
            SELECT id, name, category, osm_type || '/' || osm_id, osm_version, boundary_area_m2 FROM destinations
            WHERE {scope} AND boundary_type = 'mapped' AND osm_type IN ('way','relation')
            ORDER BY md5(id::text) LIMIT :n""",
                n=a.geometry_samples,
            )
        ).all()
        comps = []
        async with httpx.AsyncClient(timeout=60, headers={"User-Agent": UA}) as client:
            for did, name, cat, ref, ver, area in refs:
                v, wkt = await fetch_osm(client, ref)
                if wkt is None:
                    comps.append({"name": name, "osm_ref": ref, "fetched": False})
                    continue
                m = (
                    await q(
                        """
                    WITH f AS (SELECT ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_BuildArea(ST_Collect(
                                 ST_GeomFromText(:w, 4326)))), 3)) g)
                    SELECT ST_Area(geography(f.g)), ST_HausdorffDistance(geography(f.g)::geometry, d.boundary::geometry)
                             * 111320, ST_Area(geography(ST_SymDifference(f.g, d.boundary::geometry)))
                    FROM f, destinations d WHERE d.id = :id""",
                        w=wkt,
                        id=did,
                    )
                ).first()
                comps.append(
                    {
                        "name": name,
                        "category": cat,
                        "osm_ref": ref,
                        "stored_version": ver,
                        "osm_version_now": v,
                        "stored_area_m2": round(area),
                        "osm_area_m2": round(m[0]) if m[0] else None,
                        "area_diff_pct": round(100 * abs(m[0] - area) / area, 3) if m[0] else None,
                        "hausdorff_m_approx": round(m[1], 2) if m[1] is not None else None,
                        "symmetric_difference_m2": round(m[2], 1) if m[2] is not None else None,
                    }
                )
        out["geometry_comparison"] = comps
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str))  # noqa: ASYNC240
    print(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
