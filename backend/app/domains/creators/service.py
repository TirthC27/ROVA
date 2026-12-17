from __future__ import annotations

import re
import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit
from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError, conflict, not_found
from app.domains.billing.models import Entitlement, Purchase
from app.domains.billing.service import current_clause
from app.domains.creators import points
from app.domains.creators.models import (
    Creator,
    CreatorApplication,
    CreatorProgramme,
    CreatorRewardEligibility,
    ReferralAttribution,
)

TRIP_REWARD = "sponsored_international_trip"


def _sqlstate(exc: DBAPIError) -> str | None:
    orig = getattr(exc, "orig", None)
    return getattr(orig, "sqlstate", None) or getattr(getattr(orig, "__cause__", None), "sqlstate", None)


async def programme(session: AsyncSession) -> CreatorProgramme:
    prog = await session.get(CreatorProgramme, 1)
    assert prog is not None, "creator_programme row is created by migration 0002"
    return prog


async def active_creator_count(session: AsyncSession) -> int:
    return int(await session.scalar(select(func.count()).where(Creator.status == "active")) or 0)


async def _referral_code(session: AsyncSession, full_name: str) -> str:
    stem = re.sub(r"[^A-Z0-9]", "", full_name.upper().split(" ")[0])[:10] or "CREATOR"
    candidate = f"ROVA-{stem}"
    while len(candidate) < 6 or await session.scalar(select(Creator.id).where(Creator.referral_code == candidate)):
        candidate = f"ROVA-{stem}-{secrets.token_hex(2).upper()}"
    return candidate


async def approve(
    session: AsyncSession, application_id: uuid.UUID, reviewer: uuid.UUID, note: str | None, request_id: str | None
) -> Creator:
    from app.domains.notifications.service import create_notification

    app_row = await session.get(CreatorApplication, application_id, with_for_update=True)
    if app_row is None:
        raise not_found("application")
    if app_row.status != "pending":
        raise conflict("application_not_pending", f"Application is {app_row.status}.")
    existing = await session.scalar(select(Creator).where(Creator.user_id == app_row.user_id))
    if existing is not None:
        raise conflict("already_creator", "This user already has a creator record.")
    creator = Creator(
        user_id=app_row.user_id,
        application_id=app_row.id,
        referral_code=await _referral_code(session, app_row.full_name),
    )
    try:
        async with session.begin_nested():
            session.add(creator)
            await session.flush()
    except DBAPIError as exc:
        if _sqlstate(exc) == "RV001":
            raise conflict("creator_capacity_reached", "The creator programme is at capacity.") from exc
        raise
    app_row.status, app_row.reviewed_at, app_row.reviewer_user_id, app_row.decision_note = (
        "approved",
        utcnow(),
        reviewer,
        note,
    )
    session.add(
        Entitlement(
            user_id=creator.user_id,
            source="creator_grant",
            creator_id=creator.id,
            status="active",
            is_paid=False,
            starts_at=utcnow(),
            ends_at=None,
        )
    )
    audit.record(
        session,
        actor_type="admin",
        actor_id=reviewer,
        action="creator.approved",
        target_type="creator_application",
        target_id=app_row.id,
        request_id=request_id,
    )
    await create_notification(
        session,
        creator.user_id,
        "creator_application",
        "You're a ROVA creator!",
        "Your application was approved. ROVA Plus is now included with your creator account.",
        deep_link="rova://creator",
        dedupe_key=f"creator_approved:{creator.id}",
        preference="creator_updates",
    )
    return creator


async def reject(
    session: AsyncSession, application_id: uuid.UUID, reviewer: uuid.UUID, note: str | None, request_id: str | None
) -> CreatorApplication:
    app_row = await session.get(CreatorApplication, application_id, with_for_update=True)
    if app_row is None:
        raise not_found("application")
    if app_row.status != "pending":
        raise conflict("application_not_pending", f"Application is {app_row.status}.")
    app_row.status, app_row.reviewed_at, app_row.reviewer_user_id, app_row.decision_note = (
        "rejected",
        utcnow(),
        reviewer,
        note,
    )
    audit.record(
        session,
        actor_type="admin",
        actor_id=reviewer,
        action="creator.rejected",
        target_type="creator_application",
        target_id=app_row.id,
        request_id=request_id,
    )
    return app_row


async def end_creator(
    session: AsyncSession, creator_id: uuid.UUID, status: str, reviewer: uuid.UUID, reason: str, request_id: str | None
) -> Creator:
    c = await session.get(Creator, creator_id, with_for_update=True)
    if c is None:
        raise not_found("creator")
    c.status, c.ended_at = status, utcnow()
    ent = await session.scalar(select(Entitlement).where(Entitlement.creator_id == c.id))
    if ent is not None and ent.status == "active":
        ent.status, ent.ends_at = "revoked", max(utcnow(), ent.starts_at)
    audit.record(
        session,
        actor_type="admin",
        actor_id=reviewer,
        action=f"creator.{status}",
        target_type="creator",
        target_id=c.id,
        request_id=request_id,
        details={"reason": reason},
    )
    return c


