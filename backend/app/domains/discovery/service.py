from __future__ import annotations

import json
import re
import time
import uuid
from collections import OrderedDict
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import Select, and_, func, literal, or_, select, text
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.core import metrics, refcache
from app.core.config import get_settings
from app.core.db import utcnow
from app.core.geo import bbox_envelope, distance_m, lat_expr, lon_expr, within_radius
from app.core.models import DataSource
from app.core.refcache import CategoryRef, DataSourceRef
from app.core.schemas import Freshness, GeoPoint
from app.domains.crowds.engine import conditions_for
from app.domains.discovery import publication
from app.domains.discovery.models import (
    Destination,
    DestinationCategory,
    DestinationOsmRef,
    DestinationPhoto,
    Place,
)
from app.domains.discovery.osm_ingestion import OSM_SOURCE
from app.domains.discovery.schemas import (
    Attribution,
    BoundaryInfo,
    DestinationBoundary,
    DestinationDetail,
    DestinationSummary,
    Navigation,
    OpeningHours,
    OsmObjectRef,
    Photo,
    PlaceRef,
    VenueInfo,
    WeeklyHours,
)

DISCOVERY_MAX_AGE = 300  # seconds a client may treat discovery lists as fresh


def freshness(as_of: datetime | None = None, max_age: int = DISCOVERY_MAX_AGE) -> Freshness:
    now = utcnow()
    return Freshness(
        generated_at=now, as_of=as_of, stale_after=now + timedelta(seconds=max_age), max_age_seconds=max_age
    )


async def category_map(session: AsyncSession) -> dict[str, CategoryRef]:
    """Process-local snapshot (app/core/refcache.py): read from the database at most once per TTL."""
    return await refcache.cache.categories(session)


async def sources_map(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, DataSourceRef]:
    if not ids:
        return {}
    return await refcache.cache.sources(session, set(ids))


# ODbL 4.3 notice for Produced Works (API responses, app screens) that contain content from an ODbL database.
ODBL_NOTICE = "Contains information from {name}, which is made available under the Open Database License (ODbL)."
# Added only once ROVA_OPEN_DATA_URL is set: the derived database is then actually offered there (ODbL 4.6).
DERIVED_DATABASE_NOTICE = " ROVA's venue database derived from it is available under the ODbL at {url}."


def is_odbl(src: DataSource) -> bool:
    return src.license_name.upper().startswith("ODBL")


def attribution(src: DataSource, source_url: str | None = None) -> Attribution:
    notice = database_url = None
    if is_odbl(src):
        database_url = get_settings().open_data_url
        notice = ODBL_NOTICE.format(name=src.name)
        if database_url:
            notice += DERIVED_DATABASE_NOTICE.format(url=database_url)
    return Attribution(
        source_name=src.name,
        license_name=src.license_name,
        license_url=src.license_url,
        text=src.attribution_text,
        source_url=source_url,
        attribution_url=src.terms_url,
        license_notice=notice,
        database_url=database_url,
    )


async def _osm_source(session: AsyncSession) -> DataSourceRef | None:
    return await refcache.cache.source_by_key(session, OSM_SOURCE["key"])


async def attributions_for(
    session: AsyncSession,
    destinations: Iterable[Destination] = (),
    places: Iterable[Place] = (),
    place_ids: Iterable[uuid.UUID] = (),
    source_ids: Iterable[uuid.UUID] = (),
) -> list[Attribution]:
    """Distinct data sources of the destinations and places shown in a response: each destination's source, the
    source of its place, and OpenStreetMap for destinations of another source that carry OSM-derived fields
    (`osm_type` set: name variants, subcategory, boundary, region, timezone). Sources with the same name, licence
    and text (the two OpenStreetMap source rows) appear once. Photos are attributed per photo, not here."""
    dests = list(destinations)
    ids = {d.source_id for d in dests} | {p.source_id for p in places} | set(source_ids)
    pids = {d.place_id for d in dests if d.place_id} | set(place_ids)
    if pids:
        ids |= set((await session.scalars(select(Place.source_id).where(Place.id.in_(pids)).distinct())).all())
    srcs = list((await sources_map(session, ids)).values())
    if any(d.osm_type is not None for d in dests) and not any(s.key == OSM_SOURCE["key"] for s in srcs):
        osm = await _osm_source(session)
        if osm is not None:
            srcs.append(osm)
    out: dict[tuple[str, str, str], Attribution] = {}
    for src in sorted(srcs, key=lambda s: (s.name, s.license_name, s.key)):
        a = attribution(src)
        out.setdefault((a.source_name, a.license_name, a.text), a)
    return list(out.values())


