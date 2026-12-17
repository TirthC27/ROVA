"""Secondary destination source: OpenStreetMap (ODbL 1.0) from a Geofabrik .osm.pbf extract.

Owner-approved 2026-12-17 as a secondary source after Wikidata. Rules:
* Only named features of mapped tags; nodes and ways (way position = mean of its node locations). Relations
  (e.g. multipolygon protected areas) are not imported.
* Kept only within 1 km of the region boundary (same rule as Wikidata ingestion).
* De-duplication: an OSM feature tagged `wikidata=Q…` that matches an imported Wikidata destination is merged
  (only verified `opening_hours` are added, nothing else is overwritten). A feature within 300 m of an existing
  destination with a similar name (pg_trgm similarity >= 0.4), or within 150 m with the same category, is
  treated as a duplicate and skipped.
* Opening hours are imported only when the OSM value parses with the strict subset parser below; otherwise
  hours stay `unknown`.
* Extracts come from Geofabrik (daily, ODbL). Bulk Overpass queries are avoided per its usage policy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.core.models import DataSource
from app.domains.discovery.models import Destination, Place

OSM_SOURCE = dict(
    key="osm-destinations",
    name="OpenStreetMap",
    kind="destinations",
    license_name="ODbL 1.0",
    license_url="https://opendatacommons.org/licenses/odbl/1-0/",
    attribution_text="© OpenStreetMap contributors",
    terms_url="https://www.openstreetmap.org/copyright",
)
COASTAL_TOLERANCE_M = 1000
DUP_NAME_RADIUS_M = 300
DUP_CATEGORY_RADIUS_M = 150

TAG_MAP: list[tuple[str, re.Pattern[str], str]] = [
    ("natural", re.compile(r"^beach$"), "beach"),
    ("natural", re.compile(r"^bay$"), "bay"),
    ("natural", re.compile(r"^peak$"), "mountain_peak"),
    ("natural", re.compile(r"^cave_entrance$"), "cave"),
    ("waterway", re.compile(r"^waterfall$"), "waterfall"),
    ("tourism", re.compile(r"^viewpoint$"), "viewpoint"),
    ("tourism", re.compile(r"^museum$"), "museum"),
    ("historic", re.compile(r"^(fort|castle)$"), "fort"),
    ("leisure", re.compile(r"^nature_reserve$"), "nature_reserve"),
    ("place", re.compile(r"^(island|islet)$"), "island"),
]


def category_for(tags: dict[str, str]) -> str | None:
    if not tags.get("name"):
        return None
    for key, pat, cat in TAG_MAP:
        if key in tags and pat.match(tags[key]):
            return cat
    return None


@dataclass
class OsmFeature:
    osm_type: str  # node | way
    osm_id: int
    name: str
    category: str
    lat: float
    lon: float
    tags: dict[str, str] = field(default_factory=dict)

    @property
    def ref(self) -> str:
        return f"{self.osm_type}/{self.osm_id}"


# --- opening_hours (strict subset) -------------------------------------------------------------
DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
_TIME = r"([01]\d|2[0-4]):([0-5]\d)"
_RULE = re.compile(
    rf"^((?:Mo|Tu|We|Th|Fr|Sa|Su)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?(?:,(?:Mo|Tu|We|Th|Fr|Sa|Su)"
    rf"(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?)*)\s+(off|{_TIME}-{_TIME}(?:,{_TIME}-{_TIME})*)$"
)


def _expand_days(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        if "-" in part:
            a, b = (DAYS.index(x) for x in part.split("-"))
            out += list(range(a, b + 1)) if a <= b else list(range(a, 7)) + list(range(0, b + 1))
        else:
            out.append(DAYS.index(part))
    return out


def parse_opening_hours(value: str | None) -> list[dict[str, Any]] | None:
    """Supports '24/7', 'Mo-Su 09:00-17:30', 'Tu-Su 10:00-13:00,14:00-17:00; Mo off'. Anything else -> None."""
    if not value:
        return None
    v = value.strip()
    if v == "24/7":
        return [{"day": d, "open": "00:00", "close": "23:59"} for d in range(7)]
    week: dict[int, list[tuple[str, str]] | None] = {}
    for rule in [r.strip() for r in v.split(";") if r.strip()]:
        if re.match(rf"^{_TIME}-{_TIME}(?:,{_TIME}-{_TIME})*$", rule):
            rule = f"Mo-Su {rule}"  # a bare time range applies to every day (OSM opening_hours spec)
        m = _RULE.match(rule)
        if not m:
            return None
        days, times = m.group(1), m.group(2)
        for d in _expand_days(days):
            if times == "off":
                week[d] = None
            else:
                ranges = []
                for tr in times.split(","):
                    o, c = tr.split("-")
                    c = "23:59" if c == "24:00" else c
                    if c == o:
                        return None
                    ranges.append((o, c))
                week[d] = ranges
    out = [{"day": d, "open": o, "close": c} for d in sorted(week) if week[d] for o, c in week[d]]  # type: ignore[union-attr]
    return out or None


# --- PBF extraction (requires the optional `ingest` dependency group: pyosmium) -------------------


def extract_features(pbf_path: str, bbox: tuple[float, float, float, float], progress: Any = print) -> list[OsmFeature]:
    """Two streaming passes, no node-location index:
    1. tag-filtered pass (filters run in C++): named nodes are complete; matching ways record their node ids.
    2. id-filtered node pass: fetch only the coordinates of those way nodes.
    """
    import time

    import osmium
    from osmium import filter as ofilter

    min_lon, min_lat, max_lon, max_lat = bbox
    keys = sorted({k for k, _, _ in TAG_MAP})
    t0 = time.monotonic()
    feats: list[OsmFeature] = []
    ways: list[tuple[int, dict[str, str], str, list[int]]] = []
    needed: set[int] = set()
    seen = 0
    fp = (
        osmium.FileProcessor(pbf_path, osmium.osm.NODE | osmium.osm.WAY)
        .with_filter(ofilter.KeyFilter(*keys))
        .with_filter(ofilter.KeyFilter("name"))
    )
    for obj in fp:
        seen += 1
        tags = {t.k: t.v for t in obj.tags}
        cat = category_for(tags)
        if not cat:
            continue
        if obj.is_node():
            loc = obj.location
            if loc.valid() and min_lat <= loc.lat <= max_lat and min_lon <= loc.lon <= max_lon:
                feats.append(OsmFeature("node", obj.id, tags["name"], cat, loc.lat, loc.lon, tags))
        else:
            refs = [n.ref for n in obj.nodes]
            ways.append((obj.id, tags, cat, refs))
            needed.update(refs)
    progress(
        f"pass 1: {seen} tagged objects, {len(feats)} nodes in bbox, {len(ways)} candidate ways, "
        f"{len(needed)} way nodes needed ({time.monotonic() - t0:.1f}s)"
    )
    t1 = time.monotonic()
    coords: dict[int, tuple[float, float]] = {}
    if needed:
        for n in osmium.FileProcessor(pbf_path, osmium.osm.NODE).with_filter(ofilter.IdFilter(needed)):
            if n.location.valid():
                coords[n.id] = (n.location.lat, n.location.lon)
    progress(f"pass 2: {len(coords)} way-node coordinates ({time.monotonic() - t1:.1f}s)")
    for wid, tags, cat, refs in ways:
        pts = [coords[r] for r in refs if r in coords]
        if not pts:
            continue
        lat, lon = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        if min_lat <= lat <= max_lat and min_lon <= lon <= max_lon:
            feats.append(OsmFeature("way", wid, tags["name"], cat, lat, lon, tags))
    progress(f"done: {len(feats)} features in bbox ({time.monotonic() - t0:.1f}s total)")
    return feats


# --- Ingestion ---------------------------------------------------------------------------------


async def ingest_features(session: AsyncSession, feats: list[OsmFeature], within_place_id: Any) -> dict[str, int]:
    await session.execute(insert(DataSource).values(**OSM_SOURCE).on_conflict_do_nothing())
    src = await session.scalar(select(DataSource.id).where(DataSource.key == OSM_SOURCE["key"]))
    wd = await session.scalar(select(DataSource.id).where(DataSource.key == "wikidata"))
    region_cc = await session.scalar(select(Place.country_code).where(Place.id == within_place_id))
    stats = {
        "features": len(feats),
        "inserted": 0,
        "updated": 0,
        "merged_wikidata": 0,
        "hours_added": 0,
        "duplicate_nearby": 0,
        "outside_boundary": 0,
    }
    for f in feats:
        pt = func.geography(func.ST_SetSRID(func.ST_MakePoint(f.lon, f.lat), 4326))
        inside = await session.scalar(
            select(func.ST_DWithin(Place.boundary, pt, COASTAL_TOLERANCE_M)).where(Place.id == within_place_id)
        )
        if not inside:
            stats["outside_boundary"] += 1
            continue
        hours = parse_opening_hours(f.tags.get("opening_hours"))
        qid = f.tags.get("wikidata")
        if qid and wd is not None:
            existing = await session.scalar(
                select(Destination).where(Destination.source_id == wd, Destination.source_ref == qid)
            )
            if existing is not None:
                stats["merged_wikidata"] += 1
                if hours and existing.opening_hours is None:
                    existing.opening_hours, existing.hours_source_id, existing.hours_verified_at = hours, src, utcnow()
                    stats["hours_added"] += 1
                continue
        own = await session.scalar(
            select(Destination.id).where(Destination.source_id == src, Destination.source_ref == f.ref)
        )
        if own is None:
            dup = await session.scalar(
                select(Destination.id)
                .where(
                    Destination.source_id != src,
                    (
                        (
                            func.ST_DWithin(Destination.location, pt, DUP_NAME_RADIUS_M)
                            & (func.similarity(func.lower(Destination.name), f.name.lower()) >= 0.4)
                        )
                        | (
                            func.ST_DWithin(Destination.location, pt, DUP_CATEGORY_RADIUS_M)
                            & (Destination.category == f.category)
                        )
                    ),
                )
                .limit(1)
            )
            if dup is not None:
                stats["duplicate_nearby"] += 1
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
        values = dict(
            name=f.name[:200],
            category=f.category,
            description=None,
            location=f"SRID=4326;POINT({f.lon} {f.lat})",
            country_code=region_cc or "IN",
            timezone="Asia/Kolkata" if (region_cc or "IN") == "IN" else None,
            place_id=place_id,
            source_id=src,
            source_ref=f.ref,
            source_url=f"https://www.openstreetmap.org/{f.ref}",
            opening_hours=hours,
            hours_source_id=src if hours else None,
            hours_verified_at=utcnow() if hours else None,
            geofence_radius_m=400 if f.category in ("beach", "nature_reserve") else 200,
        )
        await session.execute(
            insert(Destination)
            .values(**values)
            .on_conflict_do_update(
                constraint="uq_destinations_source_ref",
                set_={k: v for k, v in values.items() if k not in ("source_id", "source_ref")}
                | {"updated_at": utcnow()},
            )
        )
        stats["inserted" if own is None else "updated"] += 1
        if hours:
            stats["hours_added"] += 1
    return stats
