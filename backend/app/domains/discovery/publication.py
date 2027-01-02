"""Publication eligibility: the one definition of which destinations the public API may serve (T03).

With `ROVA_PUBLICATION_FILTER_ENABLED` off (the default) eligibility is `status = 'active'`, as before. With it on, a
destination also needs a `destination_publication` row with status `published`; a destination without a row is not
published, so records added by a catalogue refresh stay private. Every public read path uses `eligible()` (ORM) or
`eligible_sql()` (raw SQL). Administration reads do not.

A record the curation import created is active only while published (B1-02), so that withdrawing it also hides it
when the filter is off. `set_status` keeps that for every caller.

A place a person reviewed as a private residence or as not for visitors is never recommended, with the filter on or
off (FIX A). Lists, search, maps, feeds and Quiet Nearby use `recommendable()`; reading a place by id and a user's own
saved places and footprints stay on `eligible()`. Only that review excludes: never a name, a category or a suspicion,
and an unreviewed place is not excluded.

Recommendations also leave out, without changing any record: a destination under the recommendation hold of the
processed classification (`destination_classifications.hold_reason`) that no person has reviewed, and the surplus record
of a duplicate a person confirmed, while the record to keep is active. Both are reachable by id as before, and neither
affects first-party contribution.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from enum import StrEnum

from sqlalchemy import ColumnElement, and_, exists, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.discovery.models import (
    Destination,
    DestinationClassification,
    DestinationDuplicateReview,
    DestinationPublication,
)
from app.domains.discovery.venues import hygiene
from app.domains.discovery.venues.curation_contract import EDITORIAL_SOURCE


class PublicationStatus(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    PUBLISHED = "published"
    UNPUBLISHED = "unpublished"
    REJECTED = "rejected"


EXCLUDED_SUITABILITY = (hygiene.VisitorSuitability.PRIVATE_RESIDENCE, hygiene.VisitorSuitability.NOT_VISITOR)


class PublicationError(Exception):
    """A publication change that must not happen. `blockers` says why."""

    def __init__(self, blockers: list[hygiene.Blocker]) -> None:
        super().__init__("; ".join(f"{b.code}: {b.detail}" for b in blockers))
        self.blockers = blockers


def publication_filter_enabled() -> bool:
    return get_settings().publication_filter_enabled


def eligible() -> ColumnElement[bool]:
    """WHERE condition for queries that select from `Destination` (not an alias of it)."""
    active = Destination.status == "active"
    if not publication_filter_enabled():
        return active
    return and_(
        active,
        exists(
            select(DestinationPublication.destination_id).where(
                DestinationPublication.destination_id == Destination.id,
                DestinationPublication.status == PublicationStatus.PUBLISHED,
            )
        ),
    )


def visitor_allowed() -> ColumnElement[bool]:
    """False only for a place reviewed as one of `EXCLUDED_SUITABILITY`, whatever its publication status."""
    return ~exists(
        select(DestinationPublication.destination_id).where(
            DestinationPublication.destination_id == Destination.id,
            DestinationPublication.visitor_suitability.in_(EXCLUDED_SUITABILITY),
        )
    )


def visitor_allowed_sql(alias: str = "d") -> str:
    """`visitor_allowed()` for `text()` queries. `alias` as in `eligible_sql()`."""
    if not alias.isidentifier():
        raise ValueError("alias must be an identifier")
    excluded = ", ".join(f"'{s.value}'" for s in EXCLUDED_SUITABILITY)
    return (
        f"NOT EXISTS (SELECT 1 FROM destination_publication vs WHERE vs.destination_id = {alias}.id"  # noqa: S608
        f" AND vs.visitor_suitability IN ({excluded}))"
    )


def _not_held() -> ColumnElement[bool]:
    """False under a classification hold that no person has reviewed: any recorded suitability releases it."""
    reviewed = exists(
        select(DestinationPublication.destination_id).where(
            DestinationPublication.destination_id == DestinationClassification.destination_id,
            DestinationPublication.visitor_suitability != hygiene.VisitorSuitability.UNREVIEWED,
        )
    )
    return ~exists(
        select(DestinationClassification.destination_id).where(
            DestinationClassification.destination_id == Destination.id,
            DestinationClassification.hold_reason.is_not(None),
            ~reviewed,
        )
    )


def _not_surplus_duplicate() -> ColumnElement[bool]:
    """False for the record a person decided not to keep of a duplicate pair, while the kept one is active."""
    kept = aliased(Destination)
    review = DestinationDuplicateReview

    def side(column):  # noqa: ANN001, ANN202 - one anti-join per indexed column
        return ~exists(
            select(review.id).where(
                column == Destination.id,
                review.state == hygiene.DuplicateState.DUPLICATE,
                review.primary_destination_id != Destination.id,
                exists(select(kept.id).where(kept.id == review.primary_destination_id, kept.status == "active")),
            )
        )

    return and_(side(review.destination_a), side(review.destination_b))


def suggestible() -> ColumnElement[bool]:
    """What a path that suggests places requires on top of eligibility."""
    return and_(visitor_allowed(), _not_held(), _not_surplus_duplicate())


def recommendable() -> ColumnElement[bool]:
    """`eligible()` for paths that suggest places to people."""
    return and_(eligible(), suggestible())


def paid_demand_allowed() -> ColumnElement[bool]:
    """False for a place a person confirmed as a private residence: no provider credit is spent on it."""
    return ~exists(
        select(DestinationPublication.destination_id).where(
            DestinationPublication.destination_id == Destination.id,
            DestinationPublication.visitor_suitability == hygiene.VisitorSuitability.PRIVATE_RESIDENCE,
        )
    )


def eligible_sql(alias: str = "d") -> str:
    """The same condition for `text()` queries. `alias` is the destinations alias: a code constant, never input."""
    if not alias.isidentifier():
        raise ValueError("alias must be an identifier")
    sql = f"{alias}.status = 'active'"
    if publication_filter_enabled():
        sql += (
            f" AND EXISTS (SELECT 1 FROM destination_publication dp WHERE dp.destination_id = {alias}.id"  # noqa: S608
            " AND dp.status = 'published')"
        )
    return sql


async def eligible_ids(session: AsyncSession, ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
    """The subset of `ids` the public may see now. Use it to re-check ids taken from a cache or a stored relation."""
    wanted = list(ids)
    if not wanted:
        return set()
    return set(await session.scalars(select(Destination.id).where(Destination.id.in_(wanted), eligible())))


async def is_eligible(session: AsyncSession, destination_id: uuid.UUID) -> bool:
    return bool(await eligible_ids(session, [destination_id]))


async def follows_publication(session: AsyncSession, destination_id: uuid.UUID, status: str) -> bool:
    """True when this is a record the curation import created, it is `status` with no source reason, and so its status
    may follow its publication. An active one that a refresh has since linked to OSM is also a catalogue venue and is
    not hidden."""
    sql = (
        "SELECT 1 FROM destinations d JOIN data_sources s ON s.id = d.source_id WHERE d.id = :i "
        "AND s.key = :k AND d.status = :s AND d.inactive_reason IS NULL"
    )
    if status == "active":
        sql += " AND NOT EXISTS (SELECT 1 FROM destination_osm_refs r WHERE r.destination_id = d.id)"
    return bool(await session.scalar(text(sql), {"i": destination_id, "k": EDITORIAL_SOURCE, "s": status}))


async def _set_destination_status(session: AsyncSession, destination_id: uuid.UUID, status: str) -> None:
    await session.execute(update(Destination).where(Destination.id == destination_id).values(status=status))


async def set_status(
    session: AsyncSession, destination_id: uuid.UUID, status: PublicationStatus, actor: str
) -> DestinationPublication:
    """Create or change the publication record. The caller owns the transaction (no commit here).

    Publishing needs an active destination, a recorded content review (`reviewed_by`, `reviewed_at`) and no hygiene
    blockers; otherwise `PublicationError` is raised and nothing changes.

    Unpublishing or rejecting a record the curation import created also deactivates it, and publishing it again
    reactivates it (its first publication goes through the import)."""
    status = PublicationStatus(status)
    dest_status = await session.scalar(select(Destination.status).where(Destination.id == destination_id))
    if dest_status is None:
        raise PublicationError([hygiene.Blocker("destination_not_found", str(destination_id))])
    row = await session.get(DestinationPublication, destination_id, with_for_update=True)
    if status == PublicationStatus.PUBLISHED:
        reactivated = (
            row is not None
            and row.published_at is not None
            and await follows_publication(session, destination_id, "inactive")
        )
        if reactivated:  # before the blockers: the identity and duplicate checks expect an active record
            await _set_destination_status(session, destination_id, "active")
        blockers = []
        if dest_status != "active" and not reactivated:
            blockers.append(hygiene.Blocker("destination_inactive", "only an active destination can be published"))
        if row is None or not row.reviewed_by or row.reviewed_at is None:
            blockers.append(hygiene.Blocker("not_reviewed", "reviewed_by and reviewed_at are required"))
        blockers += await hygiene.publication_blockers(session, destination_id)
        if blockers:
            if reactivated:
                await _set_destination_status(session, destination_id, "inactive")
            raise PublicationError(blockers)
    elif status in (PublicationStatus.UNPUBLISHED, PublicationStatus.REJECTED) and await follows_publication(
        session, destination_id, "active"
    ):
        await _set_destination_status(session, destination_id, "inactive")
    if row is None:
        row = DestinationPublication(destination_id=destination_id)
        session.add(row)
    row.status = status
    row.status_changed_by = actor
    if status == PublicationStatus.PUBLISHED:
        row.published_at, row.unpublished_at = utcnow(), None
    elif status == PublicationStatus.UNPUBLISHED:
        row.unpublished_at = utcnow()
    await session.flush()
    return row