# --- Referrals ------------------------------------------------------------------------------


async def attach_referral(session: AsyncSession, user_id: uuid.UUID, code: str) -> ReferralAttribution:
    from datetime import timedelta

    from app.domains.users.models import User

    invalid = ApiError(404, "invalid_referral_code", "This referral code is not valid.")
    creator = await session.scalar(
        select(Creator).where(Creator.referral_code == code.strip().upper(), Creator.status == "active")
    )
    if creator is None:
        raise invalid
    if creator.user_id == user_id:
        raise ApiError(422, "self_referral", "You cannot use your own referral code.")
    if await session.scalar(select(Creator.id).where(Creator.user_id == user_id)):
        raise ApiError(422, "creators_cannot_be_referred", "Creator accounts cannot use referral codes.")
    user = await session.get(User, user_id)
    assert user is not None
    if utcnow() - user.created_at > timedelta(days=get_settings().referral_window_days):
        raise ApiError(422, "referral_window_closed", "Referral codes must be added soon after joining.")
    if await session.scalar(select(Purchase.id).where(Purchase.user_id == user_id, Purchase.is_paid.is_(True))):
        raise ApiError(422, "already_subscribed", "Referral codes can only be used before your first purchase.")
    res = await session.execute(
        insert(ReferralAttribution)
        .values(creator_id=creator.id, referred_user_id=user_id)
        .on_conflict_do_nothing(index_elements=["referred_user_id"])
        .returning(ReferralAttribution.id)
    )
    if res.scalar_one_or_none() is None:
        raise conflict("referral_already_applied", "A referral code has already been applied to this account.")
    attr = await session.scalar(select(ReferralAttribution).where(ReferralAttribution.referred_user_id == user_id))
    assert attr is not None
    return attr


async def on_purchase_paid(session: AsyncSession, purchase: Purchase) -> None:
    """Verified paid conversion (not trial, not test) => referral converted + 10 points to the creator."""
    if purchase.user_id is None or not purchase.is_paid:
        return
    attr = await session.scalar(
        select(ReferralAttribution)
        .where(ReferralAttribution.referred_user_id == purchase.user_id, ReferralAttribution.status == "joined")
        .with_for_update()
    )
    if attr is None:
        return
    creator = await session.get(Creator, attr.creator_id)
    if creator is None or creator.status != "active":
        return
    attr.status, attr.converted_at, attr.converting_purchase_id = "converted", utcnow(), purchase.id
    await points.award(
        session,
        creator.user_id,
        points.REFERRAL_POINTS,
        "verified_referral",
        "referral",
        str(attr.id),
        f"referral:{attr.id}",
    )


async def on_purchase_revoked(session: AsyncSession, purchase: Purchase, reason: str) -> None:
    attr = await session.scalar(
        select(ReferralAttribution)
        .where(ReferralAttribution.converting_purchase_id == purchase.id, ReferralAttribution.status == "converted")
        .with_for_update()
    )
    if attr is None:
        return
    attr.status, attr.reversed_at, attr.reversal_reason = "reversed", utcnow(), reason[:48]
    await points.reverse(session, f"referral:{attr.id}", f"converting purchase {reason}")


async def active_paying_subscribers(session: AsyncSession, creator_id: uuid.UUID) -> int:
    """Referred users with a current, verified, paid *subscription* entitlement (not trial, test or Trip Pass)."""
    now = utcnow()
    return int(
        await session.scalar(
            select(func.count(func.distinct(ReferralAttribution.referred_user_id)))
            .join(Entitlement, Entitlement.user_id == ReferralAttribution.referred_user_id)
            .where(
                ReferralAttribution.creator_id == creator_id,
                ReferralAttribution.status == "converted",
                Entitlement.source == "subscription",
                Entitlement.is_paid.is_(True),
                current_clause(now),
            )
        )
        or 0
    )


async def evaluate_rewards(session: AsyncSession) -> int:
    from app.domains.notifications.service import create_notification

    threshold = get_settings().creator_trip_threshold
    created = 0
    for c in (await session.scalars(select(Creator).where(Creator.status == "active"))).all():
        n = await active_paying_subscribers(session, c.id)
        if n < threshold:
            continue
        res = await session.execute(
            insert(CreatorRewardEligibility)
            .values(creator_id=c.id, reward=TRIP_REWARD, active_paying_subscribers=n, threshold=threshold)
            .on_conflict_do_nothing(constraint="uq_creator_reward")
            .returning(CreatorRewardEligibility.id)
        )
        rid = res.scalar_one_or_none()
        if rid is None:
            continue
        created += 1
        audit.record(
            session,
            actor_type="system",
            actor_id=None,
            action="creator.reward_eligible",
            target_type="creator",
            target_id=c.id,
            details={"active_paying_subscribers": n},
        )
        await create_notification(
            session,
            c.user_id,
            "creator_reward",
            "You've reached 2,500 paid subscribers",
            "Your sponsored trip eligibility is now under review by the ROVA team.",
            deep_link="rova://creator",
            dedupe_key=f"reward:{rid}",
            preference="creator_updates",
        )
    return created