def base_query(lat: float | None = None, lon: float | None = None, *, public: bool = True) -> Select:
    """Destinations the public may see. `public=False` is only for a user's own history (engagement router)."""
    dist = distance_m(Destination.location, lat, lon) if lat is not None and lon is not None else literal(None)
    q = (
        select(
            Destination,
            lat_expr(Destination.location).label("lat"),
            lon_expr(Destination.location).label("lon"),
            dist.label("distance"),
        )
        # Polygons are never loaded for lists or details; GET /destinations/{id}/boundary serves them.
        .options(defer(Destination.boundary))
    )
    return q.where(publication.eligible()) if public else q


async def _photos(
    session: AsyncSession, dest_ids: list[uuid.UUID], primary_only: bool
) -> dict[uuid.UUID, list[DestinationPhoto]]:
    if not dest_ids:
        return {}
    q = select(DestinationPhoto).where(DestinationPhoto.destination_id.in_(dest_ids))
    if primary_only:
        q = q.ext(distinct_on(DestinationPhoto.destination_id)).order_by(
            DestinationPhoto.destination_id, DestinationPhoto.position, DestinationPhoto.id
        )
    else:
        q = q.order_by(DestinationPhoto.destination_id, DestinationPhoto.position, DestinationPhoto.id)
    out: dict[uuid.UUID, list[DestinationPhoto]] = {}
    for p in (await session.scalars(q)).all():
        out.setdefault(p.destination_id, []).append(p)
    return out


async def primary_photos(session: AsyncSession, dest_ids: list[uuid.UUID]) -> dict[uuid.UUID, DestinationPhoto]:
    return {d: p[0] for d, p in (await _photos(session, dest_ids, primary_only=True)).items()}


def photo_out(p: DestinationPhoto, src: DataSource) -> Photo:
    return Photo(
        id=p.id,
        url=p.url,
        thumbnail_url=p.thumbnail_url,
        width=p.width,
        height=p.height,
        author=p.author,
        attribution=Attribution(
            source_name=src.name,
            license_name=p.license_name,
            license_url=p.license_url,
            text=p.attribution_text,
            source_url=p.source_page_url,
        ),
    )


async def _places(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, PlaceRef]:
    if not ids:
        return {}
    rows = (await session.scalars(select(Place).where(Place.id.in_(ids)))).all()
    return {
        p.id: PlaceRef(id=p.id, name=p.name, admin_name=p.admin_name, country_code=p.country_code, kind=p.kind)
        for p in rows
    }


async def summaries(session: AsyncSession, rows: list[Any], with_crowd: bool = True) -> list[DestinationSummary]:
    """rows: results of base_query() -> (Destination, lat, lon, distance)."""
    if not rows:
        return []
    dests = [r[0] for r in rows]
    ids = [d.id for d in dests]
    cats = await category_map(session)
    photos = await _photos(session, ids, primary_only=True)
    srcs = await sources_map(session, {p[0].source_id for p in photos.values()})
    places = await _places(session, {d.place_id for d in dests if d.place_id})
    crowd = await conditions_for(session, ids) if with_crowd else {}
    out = []
    for d, lat, lon, dist in rows:
        ph = photos.get(d.id)
        out.append(
            DestinationSummary(
                id=d.id,
                name=d.name,
                category=d.category,
                category_label=cats[d.category].label,
                subcategory=d.subcategory,
                boundary_type=d.boundary_type,
                location=GeoPoint(lat=lat, lon=lon),
                place=places.get(d.place_id) if d.place_id else None,
                country_code=d.country_code,
                distance_m=round(dist, 1) if dist is not None else None,
                primary_photo=photo_out(ph[0], srcs[ph[0].source_id]) if ph else None,
                is_hidden_gem=d.is_hidden_gem,
                crowd=crowd.get(d.id),
            )
        )
    return out


