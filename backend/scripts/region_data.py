"""Real-data pipeline for a region (Goa first; add regions in app/domains/maps/osm_regions.py).

    uv run python scripts/region_data.py import  --region goa      # OSM boundaries + Wikidata/Commons (live APIs)
    uv run python scripts/region_data.py verify  --region goa      # accuracy/licence/relevance report (JSON)
    uv run python scripts/region_data.py snapshot --region goa     # write app/demo/data/<region>_*.json

Works against whatever ROVA_DATABASE_URL points at. In live mode the ingestion toggle must be enabled.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
from collections import Counter
from pathlib import Path

import httpx
from sqlalchemy import func, select, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import dispose_engine, get_sessionmaker  # noqa: E402
from app.domains.discovery import ingestion  # noqa: E402
from app.domains.discovery.models import Place  # noqa: E402
from app.domains.maps import osm_regions  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "app" / "demo" / "data"
BBOX = {"goa": (73.66, 14.74, 74.35, 15.81)}
# Independent spot checks: well-known places, compared against OpenStreetMap (Nominatim) coordinates.
SPOT_CHECKS = {
    "goa": [
        "Cola Beach",
        "Palolem Beach",
        "Agonda Beach",
        "Calangute Beach",
        "Baga Beach",
        "Fort Aguada",
        "Chapora Fort",
        "Dudhsagar Falls",
        "Basilica of Bom Jesus",
        "Butterfly Beach",
        "Cabo de Rama",
        "Anjuna Beach",
        "Arambol Beach",
        "Mollem National Park",
        "Netravali",
    ]
}


def haversine(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


async def cmd_import(region: str) -> None:
    async with get_sessionmaker()() as s:
        ids = await osm_regions.import_region(s, region)
        await s.commit()
        stats = await ingestion.ingest_bbox(s, BBOX[region], within_place_id=ids[region])
        await s.commit()
    print(json.dumps({"places": {k: str(v) for k, v in ids.items()}, "ingestion": stats}))


async def cmd_import_osm(region: str, pbf: str) -> None:
    """Secondary source. Needs `uv sync --group ingest` (pyosmium) and a Geofabrik .osm.pbf covering the region."""
    from app.domains.discovery import osm_ingestion

    feats = await asyncio.to_thread(osm_ingestion.extract_features, pbf, BBOX[region])
    async with get_sessionmaker()() as s:
        region_id = await s.scalar(
            select(Place.id).where(Place.source_ref == f"relation/{osm_regions.REGIONS[region][0].osm_relation}")
        )
        if region_id is None:
            raise SystemExit("import region boundaries first (region_data.py import)")
        stats = await osm_ingestion.ingest_features(s, feats, region_id)
        await s.commit()
    print(json.dumps({"osm": stats}))


async def cmd_verify(region: str) -> dict:
    async with get_sessionmaker()() as s:
        rows = (
            await s.execute(
                text("""
            select d.name, d.category, st_y(d.location::geometry), st_x(d.location::geometry), p.name,
                   d.source_ref, d.description is not null
            from destinations d left join places p on p.id = d.place_id
            join data_sources s on s.id = d.source_id where s.key in ('wikidata', 'osm-destinations')""")
            )
        ).all()
        by_source = dict(
            (
                await s.execute(
                    text(
                        "select s.key, count(*) from destinations d "
                        "join data_sources s on s.id = d.source_id group by 1"
                    )
                )
            ).all()
        )
        with_hours = await s.scalar(text("select count(*) from destinations where opening_hours is not null"))
        photos = (
            await s.execute(
                text("""
            select ph.license_name, ph.author, ph.source_page_url, ph.license_url
            from destination_photos ph join data_sources s on s.id = ph.source_id
            where s.key = 'wikimedia-commons'""")
            )
        ).all()
        region_place = await s.scalar(
            select(Place.id).where(Place.source_ref == f"relation/{osm_regions.REGIONS[region][0].osm_relation}")
        )
        outside = await s.scalar(
            text("""select count(*) from destinations d, places p where p.id = :p
                                         and not st_dwithin(p.boundary, d.location, 1000)"""),
            {"p": region_place},
        )
    by_name = {r[0].lower(): r for r in rows}
    checks = []
    async with httpx.AsyncClient(timeout=30, headers={"User-Agent": osm_regions.USER_AGENT}) as c:
        for name in SPOT_CHECKS.get(region, []):
            ours = by_name.get(name.lower()) or next((r for n, r in by_name.items() if name.lower() in n), None)
            r = await c.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": f"{name}, Goa, India", "format": "jsonv2", "limit": 1},
            )
            osm = r.json()[0] if r.status_code == 200 and r.json() else None
            await asyncio.sleep(1.1)
            entry = {"name": name, "in_rova": ours is not None, "osm_found": osm is not None}
            if ours and osm:
                entry["distance_to_osm_m"] = round(
                    haversine((ours[2], ours[3]), (float(osm["lat"]), float(osm["lon"])))
                )
                entry["rova_name"], entry["qid"], entry["district"] = ours[0], ours[5], ours[4]
            checks.append(entry)
    lic = Counter(p[0] for p in photos)
    report = {
        "region": region,
        "by_source": by_source,
        "with_verified_hours": with_hours,
        "destinations": len(rows),
        "by_category": dict(Counter(r[1] for r in rows).most_common()),
        "by_district": dict(Counter(r[4] for r in rows).most_common()),
        "with_description": sum(1 for r in rows if r[6]),
        "outside_region_boundary": int(outside or 0),
        "photos": len(photos),
        "photo_licences": dict(lic.most_common()),
        "photos_missing_author_or_page": sum(1 for p in photos if not p[1] or not p[2]),
        "spot_checks": checks,
    }
    print(json.dumps(report, indent=1, ensure_ascii=False))
    return report


async def cmd_snapshot(region: str) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    async with get_sessionmaker()() as s:
        places = (
            await s.execute(
                text("""
            select p.kind, p.name, p.admin_name, p.country_code, p.source_ref,
                   st_asgeojson(st_multi(st_simplifypreservetopology(p.boundary::geometry, 0.0008)), 5)
            from places p join data_sources s on s.id = p.source_id where s.key = 'osm-boundaries'
            order by p.kind desc, p.name""")
            )
        ).all()
        dests = (
            await s.execute(
                text("""
            select d.id, d.name, d.category, d.description, st_y(d.location::geometry), st_x(d.location::geometry),
                   d.country_code, d.timezone, d.source_ref, d.source_url, p.source_ref, s.key, d.opening_hours,
                   hs.key
            from destinations d left join places p on p.id = d.place_id
            join data_sources s on s.id = d.source_id left join data_sources hs on hs.id = d.hours_source_id
            where s.key in ('wikidata', 'osm-destinations') order by s.key desc, d.source_ref""")
            )
        ).all()
        photos = {
            r[0]: r
            for r in (
                await s.execute(
                    text("""
            select ph.destination_id, ph.url, ph.thumbnail_url, ph.width, ph.height, ph.author, ph.license_name,
                   ph.license_url, ph.attribution_text, ph.source_ref, ph.source_page_url
            from destination_photos ph""")
                )
            ).all()
        }
    slug = {f"relation/{r.osm_relation}": r.slug for r in osm_regions.REGIONS[region]}
    (DATA / f"{region}_boundaries.json").write_text(
        json.dumps(
            {
                "source": "OpenStreetMap via Nominatim (ODbL 1.0, © OpenStreetMap contributors), simplified 0.0008 deg",
                "regions": [
                    {
                        "slug": slug.get(p[4]),
                        "kind": p[0],
                        "name": p[1],
                        "admin_name": p[2],
                        "country_code": p[3],
                        "osm_ref": p[4],
                        "geojson": json.loads(p[5]),
                    }
                    for p in places
                    if p[4] in slug
                ],
            },
            indent=0,
        )
    )
    items = []
    for d in dests:
        ph = photos.get(d[0])
        items.append(
            {
                "qid": d[8],
                "name": d[1],
                "category": d[2],
                "description": d[3],
                "lat": round(d[4], 6),
                "lon": round(d[5], 6),
                "country_code": d[6],
                "timezone": d[7],
                "source_url": d[9],
                "district_ref": d[10],
                "source": d[11],
                "opening_hours": d[12],
                "hours_source": d[13],
                "photo": None
                if not ph
                else {
                    k: ph[i]
                    for i, k in enumerate(
                        [
                            "_",
                            "url",
                            "thumbnail_url",
                            "width",
                            "height",
                            "author",
                            "license_name",
                            "license_url",
                            "attribution_text",
                            "source_ref",
                            "source_page_url",
                        ]
                    )
                    if k != "_"
                },
            }
        )
    (DATA / f"{region}_destinations.json").write_text(
        json.dumps(
            {
                "source": "Wikidata (CC0) + Wikimedia Commons (per-file free licences) + OpenStreetMap "
                "(ODbL 1.0, © OpenStreetMap contributors); demo seeding snapshot",
                "destinations": items,
            },
            indent=1,
            ensure_ascii=False,
        )
    )
    print(f"wrote {len(places)} places, {len(items)} destinations ({sum(1 for i in items if i['photo'])} with photos)")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["import", "import-osm", "verify", "snapshot"])
    ap.add_argument("--pbf", help="Geofabrik .osm.pbf for import-osm")
    ap.add_argument("--region", default="goa", choices=sorted(osm_regions.REGIONS))
    ap.add_argument("--report")
    a = ap.parse_args()
    try:
        if a.command == "import":
            await cmd_import(a.region)
        elif a.command == "import-osm":
            await cmd_import_osm(a.region, a.pbf)
        elif a.command == "verify":
            rep = await cmd_verify(a.region)
            if a.report:
                Path(a.report).write_text(json.dumps(rep, indent=1, ensure_ascii=False))  # noqa: ASYNC240
        else:
            await cmd_snapshot(a.region)
    finally:
        await dispose_engine()


if __name__ == "__main__":
    _ = func
    asyncio.run(main())
