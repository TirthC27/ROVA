"""A person's decisions on duplicate pairs, visitor suitability and the geographic check (T05). Each call is audited;
the caller owns the transaction. A decision may withdraw a publication (reversible), which deactivates a record the
curation import created; it never merges or deletes a destination."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit
from app.core.db import utcnow
from app.domains.discovery import publication
from app.domains.discovery.models import Destination, DestinationDuplicateReview, DestinationPublication
from app.domains.discovery.venues.hygiene import DuplicateState, VisitorSuitability, record_duplicate_candidate


def _reviewer(value: str) -> str:
    value = value.strip()
    if not value or len(value) > 64 or "@" in value:
        raise ValueError("reviewer must be a role or initials (1 to 64 characters, no contact data)")
    return value


def _audit(session: AsyncSession, reviewer: str, action: str, target: uuid.UUID, details: dict) -> None:
    audit.record(
        session,
        actor_type="admin",
        actor_id=reviewer,
        action=action,
        target_type="destination",
        target_id=target,
        details=details,
    )


async def _withdraw(session: AsyncSession, destination_id: uuid.UUID, reviewer: str) -> bool:
    status = await session.scalar(
        select(DestinationPublication.status).where(DestinationPublication.destination_id == destination_id)
    )
    if status != publication.PublicationStatus.PUBLISHED:
        return False
    await publication.set_status(session, destination_id, publication.PublicationStatus.UNPUBLISHED, reviewer)
    return True


async def decide_duplicate(
    session: AsyncSession,
    first: uuid.UUID,
    second: uuid.UUID,
    state: DuplicateState,
    reviewer: str,
    primary: uuid.UUID | None = None,
    note: str | None = None,
) -> list[uuid.UUID]:
    """Record the decision on a pair. `primary` is the record to keep (`duplicate`) or the parent (`parent_child`).
    Returns the destinations whose publication was withdrawn: the surplus record of a duplicate."""
    state = DuplicateState(state)
    reviewer = _reviewer(reviewer)
    if state == DuplicateState.PENDING:
        raise ValueError("pending is not a decision")
    if state == DuplicateState.DISTINCT:
        if primary is not None:
            raise ValueError("distinct destinations have no primary record")
    elif primary not in (first, second):
        raise ValueError(f"{state} needs the primary destination, one of the two")
    await record_duplicate_candidate(session, first, second, {"kind": "duplicate", "tier": "manual"})
    a, b = sorted((first, second))
    row = (
        await session.scalars(
            select(DestinationDuplicateReview)
            .where(DestinationDuplicateReview.destination_a == a, DestinationDuplicateReview.destination_b == b)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).one()
    previous = row.state
    row.state, row.primary_destination_id = state, primary
    row.reviewed_by, row.reviewed_at = reviewer, utcnow()
    if note is not None:
        row.note = note[:1000]
    _audit(
        session,
        reviewer,
        "hygiene.duplicate_decision",
        a,
        {"other": str(b), "state": state.value, "previous": previous, "primary": str(primary) if primary else None},
    )
    withdrawn = []
    if state == DuplicateState.DUPLICATE:
        surplus = b if primary == a else a
        if await _withdraw(session, surplus, reviewer):
            withdrawn.append(surplus)
    await session.flush()
    return withdrawn


async def record_review(
    session: AsyncSession,
    destination_id: uuid.UUID,
    reviewer: str,
    suitability: VisitorSuitability | None = None,
    geo_checked: bool = False,
) -> bool:
    """Record visitor suitability and/or the geographic check (identity and pin confirmed against the place).
    Creates a draft publication record when there is none. Anything but `public_visitor` withdraws a publication;
    returns True when it did."""
    reviewer = _reviewer(reviewer)
    if suitability is None and not geo_checked:
        raise ValueError("nothing to record")
    if await session.scalar(select(Destination.id).where(Destination.id == destination_id)) is None:
        raise ValueError(f"destination not found: {destination_id}")
    row = await session.get(DestinationPublication, destination_id, with_for_update=True)
    if row is None:
        row = DestinationPublication(destination_id=destination_id)
        session.add(row)
    details: dict = {}
    if suitability is not None:
        suitability = VisitorSuitability(suitability)
        details = {"visitor_suitability": suitability.value, "previous": row.visitor_suitability}
        row.visitor_suitability = suitability
    if geo_checked:
        row.geo_checked_by, row.geo_checked_at = reviewer, utcnow()
        details["geo_checked"] = True
    await session.flush()
    _audit(session, reviewer, "hygiene.review", destination_id, details)
    withdrawn = suitability not in (None, VisitorSuitability.PUBLIC_VISITOR) and await _withdraw(
        session, destination_id, reviewer
    )
    await session.flush()
    return bool(withdrawn)
