"""Publication eligibility: the one definition of which destinations the public API may serve (T03).

With `ROVA_PUBLICATION_FILTER_ENABLED` off (the default) eligibility is `status = 'active'`, as before. With it on, a
destination also needs a `destination_publication` row with status `published`; a destination without a row is not
published, so records added by a catalogue refresh stay private. Every public read path uses `eligible()` (ORM) or
`eligible_sql()` (raw SQL). Administration reads do not.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from enum import StrEnum

from sqlalchemy import ColumnElement, and_, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.discovery.models import Destination, DestinationPublication
from app.domains.discovery.venues import hygiene


class PublicationStatus(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    PUBLISHED = "published"
    UNPUBLISHED = "unpublished"
    REJECTED = "rejected"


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


async def set_status(
    session: AsyncSession, destination_id: uuid.UUID, status: PublicationStatus, actor: str
) -> DestinationPublication:
    """Create or change the publication record. The caller owns the transaction (no commit here).

    Publishing needs an active destination, a recorded content review (`reviewed_by`, `reviewed_at`) and no hygiene
    blockers; otherwise `PublicationError` is raised and nothing changes."""
    status = PublicationStatus(status)
    dest_status = await session.scalar(select(Destination.status).where(Destination.id == destination_id))
    if dest_status is None:
        raise PublicationError([hygiene.Blocker("destination_not_found", str(destination_id))])
    row = await session.get(DestinationPublication, destination_id, with_for_update=True)
    if status == PublicationStatus.PUBLISHED:
        blockers = []
        if dest_status != "active":
            blockers.append(hygiene.Blocker("destination_inactive", "only an active destination can be published"))
        if row is None or not row.reviewed_by or row.reviewed_at is None:
            blockers.append(hygiene.Blocker("not_reviewed", "reviewed_by and reviewed_at are required"))
        blockers += await hygiene.publication_blockers(session, destination_id)
        if blockers:
            raise PublicationError(blockers)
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
