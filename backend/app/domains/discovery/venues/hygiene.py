"""Catalogue hygiene (T05): what blocks publication, and duplicate candidates for review.

A destination is publishable only with a valid location and geometry, a recorded geographic check, a visitor
suitability review of `public_visitor`, first-party crowd contribution off when it is sensitive, and no open source
identity conflict or duplicate question. Everything else fails closed. Nothing here merges, deactivates or deletes.
"""

from __future__ import annotations

import uuid
from enum import StrEnum
from typing import Any

from sqlalchemy import and_, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import DataSource
from app.domains.discovery.models import Destination, DestinationDuplicateReview, DestinationPublication
from app.domains.discovery.venues import duplicates
from app.domains.discovery.venues.curation_contract import EDITORIAL_SOURCE
from app.domains.discovery.venues.geo_validation import (
    Blocker,
    category_problems,
    coordinate_problems,
    geometry_problems,
    is_sensitive,
    launch_area_problems,
    location_problems,
)

__all__ = [
    "Blocker",
    "DuplicateState",
    "VisitorSuitability",
    "coordinate_problems",
    "publication_blockers",
    "record_duplicate_candidate",
]


class VisitorSuitability(StrEnum):
    UNREVIEWED = "unreviewed"
    PUBLIC_VISITOR = "public_visitor"
    NOT_VISITOR = "not_visitor"
    PRIVATE_RESIDENCE = "private_residence"


class DuplicateState(StrEnum):
    PENDING = "pending"
    DUPLICATE = "duplicate"
    DISTINCT = "distinct"
    PARENT_CHILD = "parent_child"


_SUITABILITY_BLOCKERS = {
    VisitorSuitability.UNREVIEWED: Blocker(
        "visitor_suitability_unreviewed", "nobody has confirmed that this is a place visitors may go to"
    ),
    VisitorSuitability.NOT_VISITOR: Blocker("not_visitor", "reviewed as not a visitor destination"),
    VisitorSuitability.PRIVATE_RESIDENCE: Blocker("private_residence", "reviewed as a private residence"),
}
# A deactivated counterpart no longer competes. A record the curation import created is inactive while unpublished and
# still does: it can be published (needs the `DataSource` join).
_CAN_BE_PUBLIC = or_(
    Destination.status == "active",
    and_(Destination.inactive_reason.is_(None), DataSource.key == EDITORIAL_SOURCE),
)
_POINT_SQL = text(
    "SELECT ST_Y(CAST(location AS geometry)), ST_X(CAST(location AS geometry)) FROM destinations WHERE id = :id"
)


async def _duplicate_blockers(session: AsyncSession, destination_id: uuid.UUID) -> list[Blocker]:
    """Recorded pairs with an open or adverse decision, then detected pairs nobody has recorded."""
    out: list[Blocker] = []
    reviews = await session.scalars(
        select(DestinationDuplicateReview).where(
            or_(
                DestinationDuplicateReview.destination_a == destination_id,
                DestinationDuplicateReview.destination_b == destination_id,
            )
        )
    )
    recorded: set[uuid.UUID] = set()
    for review in reviews:
        other = review.destination_b if review.destination_a == destination_id else review.destination_a
        recorded.add(other)
        if not await session.scalar(
            select(Destination.id)
            .outerjoin(DataSource, DataSource.id == Destination.source_id)
            .where(Destination.id == other, _CAN_BE_PUBLIC)
        ):
            continue
        if review.state == DuplicateState.PENDING:
            # A proposed sub-feature must be decided before it is published; its parent may go ahead.
            child = review.evidence.get("child") if review.evidence.get("kind") == "parent_child" else None
            if child in (None, str(destination_id)):
                out.append(Blocker("duplicate_review_pending", f"the pair with {other} has no decision"))
        elif review.state == DuplicateState.DUPLICATE:
            if review.primary_destination_id is None:
                out.append(Blocker("duplicate_primary_undecided", f"duplicate of {other}; no record chosen to keep"))
            elif review.primary_destination_id != destination_id:
                out.append(Blocker("marked_duplicate", f"duplicate of {other}, which is the record to keep"))
            else:
                published = await session.scalar(
                    select(DestinationPublication.status).where(DestinationPublication.destination_id == other)
                )
                if published == "published":
                    out.append(Blocker("duplicate_already_published", f"its duplicate {other} is still published"))
    for found in await duplicates.find_candidates(session, focus=destination_id):
        other = found.second if found.first == destination_id else found.first
        if other in recorded or (found.child is not None and found.child != destination_id):
            continue
        out.append(
            Blocker(
                "unreviewed_duplicate_candidate",
                f"{found.tier} candidate {other}: points {found.point_m:.0f} m, edges {found.edge_m:.0f} m apart",
            )
        )
    return out


async def publication_blockers(session: AsyncSession, destination_id: uuid.UUID) -> list[Blocker]:
    """Reasons this destination must not be published; empty when none."""
    d = await session.get(Destination, destination_id, populate_existing=True)
    if d is None:
        return [Blocker("destination_not_found", str(destination_id))]
    publication = await session.get(DestinationPublication, destination_id)
    lat, lon = (await session.execute(_POINT_SQL, {"id": destination_id})).one()

    out = await location_problems(session, lat, lon, d.country_code, d.admin_region)
    out += category_problems(d.category)
    out += await geometry_problems(session, destination_id, publication.boundary_class if publication else None)
    out += await launch_area_problems(session, destination_id, publication.launch_area_code if publication else None)
    if publication is None or not publication.geo_checked_by or publication.geo_checked_at is None:
        out.append(Blocker("geography_not_checked", "geo_checked_by and geo_checked_at are required"))
    suitability = VisitorSuitability(publication.visitor_suitability if publication else "unreviewed")
    if blocker := _SUITABILITY_BLOCKERS.get(suitability):
        out.append(blocker)
    if d.crowd_contribution_eligible and is_sensitive(d.category, d.subcategory):
        out.append(
            Blocker("sensitive_crowd_contribution_enabled", "a sensitive destination takes no first-party crowd data")
        )
    for ref, ids in await duplicates.identity_conflicts(session, destination_id):
        others = ", ".join(str(i) for i in ids if i != destination_id)
        out.append(Blocker("source_identity_conflict", f"OSM object {ref} is also claimed by {others}"))
    out += await _duplicate_blockers(session, destination_id)
    return out


async def record_duplicate_candidate(
    session: AsyncSession, first: uuid.UUID, second: uuid.UUID, evidence: dict[str, Any]
) -> None:
    """Record a pair for human review (order-independent, idempotent). An existing decision is never overwritten.
    The caller owns the transaction."""
    if first == second:
        raise ValueError("a duplicate candidate needs two different destinations")
    a, b = sorted((first, second))
    await session.execute(
        insert(DestinationDuplicateReview)
        .values(id=uuid.uuid4(), destination_a=a, destination_b=b, evidence=evidence)
        .on_conflict_do_nothing(index_elements=["destination_a", "destination_b"])
    )
