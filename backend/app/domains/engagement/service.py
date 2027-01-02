"""Engagement operations called from outside the engagement routes."""

from __future__ import annotations

import uuid

from sqlalchemy import literal, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from app.core.db import utcnow
from app.domains.discovery.models import Destination
from app.domains.engagement.models import Footprint, WishlistItem


async def reassign_destination(
    session: AsyncSession | AsyncConnection, merged_id: uuid.UUID, survivor_id: uuid.UUID
) -> None:
    """Move users' footprints and saved places from a merged destination to the survivor. The caller (catalogue
    identity resolution) decides which destination survives; nothing is inferred here. Idempotent; the caller
    commits. A user who saved both keeps one saved survivor, and the merged id becomes a sync tombstone."""
    rows = await session.execute(
        select(Destination.id, Destination.status, Destination.inactive_reason)
        .where(Destination.id.in_([merged_id, survivor_id]))
        .with_for_update(read=True)
    )
    found = {r.id: (r.status, r.inactive_reason) for r in rows}
    if (
        merged_id == survivor_id
        or found.get(merged_id) != ("inactive", "merged")
        or found.get(survivor_id, ("", None))[0] != "active"
    ):
        raise ValueError("reassignment needs a destination deactivated as merged and a different, active survivor")

    await session.execute(
        update(Footprint).where(Footprint.destination_id == merged_id).values(destination_id=survivor_id)
    )
    now = utcnow()
    removed = (
        update(WishlistItem)
        .where(WishlistItem.destination_id == merged_id, WishlistItem.deleted_at.is_(None))
        .values(deleted_at=now, updated_at=now)
        .returning(WishlistItem.user_id, WishlistItem.created_at)
        .cte("removed")
    )
    await session.execute(
        insert(WishlistItem)
        .from_select(
            ["user_id", "destination_id", "created_at", "updated_at"],
            select(removed.c.user_id, literal(survivor_id), removed.c.created_at, literal(now)),
        )
        .on_conflict_do_update(
            index_elements=["user_id", "destination_id"],
            set_={"deleted_at": None, "updated_at": now},
            where=WishlistItem.deleted_at.is_not(None),
        )
    )
