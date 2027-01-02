"""Destination ingestion from Wikidata (CC0) with photos from Wikimedia Commons (per-file free licences).

Disabled unless ROVA_WIKIDATA_INGESTION_ENABLED=true (owner approval of the source, BLOCKERS.md B-08).
Only direct instances of mapped classes are imported; nothing is invented. Photos are accepted only with a
free licence, an author and a source page. Upserts are keyed by (source, QID) so re-runs refresh in place.
Usage policy: one SPARQL query per job (bbox capped at 1 square degree), Commons metadata in batches of 50,
identifying User-Agent as required by Wikimedia.
"""

from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError
from app.core.jobs import handler
from app.core.models import DataSource
from app.domains.discovery.editorial import keep_expr
from app.domains.discovery.models import Destination, DestinationPhoto, Place

log = logging.getLogger("rova.ingestion")
WDQS = "https://query.wikidata.org/sparql"
COMMONS = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "ROVA-backend/0.1 (https://github.com/TirthC27/ROVA; data ingestion)"

# Wikidata class -> ROVA category (QIDs verified against wbgetentities on 2026-12-17).
CLASS_MAP: dict[str, str] = {
    "Q40080": "beach",
    "Q23442": "island",
    "Q207524": "island",
    "Q39594": "bay",
    "Q31615": "bay",
    "Q8502": "mountain_peak",
    "Q133056": "mountain_pass",
    "Q39816": "valley",
    "Q2393184": "hill_station",
    "Q6017969": "viewpoint",
    "Q34038": "waterfall",
    "Q23397": "lake",
    "Q4022": "river",
    "Q4421": "forest",
    "Q179049": "nature_reserve",
    "Q46169": "nature_reserve",
    "Q22698": "park",
    "Q1107656": "park",
    "Q35509": "cave",
    "Q1785071": "fort",
    "Q57831": "fort",
    "Q11959973": "beach",
    "Q57821": "fort",
    "Q9259": "heritage_site",
    "Q839954": "heritage_site",
    "Q4989906": "monument",
    "Q44539": "religious_site",
    "Q842402": "religious_site",
    "Q16970": "religious_site",
    "Q32815": "religious_site",
    "Q33506": "museum",
    "Q330284": "market",
    "Q532": "village",
}
SINGLE_TZ = {
    "IN": "Asia/Kolkata",
    "LK": "Asia/Colombo",
    "NP": "Asia/Kathmandu",
    "BT": "Asia/Thimphu",
    "MV": "Indian/Maldives",
}
FREE_LICENCE = re.compile(r"^(CC0|Public domain|PD|CC BY(-SA)? \d\.\d|CC BY(-SA)? \d\.\d [A-Za-z-]+)", re.I)
MAX_BBOX_DEG2 = 1.0
COASTAL_TOLERANCE_M = 1000

SOURCES = {
    "wikidata": dict(
        name="Wikidata",
        kind="destinations",
        license_name="CC0 1.0",
        license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        attribution_text="Data from Wikidata",
        terms_url="https://www.wikidata.org/wiki/Wikidata:Licensing",
    ),
    "wikimedia-commons": dict(
        name="Wikimedia Commons",
        kind="photos",
        license_name="Per file",
        license_url="https://commons.wikimedia.org/wiki/Commons:Licensing",
        attribution_text="Photo via Wikimedia Commons",
        terms_url="https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia",
    ),
}


@dataclass(frozen=True)
class WikidataItem:
    qid: str
    name: str
    description: str | None
    lat: float
    lon: float
    category: str
    country_code: str
    image: str | None


def sparql(bbox: tuple[float, float, float, float]) -> str:
    min_lon, min_lat, max_lon, max_lat = bbox
    classes = " ".join(f"wd:{q}" for q in CLASS_MAP)
    return f"""
SELECT ?item ?itemLabel ?itemDescription ?coord ?class ?cc ?image WHERE {{
  SERVICE wikibase:box {{
    ?item wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerSouthWest "Point({min_lon} {min_lat})"^^geo:wktLiteral .
    bd:serviceParam wikibase:cornerNorthEast "Point({max_lon} {max_lat})"^^geo:wktLiteral .
  }}
  VALUES ?class {{ {classes} }}
  ?item wdt:P31 ?class .
  OPTIONAL {{ ?item wdt:P17/wdt:P297 ?cc . }}
  OPTIONAL {{ ?item wdt:P18 ?image . }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}} LIMIT 2000"""


