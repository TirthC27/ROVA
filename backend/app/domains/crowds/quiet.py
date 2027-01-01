"""Quiet Nearby ranking.

Candidates: active destinations within the radius (excluding the origin) that are not known to be closed now.
A candidate is `verified_quieter` only when both the origin and the candidate have current crowd evidence and
the candidate's level is lower; `verified_low` when it has current evidence of a low crowd but there is no
comparable origin evidence; otherwise `unverified` (offered as discovery only, no quieter claim). Candidates
known to be as busy or busier than the origin are excluded.

score = 0.45 * crowd + 0.25 * proximity + 0.20 * category similarity + 0.10 * theme match, where
crowd = 1.0 verified_quieter/verified_low, 0.5 verified moderate below a busy origin; unverified: 0.35 usually quiet
at this hour (typical week), 0.2 nothing known, 0.1 usually moderate or busy;
each verified component is scaled by confidence (high 1.0, medium 0.85, low 0.7).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.core.geo import distance_m, lat_expr, lon_expr, within_radius
from app.core.schemas import GeoPoint
from app.domains.crowds.engine import LEVEL_RANK, conditions_for
from app.domains.crowds.schemas import CrowdCondition, QuietAlternative, QuietReason
from app.domains.discovery import publication
from app.domains.discovery import service as discovery
from app.domains.discovery.models import Destination

CONF = {"high": 1.0, "medium": 0.85, "low": 0.7}
CANDIDATE_LIMIT = 200


def _available(c: CrowdCondition | None) -> bool:
    return c is not None and c.status in ("observed", "estimated") and c.level is not None


@dataclass(frozen=True, slots=True)
class Candidate:
    """The destination columns ranking, attribution and the response read. A column projection: building 200 ORM
    entities per request was the largest share of Quiet Nearby CPU (BATCH2 report). Attribute names match
    `Destination`, so discovery helpers accept it."""

    id: uuid.UUID
    name: str
    category: str
    country_code: str
    timezone: str | None
    opening_hours: list[dict[str, Any]] | None
    hours_verified_at: datetime | None
    source_id: uuid.UUID
    place_id: uuid.UUID | None
    osm_type: str | None


_COLUMNS = tuple(getattr(Destination, f) for f in Candidate.__slots__)


@dataclass(frozen=True)
class Candidates:
    """The part of a ranking that does not depend on crowd data, so one request reads it once."""

    categories: dict[str, Any]
    rows: list[tuple[Candidate, float, float, float]]  # (candidate, lat, lon, distance), nearest first

    @property
    def destinations(self) -> dict[uuid.UUID, Candidate]:
        return {r[0].id: r[0] for r in self.rows}

    @property
    def points(self) -> dict[uuid.UUID, tuple[float, float]]:
        return {d.id: (lat, lon) for d, lat, lon, _ in self.rows}


async def candidates(session: AsyncSession, lat: float, lon: float, radius_m: int, origin: Any | None) -> Candidates:
    """Publicly visible destinations within the radius, nearest first, without the origin (same filter and order as
    `discovery.nearby`)."""
    cats = await discovery.category_map(session)
    dist = distance_m(Destination.location, lat, lon)
    q = (
        select(*_COLUMNS, lat_expr(Destination.location), lon_expr(Destination.location), dist)
        .where(publication.eligible(), within_radius(Destination.location, lat, lon, radius_m))
        .order_by(dist, Destination.id)
        .limit(CANDIDATE_LIMIT)
    )
    n = len(_COLUMNS)
    rows = [
        (Candidate(*r[:n]), r[n], r[n + 1], r[n + 2])
        for r in (await session.execute(q)).all()
        if origin is None or r[0] != origin.id
    ]
    return Candidates(cats, rows)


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
    for d, dlat, dlon, dist in found.rows:
        c = crowd[d.id]
        is_open = discovery.open_now(d, now)
        if is_open is False or c.reason == "closed":
            continue
        if c.reason == "typically_closed" and is_open is not True:
            continue
        reasons: list[tuple[str, str]] = []
        # Provider (BestTime) levels are relative to each venue's own peak, so they are never compared across
        # venues: such a candidate can only be "low right now", never "quieter than your place".
        comparable = o_ok and "provider_live" not in (c.basis, origin_crowd.basis if origin_crowd else None)
        if _available(c):
            assert c.level is not None
            conf = CONF.get(c.confidence or "", 0.85)
            if comparable:
                assert origin_crowd is not None and origin_crowd.level is not None
                if LEVEL_RANK[c.level] >= LEVEL_RANK[origin_crowd.level]:
                    continue  # not quieter: never recommend as an alternative
                verification = "verified_quieter"
                crowd_score = (1.0 if c.level == "low" else 0.5) * conf
                reasons.append(
                    ("less_crowded", f"{c.level.capitalize()} crowd now vs {origin_crowd.level} at your selected place")
                )
            elif c.level == "low":
                verification = "verified_low"
                crowd_score = conf
                text = (
                    "Quieter than usual for this place right now (BestTime.app)"
                    if c.basis == "provider_live"
                    else "Low crowd right now"
                )
                reasons.append(("less_crowded", text))
            else:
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
            reasons.append(("nearby", f"{dist / 1000:.1f} km away"))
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
    return [
        QuietAlternative(
            destination_id=d.id,
            name=d.name,
            category=d.category,
            location=GeoPoint(lat=dlat, lon=dlon),
            distance_m=round(dist, 1),
            distance_from_origin_m=round(dist, 1) if origin is not None else None,
            crowd=c,
            verification=verification,
            reasons=[QuietReason(code=code, text=text) for code, text in reasons],
            score=score,
            primary_photo_url=None,  # with_photos() fills it for the alternatives actually shown
        )
        for _, (d, dlat, dlon, dist, c, verification, reasons, score) in scored[:limit]
    ]
