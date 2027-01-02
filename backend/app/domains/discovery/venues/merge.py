"""Duplicate-review administration for confirmed merges: evidence, preview, the approved reassignment and history.

Reads and returns ids, measurements and counts only (no venue names, notes or user data). Nothing here deactivates,
merges or deletes a destination: `merge` runs `reassign_destination` for a pair a reviewer already decided and the
import already marked `merged`. The caller owns the transaction."""

from __future__ import annotations

import uuid
from dataclasses import asdict
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

import app.models  # noqa: F401  (registers every table for the reference count)
from app.core.db import Base
from app.core.models import AuditEvent
from app.domains.discovery.models import DestinationDuplicateReview
from app.domains.discovery.venues import review
from app.domains.discovery.venues.hygiene import DuplicateState
from app.domains.discovery.venues.upsert import decided_survivors
from app.domains.engagement.service import reassign_destination

# Moved by reassign_destination, or review metadata about the pair itself.
_NOT_OTHER = {
    "footprints",
    "wishlist_items",
    "crowd_alert_subscriptions",
    "local_awareness_reports",
    "destination_duplicate_reviews",
}

_GEOGRAPHY_SQL = text("""
    SELECT ST_Distance(a.location, b.location) AS distance_m, a.country_code = b.country_code AS same_country,
           a.admin_region IS NOT DISTINCT FROM b.admin_region AS same_admin_region,
           ST_Intersects(a.boundary, b.boundary) AS boundaries_overlap,
           a.status AS first_status, a.inactive_reason AS first_reason, a.category AS first_category,
           b.status AS second_status, b.inactive_reason AS second_reason, b.category AS second_category
    FROM destinations a, destinations b WHERE a.id = :a AND b.id = :b
""")


def _decision(row: DestinationDuplicateReview | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "first": str(row.destination_a),
        "second": str(row.destination_b),
        "state": row.state,
        "primary": str(row.primary_destination_id) if row.primary_destination_id else None,
        "reviewed_by": row.reviewed_by,
        "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
    }


async def _pair(session: AsyncSession, first: uuid.UUID, second: uuid.UUID) -> DestinationDuplicateReview | None:
    if first == second:
        raise ValueError("a pair needs two different destinations")
    a, b = sorted((first, second))
    return (
        await session.scalars(
            select(DestinationDuplicateReview).where(
                DestinationDuplicateReview.destination_a == a, DestinationDuplicateReview.destination_b == b
            )
        )
    ).one_or_none()


async def _geography(session: AsyncSession, first: uuid.UUID, second: uuid.UUID) -> Any:
    row = (await session.execute(_GEOGRAPHY_SQL, {"a": first, "b": second})).one_or_none()
    if row is None:
        raise ValueError("destination not found")
    return row


async def show(session: AsyncSession, first: uuid.UUID, second: uuid.UUID) -> dict[str, Any]:
    """Identity evidence and a comparison of the two records' geography."""
    row = await _pair(session, first, second)
    g = await _geography(session, first, second)
    return {
        "decision": _decision(row),
        "evidence": row.evidence if row else None,
        "geography": {
            "distance_m": round(g.distance_m, 1),
            "same_country": g.same_country,
            "same_admin_region": g.same_admin_region,
            "boundaries_overlap": g.boundaries_overlap,  # null when either has no boundary
        },
        "destinations": [
            {
                "id": str(first),
                "status": g.first_status,
                "inactive_reason": g.first_reason,
                "category": g.first_category,
            },
            {
                "id": str(second),
                "status": g.second_status,
                "inactive_reason": g.second_reason,
                "category": g.second_category,
            },
        ],
    }


async def _other_references(session: AsyncSession, destination_id: uuid.UUID) -> dict[str, int]:
    """Rows of other tables that reference the destination and stay where they are."""
    out: dict[str, int] = {}
    for table in Base.metadata.sorted_tables:
        columns = [c for c in table.columns if any(k.target_fullname == "destinations.id" for k in c.foreign_keys)]
        if not columns or table.name in _NOT_OTHER or table.name == "destinations":
            continue
        where = or_(*(c == destination_id for c in columns))
        if n := await session.scalar(select(func.count()).select_from(table).where(where)):
            out[table.name] = n
    return out


