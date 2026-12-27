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
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import GeoPoint
from app.domains.crowds.engine import LEVEL_RANK, conditions_for
from app.domains.crowds.schemas import CrowdCondition, QuietAlternative, QuietReason
from app.domains.discovery import service as discovery
from app.domains.discovery.models import Destination, DestinationCategory, DestinationPhoto

CONF = {"high": 1.0, "medium": 0.85, "low": 0.7}


def _available(c: CrowdCondition | None) -> bool:
    return c is not None and c.status in ("observed", "estimated") and c.level is not None


@dataclass(frozen=True)
class Candidates:
    """The part of a ranking that does not depend on crowd data, so one request reads it once."""

    categories: dict[str, DestinationCategory]
    rows: list[Any]  # discovery.nearby() rows without the origin: (Destination, lat, lon, distance)
    photos: dict[uuid.UUID, DestinationPhoto]  # primary photo by destination

    @property
    def destinations(self) -> dict[uuid.UUID, Destination]:
        return {r[0].id: r[0] for r in self.rows}

    @property
    def points(self) -> dict[uuid.UUID, tuple[float, float]]:
        return {d.id: (lat, lon) for d, lat, lon, _ in self.rows}


async def candidates(
    session: AsyncSession, lat: float, lon: float, radius_m: int, origin: Destination | None
) -> Candidates:
    cats = await discovery.category_map(session)
    rows = await discovery.nearby(session, lat, lon, radius_m, 200)
    rows = [r for r in rows if origin is None or r[0].id != origin.id]
    for r in rows:
        # Kept across the commits and possible rollbacks of enrichment: detached objects are never expired.
        session.expunge(r[0])
    photos = await discovery.primary_photos(session, [r[0].id for r in rows])
    return Candidates(cats, rows, photos)


async def rank(
    session: AsyncSession,
    found: Candidates,
    radius_m: int,
    origin: Destination | None,
    origin_crowd: CrowdCondition | None,
    theme: str | None,
    limit: int,
) -> list[QuietAlternative]:
    """Rank the candidates against current cached crowd data (read on every call)."""
    cats = found.categories
    crowd = await conditions_for(session, [r[0].id for r in found.rows])
    origin_cat = cats[origin.category] if origin else None
    out: list[QuietAlternative] = []
    for d, dlat, dlon, dist in found.rows:
        c = crowd[d.id]
        hours = discovery.opening_hours(d, None)
        if hours.open_now is False or c.reason == "closed":
            continue
        if c.reason == "typically_closed" and hours.open_now is not True:
            continue
        reasons: list[QuietReason] = []
        o_ok = _available(origin_crowd)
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
                    QuietReason(
                        code="less_crowded",
                        text=f"{c.level.capitalize()} crowd now vs {origin_crowd.level} at your selected place",
                    )
                )
            elif c.level == "low":
                verification = "verified_low"
                crowd_score = conf
                text = (
                    "Quieter than usual for this place right now (BestTime.app)"
                    if c.basis == "provider_live"
                    else "Low crowd right now"
                )
                reasons.append(QuietReason(code="less_crowded", text=text))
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
            reasons.append(QuietReason(code="unverified_crowd", text=text))
        proximity = max(0.0, 1 - dist / radius_m)
        if dist <= min(5_000, radius_m):
            reasons.append(QuietReason(code="nearby", text=f"{dist / 1000:.1f} km away"))
        cat = cats[d.category]
        sim = 0.3
        if origin_cat:
            if d.category == origin_cat.code:
                sim = 1.0
                reasons.append(QuietReason(code="similar_category", text=f"Also a {cat.label.lower()}"))
            elif cat.similarity_group == origin_cat.similarity_group:
                sim = 0.7
                reasons.append(QuietReason(code="similar_category", text=f"Similar type: {cat.label}"))
        theme_score = 1.0 if theme and cat.theme == theme else 0.0
        if theme_score:
            reasons.append(QuietReason(code="matches_theme", text=f"Matches your {theme} preference"))
        if hours.open_now:
            reasons.append(QuietReason(code="open_now", text="Open now (verified hours)"))
        score = 0.45 * crowd_score + 0.25 * proximity + 0.20 * sim + 0.10 * theme_score
        origin_dist = None
        if origin is not None:
            origin_dist = round(dist, 1)
        ph = found.photos.get(d.id)
        out.append(
            QuietAlternative(
                destination_id=d.id,
                name=d.name,
                category=d.category,
                location=GeoPoint(lat=dlat, lon=dlon),
                distance_m=round(dist, 1),
                distance_from_origin_m=origin_dist,
                crowd=c,
                verification=verification,
                reasons=reasons,
                score=round(score, 4),
                primary_photo_url=ph.thumbnail_url or ph.url if ph else None,
            )
        )
    order = {"verified_quieter": 0, "verified_low": 0, "unverified": 1}
    out.sort(key=lambda a: (order[a.verification], -a.score, str(a.destination_id)))
    return out[:limit]
