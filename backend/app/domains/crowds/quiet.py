"""Quiet Nearby ranking.

Candidates: publicly visible destinations within the radius (excluding the origin) that are not known to be closed now.
A place reviewed as a private residence or not for visitors is never a candidate.

Only readings from an authorized source (counts or capacity shares) are comparable between places. BestTime live and
ROVA contributor levels are relative to each venue's own history, so they never support a "quieter than" claim
(FINDING-1004). A candidate is `verified_quieter` only when both the origin and the candidate have a current
authorized-source reading and the candidate's level is lower; `verified_low` when it has current evidence of a low
crowd but nothing comparable for the origin; otherwise `unverified` (offered as discovery only, no quieter claim).
Candidates known to be busier than that allows are excluded.

One real place appears once, and never as an alternative to itself (FINDING-3501): rows are the same place when a
person reviewed them as duplicates, when they share one validated BestTime venue, or when they have the same
normalised name, a compatible category and lie within 300 m. A pair reviewed as distinct is never merged. When any
copy of a place is excluded (closed or too busy), its other copies are excluded too.

All distances are straight-line. Ranking and `distance_from_origin_m` measure from the origin destination;
`distance_m` measures from the user's position when the request sends one with the origin (FINDING-3500).

score = 0.45 * crowd + 0.25 * proximity + 0.20 * category similarity + 0.10 * theme match, where
crowd = 1.0 verified_quieter/verified_low, 0.5 verified moderate below a busy origin; unverified: 0.35 usually quiet
at this hour (typical week), 0.2 nothing known, 0.1 usually moderate or busy;
each verified component is scaled by confidence (high 1.0, medium 0.85, low 0.7).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from sqlalchemy import case, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.db import utcnow
from app.core.geo import distance_m, lat_expr, lon_expr, within_radius
from app.core.schemas import GeoPoint
from app.domains.crowds.besttime import matching
from app.domains.crowds.besttime.models import BestTimeMapping
from app.domains.crowds.engine import LEVEL_RANK, conditions_for
from app.domains.crowds.schemas import CrowdCondition, QuietAlternative, QuietReason
from app.domains.discovery import publication
from app.domains.discovery import service as discovery
from app.domains.discovery.models import Destination, DestinationDuplicateReview

CONF = {"high": 1.0, "medium": 0.85, "low": 0.7}
CANDIDATE_LIMIT = 200
# Only these levels mean the same thing at two different places.
COMPARABLE_BASIS = "authorized_source"
LOW_TEXT = {
    "provider_live": "Low right now compared with this place's own busiest hours (BestTime.app live)",
    "rova_contributor_sample": "Low compared with this place's own usual level (estimate from ROVA participants)",
    "simulated": "Low compared with this place's own usual level (simulated demo data)",
    "authorized_source": "Low crowd reported now by a venue data source",
}


def _available(c: CrowdCondition | None) -> bool:
    return c is not None and c.status in ("observed", "estimated") and c.level is not None


@dataclass(frozen=True, slots=True)
class Candidate:
    """The destination columns ranking, attribution and the response read. A column projection: building 200 ORM
    entities per request was the largest share of Quiet Nearby CPU (BATCH2 report). Attribute names match
    `Destination`, so discovery helpers accept it."""

    id: uuid.UUID
    name: str
    alt_names: list[str] | None
    localized_names: dict[str, str] | None
    category: str
    country_code: str
    timezone: str | None
    opening_hours: list[dict[str, Any]] | None
    hours_verified_at: datetime | None
    source_id: uuid.UUID
    place_id: uuid.UUID | None
    osm_type: str | None


_COLUMNS = tuple(getattr(Destination, f) for f in Candidate.__slots__)


@dataclass(frozen=True, slots=True)
class Place:
    """What decides whether two rows are the same real place."""

    id: uuid.UUID
    category: str
    names: frozenset[str]
    venue_id: str | None = None  # validated BestTime venue
    duplicate_of: frozenset[uuid.UUID] = frozenset()  # reviewed by a person
    distinct_from: frozenset[uuid.UUID] = frozenset()  # reviewed by a person


def _place(d: Any, **kw: Any) -> Place:
    names = matching.name_keys((d.name, *(d.alt_names or ()), *(d.localized_names or {}).values()))
    return Place(d.id, d.category, names, **kw)


def same_place(a: Place, b: Place, metres: float) -> bool:
    if b.id in a.distinct_from or a.id in b.distinct_from:
        return False
    if b.id in a.duplicate_of or a.id in b.duplicate_of or (a.venue_id is not None and a.venue_id == b.venue_id):
        return True
    return metres <= matching.SAME_PLACE_M and bool(a.names & b.names) and matching.compatible(a.category, b.category)


@dataclass(frozen=True)
class Candidates:
    """The part of a ranking that does not depend on crowd data, so one request reads it once."""

    categories: dict[str, Any]
    rows: list[tuple[Candidate, float, float, float]]  # (candidate, lat, lon, distance from the origin), nearest first
    places: dict[uuid.UUID, Place]
    origin_venue: frozenset[uuid.UUID]  # candidates that share the origin's BestTime venue
    from_user: dict[uuid.UUID, float]  # distance from the user, when the request sent a position besides the origin

    @property
    def destinations(self) -> dict[uuid.UUID, Candidate]:
        return {r[0].id: r[0] for r in self.rows}

    @property
    def points(self) -> dict[uuid.UUID, tuple[float, float]]:
        return {d.id: (lat, lon) for d, lat, lon, _ in self.rows}


def _reviewed(state: str) -> Any:
    """Other destination of every reviewed pair in `state`, as one array column of the candidate query."""
    r = DestinationDuplicateReview
    other = case((r.destination_a == Destination.id, r.destination_b), else_=r.destination_a)
    mine = or_(r.destination_a == Destination.id, r.destination_b == Destination.id)
    return select(func.array_agg(other)).where(r.state == state, mine).scalar_subquery()


def _venue_of(dest_id: Any) -> Any:
    m = aliased(BestTimeMapping)
    return select(m.besttime_venue_id).where(m.destination_id == dest_id).scalar_subquery()


async def candidates(
    session: AsyncSession,
    lat: float,
    lon: float,
    radius_m: int,
    origin: Any | None,
    user: tuple[float, float] | None = None,
) -> Candidates:
    """Publicly visible destinations within the radius, nearest first, without the origin (same filter and order as
    `discovery.nearby`). One query, identity evidence included."""
    cats = await discovery.category_map(session)
    dist = distance_m(Destination.location, lat, lon)
    venue = _venue_of(Destination.id)
    q = (
        select(
            *_COLUMNS,
            lat_expr(Destination.location),
            lon_expr(Destination.location),
            dist,
            venue,
            venue == _venue_of(origin.id) if origin is not None else literal(None),
            _reviewed("duplicate"),
            _reviewed("distinct"),
            distance_m(Destination.location, *user) if user is not None else literal(None),
        )
        .where(publication.recommendable(), within_radius(Destination.location, lat, lon, radius_m))
        .order_by(dist, Destination.id)
        .limit(CANDIDATE_LIMIT)
    )
    n = len(_COLUMNS)
    found = Candidates(cats, [], {}, frozenset(), {})
    at_origin = set()
    for r in (await session.execute(q)).all():
        d = Candidate(*r[:n])
        if origin is not None and d.id == origin.id:
            continue
        dlat, dlon, metres, venue_id, shares_origin, duplicates, distinct, user_metres = r[n:]
        found.rows.append((d, dlat, dlon, metres))
        found.places[d.id] = _place(
            d, venue_id=venue_id, duplicate_of=frozenset(duplicates or ()), distinct_from=frozenset(distinct or ())
        )
        if shares_origin:
            at_origin.add(d.id)
        if user_metres is not None:
            found.from_user[d.id] = user_metres
    return replace(found, origin_venue=frozenset(at_origin))


async def with_photos(session: AsyncSession, alts: list[QuietAlternative]) -> list[QuietAlternative]:
    """Attach each shown alternative's primary photo: the bare URL (kept for older clients) and, since contract
    0.13.0, the same credited `Photo` the destination detail returns. Read for the shown alternatives only."""
    if not alts:
        return alts
    photos = await discovery.primary_photos(session, [a.destination_id for a in alts])
    if not photos:
        return alts
    srcs = await discovery.sources_map(session, {p.source_id for p in photos.values()})
    out = []
    for a in alts:
        ph = photos.get(a.destination_id)
        if ph is None:
            out.append(a)
            continue
        src = srcs.get(ph.source_id)
        out.append(
            a.model_copy(
                update={
                    "primary_photo_url": ph.thumbnail_url or ph.url,
                    "primary_photo": discovery.photo_out(ph, src) if src is not None else None,
                }
            )
        )
    return out


async def rank(
    session: AsyncSession,
    found: Candidates,
    radius_m: int,
    origin: Any | None,
    origin_crowd: CrowdCondition | None,
    theme: str | None,
    limit: int,
) -> list[QuietAlternative]:
    """Rank the candidates against current cached crowd data (read on every call)."""
    cats = found.categories
    crowd = await conditions_for(session, [r[0].id for r in found.rows])
    now = utcnow()
    origin_cat = cats[origin.category] if origin else None
    o_ok = _available(origin_crowd)
    # Plain tuples while ranking; Pydantic objects only for the `limit` alternatives returned. Building them for every
    # candidate was about 28 % of rank() CPU (BATCH3 § 5). Same fields, same order, same rounding.
    scored: list[tuple[tuple[int, float, str], tuple]] = []
    order = {"verified_quieter": 0, "verified_low": 0, "unverified": 1}
    origin_place = _place(origin) if origin is not None else None
    excluded: list[tuple[uuid.UUID, float, float]] = []  # closed or too busy: their other copies are excluded too
    for d, dlat, dlon, dist in found.rows:
        place = found.places[d.id]
        if origin_place is not None and (
            same_place(place, origin_place, dist)
            or (d.id in found.origin_venue and origin_place.id not in place.distinct_from)
        ):
            continue  # the selected place itself under another record
        c = crowd[d.id]
        is_open = discovery.open_now(d, now)
        if is_open is False or c.reason == "closed" or (c.reason == "typically_closed" and is_open is not True):
            excluded.append((d.id, dlat, dlon))
            continue
        reasons: list[tuple[str, str]] = []
        # Venue-relative levels (BestTime, contributor samples) are never compared across venues: such a candidate
        # can only be "low right now", never "quieter than your place".
        comparable = o_ok and c.basis == origin_crowd.basis == COMPARABLE_BASIS
        if _available(c):
            assert c.level is not None
            conf = CONF.get(c.confidence or "", 0.85)
            if comparable:
                assert origin_crowd is not None and origin_crowd.level is not None
                if LEVEL_RANK[c.level] >= LEVEL_RANK[origin_crowd.level]:
                    excluded.append((d.id, dlat, dlon))
                    continue  # not quieter: never recommend as an alternative
                verification = "verified_quieter"
                crowd_score = (1.0 if c.level == "low" else 0.5) * conf
                reasons.append(
                    ("less_crowded", f"{c.level.capitalize()} crowd now vs {origin_crowd.level} at your selected place")
                )
            elif c.level == "low":
                verification = "verified_low"
                crowd_score = conf
                reasons.append(("less_crowded", LOW_TEXT.get(c.basis or "", "Low crowd reported right now")))
            else:
                excluded.append((d.id, dlat, dlon))
                continue
        else:
            verification = "unverified"
            # The usual pattern orders unverified places; it is never compared with live or with the origin.
            if c.typical is None:
                crowd_score = 0.2
                text = "No current crowd data; shown as a nearby alternative only"
            else:
                crowd_score = 0.35 if c.typical.level == "low" else 0.1
                usual = {"low": "quiet", "moderate": "moderate", "high": "busy"}[c.typical.level]
                text = f"Typically {usual} at this hour (usual pattern, not live)"
            reasons.append(("unverified_crowd", text))
        proximity = max(0.0, 1 - dist / radius_m)
        if dist <= min(5_000, radius_m):
            whence = f"from {origin.name}" if origin is not None else "away"
            reasons.append(("nearby", f"{dist / 1000:.1f} km {whence} in a straight line"))
        cat = cats[d.category]
        sim = 0.3
        if origin_cat:
            if d.category == origin_cat.code:
                sim = 1.0
                reasons.append(("similar_category", f"Also a {cat.label.lower()}"))
            elif cat.similarity_group == origin_cat.similarity_group:
                sim = 0.7
                reasons.append(("similar_category", f"Similar type: {cat.label}"))
        theme_score = 1.0 if theme and cat.theme == theme else 0.0
        if theme_score:
            reasons.append(("matches_theme", f"Matches your {theme} preference"))
        if is_open:
            reasons.append(("open_now", "Open now (verified hours)"))
        score = round(0.45 * crowd_score + 0.25 * proximity + 0.20 * sim + 0.10 * theme_score, 4)
        key = (order[verification], -score, str(d.id))
        scored.append((key, (d, dlat, dlon, dist, c, verification, reasons, score)))
    scored.sort(key=lambda t: t[0])
    taken = list(excluded)
    shown: list[tuple] = []
    for _, row in scored:
        d, dlat, dlon = row[0], row[1], row[2]
        if any(
            same_place(found.places[d.id], found.places[other], matching.distance_m(dlat, dlon, olat, olon))
            for other, olat, olon in taken
        ):
            continue
        taken.append((d.id, dlat, dlon))
        shown.append(row)
        if len(shown) == limit:
            break
    return [
        QuietAlternative(
            destination_id=d.id,
            name=d.name,
            category=d.category,
            location=GeoPoint(lat=dlat, lon=dlon),
            distance_m=round(found.from_user.get(d.id, dist), 1),
            distance_from_origin_m=round(dist, 1) if origin is not None else None,
            crowd=c,
            verification=verification,
            reasons=[QuietReason(code=code, text=text) for code, text in reasons],
            score=score,
            primary_photo_url=None,  # with_photos() fills it for the alternatives actually shown
        )
        for d, dlat, dlon, dist, c, verification, reasons, score in shown
    ]
