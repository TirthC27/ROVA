"""Engagement operations called from outside the engagement routes."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import (
    ColumnElement,
    String,
    and_,
    case,
    cast,
    delete,
    exists,
    func,
    insert,
    literal,
    or_,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession
from sqlalchemy.orm import aliased

from app.core.db import utcnow
from app.core.models import AuditEvent
from app.domains.crowds.models import CrowdAlertSubscription as Sub
from app.domains.discovery.models import Destination, LocalAwarenessReport
from app.domains.engagement.models import Footprint, WishlistItem

# Append-only audit record that marks a subscription kept on a merged destination. It is never moved later: the user
# may since have cancelled the survivor's alert, and moving this one would turn alerts for the place back on.
_CONFLICT = "destination.alert_conflict"
_SUBSCRIPTION = "crowd_alert_subscription"


@dataclass(frozen=True)
class ReassignmentCounts:
    """Records a reassignment moved (or, for a dry run, would move)."""

    footprints: int = 0
    wishlist_moved: int = 0
    wishlist_merged: int = 0  # saved on both: one saved survivor remains
    alerts_moved: int = 0
    alerts_deduplicated: int = 0  # same trigger level on both
    alert_conflicts: int = 0  # different levels: kept on the merged destination for the user to decide
    local_awareness_posts: int = 0


def _held() -> ColumnElement[bool]:
    return exists().where(
        AuditEvent.target_type == _SUBSCRIPTION,
        AuditEvent.target_id == cast(Sub.id, String),
        AuditEvent.action == _CONFLICT,
    )


async def _count(session: AsyncSession | AsyncConnection, model: type, *where: ColumnElement[bool]) -> int:
    return (await session.execute(select(func.count()).select_from(model).where(*where))).scalar_one()


async def _preview(
    session: AsyncSession | AsyncConnection, merged_id: uuid.UUID, survivor_id: uuid.UUID
) -> ReassignmentCounts:
    saved = aliased(WishlistItem)
    on_both = exists().where(
        saved.user_id == WishlistItem.user_id, saved.destination_id == survivor_id, saved.deleted_at.is_(None)
    )
    live = (WishlistItem.destination_id == merged_id, WishlistItem.deleted_at.is_(None))
    kept = aliased(Sub)
    alerts = (
        await session.execute(
            select(
                func.count().filter(kept.id.is_(None), ~_held()),
                func.count().filter(kept.trigger_level == Sub.trigger_level),
                func.count().filter(
                    or_(kept.trigger_level != Sub.trigger_level, and_(kept.id.is_(None), _held())),
                ),
            )
            .select_from(Sub)
            .outerjoin(kept, and_(kept.user_id == Sub.user_id, kept.destination_id == survivor_id))
            .where(Sub.destination_id == merged_id)
        )
    ).one()
    return ReassignmentCounts(
        footprints=await _count(session, Footprint, Footprint.destination_id == merged_id),
        wishlist_moved=await _count(session, WishlistItem, *live, ~on_both),
        wishlist_merged=await _count(session, WishlistItem, *live, on_both),
        alerts_moved=alerts[0],
        alerts_deduplicated=alerts[1],
        alert_conflicts=alerts[2],
        local_awareness_posts=await _count(
            session, LocalAwarenessReport, LocalAwarenessReport.destination_id == merged_id
        ),
    )


async def _reassign_alerts(
    session: AsyncSession | AsyncConnection, merged_id: uuid.UUID, survivor_id: uuid.UUID
) -> tuple[int, int, int]:
    """(moved, deduplicated, conflicting). A moved row keeps its id, level and delivery state, so notification dedupe
    keys and the throttle still hold. No consent, preference, token or account state is read or written."""
    no_sync = {"synchronize_session": False}
    # Both with the same level: the survivor's subscription stays and takes the later delivery state.
    kept = aliased(Sub)
    removed = (
        delete(Sub)
        .where(
            Sub.destination_id == merged_id,
            exists().where(
                kept.user_id == Sub.user_id,
                kept.destination_id == survivor_id,
                kept.trigger_level == Sub.trigger_level,
            ),
        )
        .returning(Sub.user_id, Sub.last_notified_at, Sub.last_notified_level)
        .cte("removed_alerts")
    )
    newer = or_(Sub.last_notified_at.is_(None), removed.c.last_notified_at > Sub.last_notified_at)
    deduplicated = await session.execute(
        update(Sub)
        .where(Sub.destination_id == survivor_id, Sub.user_id == removed.c.user_id)
        .values(
            last_notified_at=func.greatest(Sub.last_notified_at, removed.c.last_notified_at),
            last_notified_level=case((newer, removed.c.last_notified_level), else_=Sub.last_notified_level),
        ),
        execution_options=no_sync,
    )
    other = aliased(Sub)
    moved = await session.execute(
        update(Sub)
        .where(
            Sub.destination_id == merged_id,
            ~exists().where(other.user_id == Sub.user_id, other.destination_id == survivor_id),
            ~_held(),
        )
        .values(destination_id=survivor_id),
        execution_options=no_sync,
    )
    # What is left cannot be combined safely.
    left = (await session.execute(select(Sub.id, _held()).where(Sub.destination_id == merged_id))).all()
    new = [
        {
            "actor_type": "system",
            "action": _CONFLICT,
            "target_type": _SUBSCRIPTION,
            "target_id": str(ident),
            "details": {"merged": str(merged_id), "survivor": str(survivor_id)},
        }
        for ident, held in left
        if not held
    ]
    if new:
        await session.execute(insert(AuditEvent), new)
    return moved.rowcount, deduplicated.rowcount, len(left)


async def reassign_destination(
    session: AsyncSession | AsyncConnection, merged_id: uuid.UUID, survivor_id: uuid.UUID, *, dry_run: bool = False
) -> ReassignmentCounts:
    """Move users' footprints, saved places, crowd alert subscriptions and Local Awareness posts from a merged
    destination to the survivor. The caller (catalogue identity resolution) decides which destination survives;
    nothing is inferred here. Idempotent; the caller commits. A user who saved both keeps one saved survivor, and the
    merged id becomes a sync tombstone. `dry_run` only counts, and may be asked before the pair is merged."""
    if dry_run:
        if merged_id == survivor_id:
            raise ValueError("reassignment needs two different destinations")
        return await _preview(session, merged_id, survivor_id)
    # A full row lock (not FOR SHARE) also holds back new rows that reference either destination, which would
    # otherwise appear between the statements below. Ordered, so two merges cannot deadlock on the pair.
    rows = await session.execute(
        select(Destination.id, Destination.status, Destination.inactive_reason)
        .where(Destination.id.in_([merged_id, survivor_id]))
        .order_by(Destination.id)
        .with_for_update()
    )
    found = {r.id: (r.status, r.inactive_reason) for r in rows}
    if (
        merged_id == survivor_id
        or found.get(merged_id) != ("inactive", "merged")
        or found.get(survivor_id, ("", None))[0] != "active"
    ):
        raise ValueError("reassignment needs a destination deactivated as merged and a different, active survivor")

    before = await _preview(session, merged_id, survivor_id)  # wishlist split, not known after the upsert
    footprints = await session.execute(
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
        pg_insert(WishlistItem)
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
    alerts_moved, alerts_deduplicated, alert_conflicts = await _reassign_alerts(session, merged_id, survivor_id)
    # Only the link changes: author, timestamps, photo, moderation, expiry and the original place label stay.
    posts = await session.execute(
        update(LocalAwarenessReport)
        .where(LocalAwarenessReport.destination_id == merged_id)
        .values(destination_id=survivor_id, updated_at=LocalAwarenessReport.updated_at)
    )
    return ReassignmentCounts(
        footprints=footprints.rowcount,
        wishlist_moved=before.wishlist_moved,
        wishlist_merged=before.wishlist_merged,
        alerts_moved=alerts_moved,
        alerts_deduplicated=alerts_deduplicated,
        alert_conflicts=alert_conflicts,
        local_awareness_posts=posts.rowcount,
    )