_POINT = re.compile(r"Point\(([-0-9.eE]+) ([-0-9.eE]+)\)")


def parse_sparql(data: dict[str, Any]) -> list[WikidataItem]:
    seen: dict[str, WikidataItem] = {}
    for b in data.get("results", {}).get("bindings", []):
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        name = b.get("itemLabel", {}).get("value", "")
        m = _POINT.match(b.get("coord", {}).get("value", ""))
        cls = b.get("class", {}).get("value", "").rsplit("/", 1)[-1]
        if not m or not re.match(r"^Q\d+$", qid) or not name or name == qid or cls not in CLASS_MAP:
            continue  # unlabelled items are skipped rather than shown as raw ids
        img = b.get("image", {}).get("value")
        item = WikidataItem(
            qid=qid,
            name=name[:200],
            description=b.get("itemDescription", {}).get("value"),
            lon=float(m.group(1)),
            lat=float(m.group(2)),
            category=CLASS_MAP[cls],
            country_code=b.get("cc", {}).get("value", "").upper()[:2],
            image=unquote(img.rsplit("/", 1)[-1]).replace(" ", "_") if img else None,
        )
        seen.setdefault(qid, item)  # first class wins for items with several classes
    return list(seen.values())


def _strip(v: str | None) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", v or "")).strip()