async def _eligibility(
    session: AsyncSession, first: uuid.UUID, second: uuid.UUID
) -> tuple[uuid.UUID | None, uuid.UUID | None, str | None]:
    """(surplus, survivor, reason). `reason` is None only when the approved reassignment may run."""
    row = await _pair(session, first, second)
    if row is None or row.state != DuplicateState.DUPLICATE or not row.reviewed_at or not row.primary_destination_id:
        return None, None, "no_reviewed_decision"
    primary = row.primary_destination_id
    surplus = row.destination_b if primary == row.destination_a else row.destination_a
    g = await _geography(session, surplus, primary)
    if (g.first_status, g.first_reason) != ("inactive", "merged"):
        return surplus, primary, "surplus_not_merged"
    found = await decided_survivors(await session.connection(), [surplus])
    if found:
        return surplus, found[0][1], None  # the primary, or where later reviewed merges led
    return surplus, primary, "survivor_inactive" if g.second_status != "active" else "ambiguous_decision"


async def preview(session: AsyncSession, first: uuid.UUID, second: uuid.UUID) -> dict[str, Any]:
    """Affected record counts and whether the reassignment may run. Without a decision naming a survivor, both
    directions are counted. Writes nothing."""
    await _geography(session, first, second)
    surplus, survivor, reason = await _eligibility(session, first, second)
    directions = [(surplus, survivor)] if surplus and survivor else [(first, second), (second, first)]
    return {
        "eligible": reason is None,
        "reason": reason,
        "directions": [
            {
                "from": str(old),
                "to": str(new),
                "counts": asdict(await reassign_destination(session, old, new, dry_run=True)),
                "other_references_not_moved": await _other_references(session, old),
            }
            for old, new in directions
        ],
    }


async def merge(
    session: AsyncSession, first: uuid.UUID, second: uuid.UUID, reviewer: str, *, apply: bool = False
) -> dict[str, Any]:
    """Run the approved reassignment for a reviewed pair, or count it (`apply` false)."""
    reviewer = review._reviewer(reviewer)
    surplus, survivor, reason = await _eligibility(session, first, second)
    if reason:
        return {"status": "not_eligible", "reason": reason, "applied": False}
    assert surplus and survivor
    counts = asdict(await reassign_destination(session, surplus, survivor, dry_run=not apply))
    if apply:
        review._audit(
            session, reviewer, "destination.merge_reassigned", surplus, {"survivor": str(survivor), "counts": counts}
        )
        await session.flush()
    return {"status": "ok", "from": str(surplus), "to": str(survivor), "counts": counts, "applied": apply}


async def history(session: AsyncSession, destination_id: uuid.UUID | None = None) -> dict[str, Any]:
    """Past decisions (current state of each reviewed pair) and the audit trail of decisions and reassignments."""
    decisions = (
        select(DestinationDuplicateReview)
        .where(DestinationDuplicateReview.state != DuplicateState.PENDING)
        .order_by(DestinationDuplicateReview.reviewed_at)
    )
    events = (
        select(AuditEvent)
        .where(AuditEvent.action.in_(("hygiene.duplicate_decision", "destination.merge_reassigned")))
        .order_by(AuditEvent.id)
    )
    if destination_id:
        decisions = decisions.where(
            or_(
                DestinationDuplicateReview.destination_a == destination_id,
                DestinationDuplicateReview.destination_b == destination_id,
            )
        )
        ident = str(destination_id)
        events = events.where(
            or_(
                AuditEvent.target_id == ident,
                AuditEvent.details["other"].astext == ident,
                AuditEvent.details["survivor"].astext == ident,
            )
        )
    return {
        "decisions": [_decision(r) for r in await session.scalars(decisions)],
        "events": [
            {
                "action": e.action,
                "reviewer": e.actor_id,
                "at": e.created_at.isoformat(),
                "destination": e.target_id,
                "details": e.details,
            }
            for e in await session.scalars(events)
        ],
    }