_TIME_OF_DAY = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def _valid_period(h: Any) -> bool:
    try:
        day, o, c = h["day"], h["open"], h["close"]
        return (
            day in range(7)
            and o != c
            and _TIME_OF_DAY.fullmatch(o) is not None
            and (c == "24:00" or _TIME_OF_DAY.fullmatch(c) is not None)
        )
    except (KeyError, TypeError):
        return False


def _reviewed_hours(d: Any) -> list[dict[str, Any]] | None:
    """Weekly hours that may be served. None (unknown) when nobody reviewed them (`hours_verified_at` is null,
    T07/FINDING-1006) or any period is invalid."""
    if not d.opening_hours or d.hours_verified_at is None or not all(map(_valid_period, d.opening_hours)):
        return None
    return d.opening_hours


def open_now(d: Any, now: datetime | None = None) -> bool | None:
    """Whether verified weekly hours say the place is open now, in the destination's time zone; None when unknown.
    Reads the stored dicts directly (no response objects), so ranking 200 candidates stays cheap. `d` needs
    opening_hours, hours_verified_at and timezone."""
    weekly = _reviewed_hours(d)
    if weekly is None or not d.timezone:
        return None
    try:
        zone = ZoneInfo(d.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return None
    lt = (now or utcnow()).astimezone(zone)
    hm, wd = lt.strftime("%H:%M"), lt.weekday()
    for h in weekly:
        day, o, c = h["day"], h["open"], h["close"]
        if c > o:
            if day == wd and o <= hm < c:
                return True
        elif (day == wd and hm >= o) or (day == (wd - 1) % 7 and hm < c):  # crosses midnight
            return True
    return False


def opening_hours(d: Destination, src_name: str | None, now: datetime | None = None) -> OpeningHours:
    weekly = _reviewed_hours(d)
    if weekly is None:
        return OpeningHours(
            status="unknown", timezone=d.timezone, weekly=[], open_now=None, verified_at=None, source_name=None
        )
    return OpeningHours(
        status="verified",
        timezone=d.timezone,
        weekly=[WeeklyHours(**h) for h in weekly],
        open_now=open_now(d, now),
        verified_at=d.hours_verified_at,
        source_name=src_name,
    )


async def destination_detail(
    session: AsyncSession, dest_id: uuid.UUID, user_id: uuid.UUID | None
) -> DestinationDetail | None:
    from app.domains.engagement.models import WishlistItem

    row = (await session.execute(base_query().where(Destination.id == dest_id))).first()
    if row is None:
        return None
    d: Destination = row[0]
    summary = (await summaries(session, [row]))[0]
    photos = (await _photos(session, [d.id], primary_only=False)).get(d.id, [])
    srcs = await sources_map(
        session,
        {p.source_id for p in photos}
        | {d.source_id}
        | ({d.description_source_id} if d.description_source_id else set())
        | ({d.hours_source_id} if d.hours_source_id else set()),
    )
    cats = await category_map(session)
    group = cats[d.category].similarity_group
    rel_rows = (
        await session.execute(
            base_query(summary.location.lat, summary.location.lon)
            .join(DestinationCategory, DestinationCategory.code == Destination.category)
            .where(
                Destination.id != d.id,
                publication.suggestible(),
                DestinationCategory.similarity_group == group,
                within_radius(Destination.location, summary.location.lat, summary.location.lon, 25_000),
            )
            .order_by(distance_m(Destination.location, summary.location.lat, summary.location.lon))
            .limit(6)
        )
    ).all()
    in_wishlist = None
    if user_id:
        in_wishlist = bool(
            await session.scalar(
                select(WishlistItem.destination_id).where(
                    WishlistItem.user_id == user_id,
                    WishlistItem.destination_id == d.id,
                    WishlistItem.deleted_at.is_(None),
                )
            )
        )
    lat, lon = summary.location.lat, summary.location.lon
    related = await summaries(session, list(rel_rows))
    attributions = await attributions_for(
        session,
        [d, *(r[0] for r in rel_rows)],
        source_ids={x for x in (d.description_source_id, d.hours_source_id) if x},
    )
    if summary.crowd is not None and summary.crowd.source == "besttime":
        from app.domains.crowds.besttime import service as besttime

        attributions.append(await besttime.attribution(session))
    return DestinationDetail(
        **summary.model_dump(),
        description=d.description,
        description_attribution=attribution(srcs[d.description_source_id]) if d.description_source_id else None,
        photos=[photo_out(p, srcs[p.source_id]) for p in photos],
        opening_hours=opening_hours(d, srcs[d.hours_source_id].name if d.hours_source_id else None),
        provenance=attribution(srcs[d.source_id], d.source_url),
        related=related,
        navigation=Navigation(destination=GeoPoint(lat=lat, lon=lon), geo_uri=f"geo:{lat},{lon}?q={lat},{lon}"),
        in_wishlist=in_wishlist,
        updated_at=d.updated_at,
        venue=await venue_info(session, d),
        attributions=attributions,
    )


def _osm_url(ref: str | None) -> str | None:
    return f"https://www.openstreetmap.org/{ref}" if ref else None


def boundary_info(d: Destination) -> BoundaryInfo:
    return BoundaryInfo(
        type=d.boundary_type,
        confidence=d.boundary_confidence,
        source_ref=d.boundary_source_ref,
        source_url=_osm_url(d.boundary_source_ref),
        area_m2=round(d.boundary_area_m2, 1) if d.boundary_area_m2 is not None else None,
        flags=list(d.boundary_flags or []),
        updated_at=d.boundary_updated_at,
    )


async def venue_info(session: AsyncSession, d: Destination) -> VenueInfo:
    refs = (
        await session.scalars(
            select(DestinationOsmRef)
            .where(DestinationOsmRef.destination_id == d.id)
            .order_by(DestinationOsmRef.role.desc(), DestinationOsmRef.osm_type, DestinationOsmRef.osm_id)
        )
    ).all()
    return VenueInfo(
        subcategory=d.subcategory,
        alt_names=list(d.alt_names or []),
        localized_names=dict(d.localized_names or {}),
        admin_region=d.admin_region,
        locality=d.locality,
        website=d.website,
        opening_hours_raw=d.opening_hours_raw,
        osm=[
            OsmObjectRef(
                osm_type=r.osm_type,
                osm_id=r.osm_id,
                role=r.role,
                url=f"https://www.openstreetmap.org/{r.osm_type}/{r.osm_id}",
            )
            for r in refs
        ],
        boundary=boundary_info(d),
        source_updated_at=d.source_updated_at,
        last_synced_at=d.last_synced_at,
    )


METRES_PER_DEGREE = 111_320.0
MAX_FULL_VERTICES = 200_000


async def destination_boundary(
    session: AsyncSession, dest_id: uuid.UUID, detail: str, tolerance_m: float
) -> DestinationBoundary | None:
    """GeoJSON boundary. `simplified` applies ST_SimplifyPreserveTopology with an approximate metric tolerance
    (converted at the equator, so it is finer than requested away from it); the stored source geometry is
    never modified."""
    d = await session.scalar(
        select(Destination)
        .where(Destination.id == dest_id, publication.eligible())
        .options(defer(Destination.boundary))
    )
    if d is None:
        return None
    # The geometry of a destination with OSM identity comes from OpenStreetMap, also when the destination itself
    # was created from another source (e.g. a Wikidata destination enriched by the venue pipeline).
    src = await _osm_source(session) if d.osm_type is not None else None
    src = src or await session.get(DataSource, d.source_id)
    assert src is not None
    geometry = None
    vertices = None
    tol = None
    if d.boundary_type != "none":
        g = func.geometry(Destination.boundary)
        if detail == "simplified":
            tol = tolerance_m
            g = func.ST_SimplifyPreserveTopology(g, tolerance_m / METRES_PER_DEGREE)
        row = (
            await session.execute(select(func.ST_AsGeoJSON(g, 7), func.ST_NPoints(g)).where(Destination.id == dest_id))
        ).first()
        if row and row[0]:
            geometry, vertices = json.loads(row[0]), int(row[1])
    return DestinationBoundary(
        destination_id=d.id,
        boundary=boundary_info(d),
        geometry=geometry,
        detail=detail,  # type: ignore[arg-type]
        tolerance_m=tol,
        vertex_count=vertices,
        attribution=attribution(src, _osm_url(d.boundary_source_ref)),
    )


async def nearby(
    session: AsyncSession,
    lat: float,
    lon: float,
    radius_m: int,
    limit: int,
    after: tuple[float, str] | None = None,
    categories: list[str] | None = None,
    hidden_gems_only: bool = False,
    bbox: tuple[float, float, float, float] | None = None,
    report_distance: bool = True,
) -> list[Any]:
    """Nearest first from (lat, lon). With `bbox`, the area filter is the box instead of the radius (map
    viewport); (lat, lon) is then only the ordering origin, and `report_distance=False` hides the distance."""
    dist = distance_m(Destination.location, lat, lon)
    if bbox is not None:
        q = base_query(lat, lon) if report_distance else base_query()
        q = q.where(func.ST_Intersects(Destination.location, bbox_envelope(*bbox)))
        if not report_distance:
            q = q.add_columns(dist.label("order_distance"))
    else:
        q = base_query(lat, lon).where(within_radius(Destination.location, lat, lon, radius_m))
    q = q.where(publication.suggestible())
    if categories:
        q = q.where(Destination.category.in_(categories))
    if hidden_gems_only:
        q = q.where(Destination.is_hidden_gem.is_(True))
    if after:
        q = q.where(or_(dist > after[0], and_(dist == after[0], Destination.id > uuid.UUID(after[1]))))
    return list((await session.execute(q.order_by(dist, Destination.id).limit(limit))).all())


async def destinations_by_ids(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, Destination]:
    """Full entities (polygons deferred), for the few places a paid provider match needs."""
    if not ids:
        return {}
    rows = await session.scalars(
        select(Destination).where(Destination.id.in_(ids), publication.eligible()).options(defer(Destination.boundary))
    )
    return {d.id: d for d in rows.all()}


async def favourite_counts(session: AsyncSession, dest_ids: list[uuid.UUID], min_cohort: int) -> dict[uuid.UUID, int]:
    """Distinct users who saved or left a community footprint; only counts >= min_cohort are returned."""
    from app.domains.engagement.models import Footprint, WishlistItem

    if not dest_ids:
        return {}
    w = select(WishlistItem.destination_id.label("d"), WishlistItem.user_id.label("u")).where(
        WishlistItem.destination_id.in_(dest_ids), WishlistItem.deleted_at.is_(None)
    )
    f = select(Footprint.destination_id.label("d"), Footprint.user_id.label("u")).where(
        Footprint.destination_id.in_(dest_ids),
        Footprint.visibility == "community",
        Footprint.moderation_status == "visible",
    )
    u = w.union(f).subquery()
    rows = (
        await session.execute(
            select(u.c.d, func.count(func.distinct(u.c.u)))
            .group_by(u.c.d)
            .having(func.count(func.distinct(u.c.u)) >= min_cohort)
        )
    ).all()
    return {d: int(c) for d, c in rows}


async def place_center(session: AsyncSession, place_id: uuid.UUID) -> tuple[Place, float, float] | None:
    row = (
        await session.execute(
            select(Place, lat_expr(Place.location), lon_expr(Place.location)).where(Place.id == place_id)
        )
    ).first()
    return (row[0], row[1], row[2]) if row else None


FUZZY_MIN_LENGTH = 3

# Ranked destination ids per (query, fuzzy, n): location-independent, so every user typing the same text shares it.
# Process-local, bounded by the total number of ranked ids, ROVA_SEARCH_CACHE_SECONDS (0 disables). The catalogue
# changes at most nightly; a cached ranking is used for at most the TTL, and rows are always re-read (status, name,
# distance) from the database.
_search_cache: OrderedDict[tuple[str, bool, int, bool], tuple[float, list[tuple[uuid.UUID, float]]]] = OrderedDict()
SEARCH_CACHE_MAX_IDS = 50_000  # ranked ids across all entries: about 7 MB per process (an entry holds up to 220)
_search_cache_ids = [0]
KNN_WINDOW_FACTOR = 4
KNN_MAX_LENGTH = 5  # 3-5 characters: always GiST KNN; longer: GIN unless the estimate is large (BATCH3 § 3)


def reset_search_cache() -> None:
    _search_cache.clear()
    _search_cache_ids[0] = 0


KNN_ESTIMATE_ROWS = 2000
KNN_PUBLISHED_ROWS = 50_000  # publication filter on: from this many published places, fuzzy search takes the KNN path


async def _many_candidates(session: AsyncSession, ql: str) -> bool:
    """Planner estimate (no execution, about 1 ms) of how many names the GIN query would score. Used only to choose
    between two plans that return the same ranking; it never changes results."""
    plan = await session.scalar(
        text(
            "EXPLAIN (FORMAT JSON) SELECT 1 FROM destinations WHERE status = 'active' "
            "AND (lower(name) % :q OR lower(name) LIKE :p ESCAPE '\\')"
        ),
        {"q": ql, "p": f"{_esc(ql)}%"},
    )
    data = json.loads(plan) if isinstance(plan, str) else plan
    return float(data[0]["Plan"]["Plan Rows"]) >= KNN_ESTIMATE_ROWS


async def _many_published(session: AsyncSession) -> bool:
    """Planner estimate (no execution) of the published set. Like `_many_candidates`, it only chooses between plans."""
    plan = await session.scalar(
        text("EXPLAIN (FORMAT JSON) SELECT 1 FROM destination_publication WHERE status = 'published'")
    )
    data = json.loads(plan) if isinstance(plan, str) else plan
    return float(data[0]["Plan"]["Plan Rows"]) >= KNN_PUBLISHED_ROWS


async def _ranked_destination_ids(session: AsyncSession, ql: str, fuzzy: bool, n: int) -> list[tuple[uuid.UUID, float]]:
    """Top `n` active destinations by (trigram similarity desc, id) among names that are similar (`%`, similarity at
    least pg_trgm.similarity_threshold) or start with the query; prefix matches only when not `fuzzy`.

    Fuzzy, 3-5 characters: an index-ordered KNN scan on the GiST index (`<->` is 1 - similarity, so the order is the
    same) instead of scoring every trigram candidate. Only if it returns fewer than `n` rows are prefix matches below
    the threshold added, in similarity order: every such row ranks below every similar row. The result equals the
    single query it replaces except for the choice among rows of exactly equal similarity at the window edge
    (ADR-B042, BATCH3 § 3)."""
    ttl = get_settings().search_cache_seconds
    filtered = publication.publication_filter_enabled()
    key = (ql, fuzzy, n, filtered)
    now = time.monotonic()
    hit = _search_cache.get(key)
    if hit is not None and ttl > 0 and now - hit[0] < ttl:
        _search_cache.move_to_end(key)
        metrics.registry.inc("search_cache_hit")
        return hit[1]
    metrics.registry.inc("search_cache_miss")
    lname = func.lower(Destination.name)
    sim = func.similarity(lname, ql)
    like = lname.like(f"{_esc(ql)}%", escape="\\")
    active = publication.recommendable()
    if filtered and not (fuzzy and await _many_published(session)):
        # A small published set is ranked in one query: a KNN scan would walk through every unpublished name that is
        # nearer than the published ones. A large one takes the paths below, because this query scores every match
        # (about 750 ms for a common word with the whole catalogue published).
        match = or_(lname.op("%")(ql), like) if fuzzy else like
        q = select(Destination.id, sim).where(active, match)
        rows = list((await session.execute(q.order_by(sim.desc(), Destination.id).limit(n))).all())
    elif fuzzy and len(ql) > KNN_MAX_LENGTH and not await _many_candidates(session, ql):
        # Longer queries usually share few trigrams with most names: the GIN bitmap is faster than a KNN scan.
        # Queries with common words ("park", "street") match thousands of names and take the KNN path (BATCH3 § 3).
        q = select(Destination.id, sim).where(active, or_(lname.op("%")(ql), like))
        rows = list((await session.execute(q.order_by(sim.desc(), Destination.id).limit(n))).all())
    elif fuzzy:
        knn = (lname + " ").self_group()  # the GiST index expression (migration 0017); same similarity as lname
        similar = lname.op("%")(ql)
        # The index yields rows nearest first; ordering the window by (similarity desc, id) keeps the original order
        # except among rows of exactly equal similarity beyond the window (many identical names, ADR-B042).
        window = (
            select(Destination.id.label("id"), sim.label("s"))
            .where(active, knn.op("%")(ql))
            .order_by(knn.op("<->")(ql))
            .limit(max(KNN_WINDOW_FACTOR * n, 84))
            .subquery()
        )
        q = select(window.c.id, window.c.s).order_by(window.c.s.desc(), window.c.id).limit(n)
        rows = list((await session.execute(q)).all())
        if len(rows) < n:
            q = select(Destination.id, sim).where(active, like, ~similar)
            rows += (await session.execute(q.order_by(sim.desc(), Destination.id).limit(n - len(rows)))).all()
    else:
        q = select(Destination.id, sim).where(active, like).order_by(sim.desc(), Destination.id).limit(n)
        rows = list((await session.execute(q)).all())
    ranked = [(r[0], float(r[1])) for r in rows]
    if ttl > 0:
        old = _search_cache.pop(key, None)
        if old is not None:
            _search_cache_ids[0] -= len(old[1])
        _search_cache[key] = (now, ranked)
        _search_cache_ids[0] += len(ranked)
        while _search_cache_ids[0] > SEARCH_CACHE_MAX_IDS and _search_cache:
            _search_cache_ids[0] -= len(_search_cache.popitem(last=False)[1][1])
    return ranked


async def search(
    session: AsyncSession, q: str, lat: float | None, lon: float | None, kind: str, limit: int, offset: int
) -> list[tuple[str, Any, float]]:
    ql = q.lower().strip()
    # Queries under FUZZY_MIN_LENGTH characters match by name prefix only. Trigram similarity of a 1-2 character
    # query matched 20k-180k names per request (0.4-1.1 s of database time, BATCH2 report) and its extra results were
    # mostly abbreviations ("1st St." for "st"). Exact and prefix matches, ranked as before, are kept.
    fuzzy = len(ql) >= FUZZY_MIN_LENGTH
    results: list[tuple[str, Any, float]] = []
    if kind in ("all", "place"):
        sim = func.similarity(func.lower(Place.name), ql)
        plike = func.lower(Place.name).like(f"{_esc(ql)}%", escape="\\")
        rows = (
            await session.execute(
                select(Place, lat_expr(Place.location), lon_expr(Place.location), sim.label("score"))
                .where(or_(func.lower(Place.name).op("%")(ql), plike) if fuzzy else plike)
                .order_by(sim.desc(), Place.population.desc().nulls_last(), Place.id)
                .limit(limit + offset)
            )
        ).all()
        results += [("place", r, float(r[3]) + (0.3 if r[0].name.lower().startswith(ql) else 0)) for r in rows]
    if kind in ("all", "destination"):
        ranked = await _ranked_destination_ids(session, ql, fuzzy, limit + offset)
        if ranked:
            # Re-checked here because the ranking may come from the cache.
            reread = base_query(lat, lon).where(Destination.id.in_([i for i, _ in ranked]), publication.suggestible())
            by_id = {r[0].id: r for r in (await session.execute(reread))}
            for did, sim_value in ranked:
                r = by_id.get(did)
                if r is None:  # deactivated, unpublished or excluded by review since the ranking was cached
                    continue
                score = sim_value + (0.3 if r[0].name.lower().startswith(ql) else 0)
                if r[3] is not None:
                    score += max(0.0, 0.2 * (1 - min(r[3], 200_000) / 200_000))
                results.append(("destination", (*r, sim_value), score))
    results.sort(key=lambda x: (-x[2], str(x[1][0].id)))
    return results[offset : offset + limit]


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