def parse_commons(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """filename -> photo fields, only for free licences with an author."""
    out: dict[str, dict[str, Any]] = {}
    for page in (data.get("query", {}).get("pages") or {}).values():
        info = (page.get("imageinfo") or [None])[0]
        if not info:
            continue
        meta = info.get("extmetadata", {})
        lic = _strip(meta.get("LicenseShortName", {}).get("value"))
        author = _strip(meta.get("Artist", {}).get("value"))[:300]
        if not lic or not FREE_LICENCE.match(lic) or not author:
            continue
        title = page["title"].removeprefix("File:")
        out[title.replace(" ", "_")] = {
            "url": info.get("url"),
            "thumbnail_url": info.get("thumburl"),
            "width": info.get("width"),
            "height": info.get("height"),
            "author": author,
            "license_name": lic[:100],
            "license_url": meta.get("LicenseUrl", {}).get("value"),
            "attribution_text": f"{author} / {lic} / Wikimedia Commons"[:600],
            "source_page_url": info.get("descriptionurl"),
            "source_ref": title[:500],
        }
    return out


async def _source_id(session: AsyncSession, key: str) -> Any:
    await session.execute(insert(DataSource).values(key=key, **SOURCES[key]).on_conflict_do_nothing())
    return await session.scalar(select(DataSource.id).where(DataSource.key == key))


async def fetch(
    bbox: tuple[float, float, float, float], client: httpx.AsyncClient
) -> tuple[list[WikidataItem], dict[str, dict]]:
    r = await client.get(
        WDQS, params={"query": sparql(bbox), "format": "json"}, headers={"Accept": "application/sparql-results+json"}
    )
    r.raise_for_status()
    items = parse_sparql(r.json())
    photos: dict[str, dict] = {}
    files = sorted({i.image for i in items if i.image})
    for k in range(0, len(files), 50):
        titles = "|".join(f"File:{f.replace('_', ' ')}" for f in files[k : k + 50])
        cr = await client.get(
            COMMONS,
            params={
                "action": "query",
                "format": "json",
                "prop": "imageinfo",
                "iiprop": "url|size|extmetadata",
                "iiurlwidth": 1280,
                "titles": titles,
            },
        )
        cr.raise_for_status()
        photos.update(parse_commons(cr.json()))
    return items, photos


async def ingest_bbox(
    session: AsyncSession,
    bbox: tuple[float, float, float, float],
    client: httpx.AsyncClient | None = None,
    within_place_id: Any = None,
) -> dict[str, int]:
    """Import a bbox. With `within_place_id`, items outside that place's boundary are dropped (geographic
    relevance) and each destination is linked to the smallest place boundary that contains it."""
    area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
    if area > MAX_BBOX_DEG2:
        raise ApiError(422, "bbox_too_large", "Ingestion bbox is limited to 1 square degree per job.")
    own = client is None
    client = client or httpx.AsyncClient(timeout=60, headers={"User-Agent": USER_AGENT})
    wd = await _source_id(session, "wikidata")
    cm = await _source_id(session, "wikimedia-commons")
    try:
        items, photos = await fetch(bbox, client)
    except httpx.HTTPError as exc:
        src = await session.get(DataSource, wd)
        assert src is not None
        src.last_error_at, src.last_error = utcnow(), f"{type(exc).__name__}: {exc}"[:1000]
        await session.commit()
        raise
    finally:
        if own:
            await client.aclose()
    stats = {"items": len(items), "photos": 0, "outside_boundary": 0, "no_country": 0}
    region_cc = (
        await session.scalar(select(Place.country_code).where(Place.id == within_place_id))
        if within_place_id is not None
        else None
    )
    for it in items:
        pt = func.geography(func.ST_SetSRID(func.ST_MakePoint(it.lon, it.lat), 4326))
        place_id = None
        if within_place_id is not None:
            # OSM admin boundaries in India follow the coastline; beaches and islets sit on or just beyond it,
            # so features within COASTAL_TOLERANCE_M of the land boundary count as inside the region.
            inside = await session.scalar(
                select(func.ST_DWithin(Place.boundary, pt, COASTAL_TOLERANCE_M)).where(Place.id == within_place_id)
            )
            if not inside:
                stats["outside_boundary"] += 1
                continue
            place_id = await session.scalar(
                select(Place.id)
                .where(
                    Place.boundary.is_not(None),
                    Place.kind != "state",
                    func.ST_DWithin(Place.boundary, pt, COASTAL_TOLERANCE_M),
                )
                .order_by(func.ST_Distance(Place.boundary, pt), func.ST_Area(Place.boundary))
                .limit(1)
            )
        if not (it.country_code or region_cc):
            stats["no_country"] += 1
            continue
        values = dict(
            name=it.name,
            category=it.category,
            description=it.description,
            description_source_id=wd if it.description else None,
            location=f"SRID=4326;POINT({it.lon} {it.lat})",
            country_code=it.country_code or region_cc,
            timezone=SINGLE_TZ.get(it.country_code or region_cc or ""),
            place_id=place_id,
            source_id=wd,
            source_ref=it.qid,
            source_url=f"https://www.wikidata.org/wiki/{it.qid}",
        )
        updates = {k: v for k, v in values.items() if k not in ("source_id", "source_ref")}
        # keep a timezone set from the IANA polygons (venues pipeline); fill it only when missing
        updates["timezone"] = func.coalesce(Destination.timezone, values["timezone"])
        for column in ("name", "category", "description", "description_source_id", "location", "timezone"):
            updates[column] = keep_expr(column, updates[column])  # editorial content survives a re-run
        dest_id, editorial_fields = (
            await session.execute(
                insert(Destination)
                .values(**values)
                .on_conflict_do_update(constraint="uq_destinations_source_ref", set_=updates | {"updated_at": utcnow()})
                .returning(Destination.id, Destination.editorial_fields)
            )
        ).one()
        ph = photos.get(it.image) if it.image else None
        if ph and ph["url"] and "photos" not in editorial_fields:
            await session.execute(
                insert(DestinationPhoto)
                .values(destination_id=dest_id, source_id=cm, position=0, **ph)
                .on_conflict_do_nothing()
            )
            stats["photos"] += 1
    src = await session.get(DataSource, wd)
    assert src is not None
    src.last_success_at = utcnow()
    return stats


@handler("ingest_wikidata")
async def ingest_job(session: AsyncSession, payload: dict[str, Any]) -> None:
    if not get_settings().wikidata_ingestion_enabled:
        log.warning("ingest_wikidata_disabled")
        return
    stats = await ingest_bbox(session, tuple(payload["bbox"]), within_place_id=payload.get("within_place_id"))
    log.info("ingest_wikidata_done", extra={"job": "ingest_wikidata", "error_code": str(stats)})
