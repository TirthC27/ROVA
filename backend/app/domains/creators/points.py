"""Append-only points ledger helpers. Every award is keyed (idempotent); corrections are reversals."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.creators.models import PointsLedgerEntry

FOOTPRINT_POINTS = 1
REFERRAL_POINTS = 10


async def award(
    session: AsyncSession,
    user_id: uuid.UUID,
    delta: int,
    reason: str,
    source_type: str,
    source_id: str,
    key: str,
    actor: str = "system",
    note: str | None = None,
) -> int | None:
    res = await session.execute(
        insert(PointsLedgerEntry)
        .values(
            user_id=user_id,
            delta=delta,
            reason=reason,
            source_type=source_type,
            source_id=source_id,
            idempotency_key=key,
            actor=actor,
            note=note,
        )
        .on_conflict_do_nothing(index_elements=["idempotency_key"])
        .returning(PointsLedgerEntry.id)
    )
    return res.scalar_one_or_none()


async def reverse(session: AsyncSession, original_key: str, reason_note: str, actor: str = "system") -> int | None:
    """Reverse an entry exactly once (unique reverses_entry_id). Returns the reversal id, or None."""
    orig = await session.scalar(select(PointsLedgerEntry).where(PointsLedgerEntry.idempotency_key == original_key))
    if orig is None:
        return None
    await session.execute(text("SELECT id FROM users WHERE id=:uid FOR UPDATE"), {"uid": orig.user_id})
    res = await session.execute(
        insert(PointsLedgerEntry)
        .values(
            user_id=orig.user_id,
            delta=-orig.delta,
            reason="reversal",
            source_type=orig.source_type,
            source_id=orig.source_id,
            idempotency_key=f"reversal:{original_key}",
            reverses_entry_id=orig.id,
            actor=actor,
            note=reason_note,
        )
        .on_conflict_do_nothing()
        .returning(PointsLedgerEntry.id)
    )
    return res.scalar_one_or_none()


async def balance(session: AsyncSession, user_id: uuid.UUID) -> int:
    return int(
        await session.scalar(
            select(func.coalesce(func.sum(PointsLedgerEntry.delta), 0)).where(PointsLedgerEntry.user_id == user_id)
        )
        or 0
    )
