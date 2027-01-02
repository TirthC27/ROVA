from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit, jobs
from app.core.db import utcnow
from app.core.errors import not_found
from app.domains.users.location import status as location_status
from app.domains.users.models import (
    CONSENT_PURPOSES,
    AuthIdentity,
    User,
    UserConsent,
    UserPreferences,
    UserRole,
)
from app.domains.users.schemas import Consent, Me, Preferences


async def ensure_preferences(session: AsyncSession, user_id: uuid.UUID) -> UserPreferences:
    await session.execute(insert(UserPreferences).values(user_id=user_id).on_conflict_do_nothing())
    prefs = await session.get(UserPreferences, user_id, populate_existing=True)
    assert prefs is not None
    return prefs


async def consent_map(session: AsyncSession, user_id: uuid.UUID) -> dict[str, UserConsent]:
    rows = (await session.scalars(select(UserConsent).where(UserConsent.user_id == user_id))).all()
    return {r.purpose: r for r in rows}


async def has_consent(session: AsyncSession, user_id: uuid.UUID, purpose: str, *, lock: bool = False) -> bool:
    """`lock` holds the consent row (FOR SHARE) until commit: use it before publishing something that depends on the
    consent, so that a concurrent revocation runs entirely before (and is seen) or after (and covers it)."""
    q = select(UserConsent.granted).where(UserConsent.user_id == user_id, UserConsent.purpose == purpose)
    if lock:
        q = q.with_for_update(read=True)
    return bool(await session.scalar(q))


async def build_me(session: AsyncSession, user_id: uuid.UUID) -> Me:
    from app.domains.creators.models import Creator

    user = await session.get(User, user_id)
    if user is None:
        raise not_found("user")
    email = await session.scalar(select(AuthIdentity.email).where(AuthIdentity.user_id == user_id).limit(1))
    roles = sorted((await session.scalars(select(UserRole.role).where(UserRole.user_id == user_id))).all())
    prefs = await ensure_preferences(session, user_id)
    cmap = await consent_map(session, user_id)
    consents = [
        Consent(
            purpose=p,
            granted=bool(cmap[p].granted) if p in cmap else False,
            policy_version=cmap[p].policy_version if p in cmap else None,
            updated_at=cmap[p].updated_at if p in cmap else None,
        )
        for p in CONSENT_PURPOSES
    ]
    is_creator = bool(
        await session.scalar(select(Creator.id).where(Creator.user_id == user_id, Creator.status == "active"))
    )
    return Me(
        id=user.id,
        display_name=user.display_name,
        email=email,
        setup_required=user.display_name is None,
        onboarding_completed_at=user.onboarding_completed_at,
        created_at=user.created_at,
        roles=roles,
        is_creator=is_creator,
        location_authorization=await location_status(session, user_id),
        preferences=Preferences.model_validate(prefs),
        consents=consents,
    )


async def set_consent(
    session: AsyncSession, user_id: uuid.UUID, purpose: str, granted: bool, policy_version: str, request_id: str | None
) -> None:
    from app.domains.crowds.models import CrowdAlertSubscription
    from app.domains.discovery.models import LocalAwarenessReport
    from app.domains.engagement.models import Footprint
    from app.domains.notifications.models import NotificationPreferences

    await session.execute(
        insert(UserConsent)
        .values(user_id=user_id, purpose=purpose, granted=granted, policy_version=policy_version)
        .on_conflict_do_update(
            index_elements=["user_id", "purpose"],
            set_={"granted": granted, "policy_version": policy_version, "updated_at": utcnow()},
        )
    )
    if not granted:
        # Revocation takes effect immediately for everything that depended on the consent.
        if purpose == "community_sharing":
            await session.execute(
                update(Footprint)
                .where(Footprint.user_id == user_id, Footprint.visibility == "community")
                .values(visibility="private")
            )
            await session.execute(
                update(LocalAwarenessReport)
                .where(LocalAwarenessReport.author_user_id == user_id, LocalAwarenessReport.status != "removed")
                .values(status="removed")
            )
        elif purpose == "crowd_alerts":
            await session.execute(delete(CrowdAlertSubscription).where(CrowdAlertSubscription.user_id == user_id))
            await session.execute(
                update(NotificationPreferences)
                .where(NotificationPreferences.user_id == user_id)
                .values(crowd_alerts=False)
            )
        elif purpose == "push_notifications":
            await session.execute(
                update(NotificationPreferences)
                .where(NotificationPreferences.user_id == user_id)
                .values(push_enabled=False)
            )
    audit.record(
        session,
        actor_type="user",
        actor_id=user_id,
        action="consent.updated",
        target_type="user",
        target_id=user_id,
        request_id=request_id,
        details={"purpose": purpose, "granted": granted, "policy_version": policy_version},
    )


async def export_user_data(session: AsyncSession, user_id: uuid.UUID) -> dict[str, Any]:
    """Machine-readable export of personal data held for this user."""
    from app.domains.billing.models import Entitlement, Purchase
    from app.domains.creators.models import CreatorApplication, PointsLedgerEntry, ReferralAttribution
    from app.domains.crowds.models import CrowdAlertSubscription
    from app.domains.discovery.models import LocalAwarenessReport
    from app.domains.engagement.models import Footprint, WishlistItem
    from app.domains.notifications.models import Notification, NotificationPreferences
    from app.domains.support.models import SupportRequest
    from app.domains.users.models import AccountEligibility, PolicyRecord

    def rows(objs: Any, fields: list[str]) -> list[dict[str, Any]]:
        return [{f: getattr(o, f) for f in fields} for o in objs]

    async def all_of(model: Any, where: Any) -> Any:
        return (await session.scalars(select(model).where(where))).all()

    me = await build_me(session, user_id)
    return {
        "profile": me.model_dump(mode="json"),
        "age_eligibility": rows(
            await all_of(AccountEligibility, AccountEligibility.user_id == user_id), ["confirmed_at", "minimum_age"]
        ),
        "policy_records": rows(
            await all_of(PolicyRecord, PolicyRecord.user_id == user_id),
            ["document", "version", "action", "recorded_at", "flow"],
        ),
        "referral": rows(
            await all_of(ReferralAttribution, ReferralAttribution.referred_user_id == user_id),
            ["attributed_at", "status", "source"],
        ),
        "wishlist": rows(
            await all_of(WishlistItem, (WishlistItem.user_id == user_id) & WishlistItem.deleted_at.is_(None)),
            ["destination_id", "created_at"],
        ),
        "footprints": rows(
            await all_of(Footprint, Footprint.user_id == user_id),
            [
                "id",
                "destination_id",
                "visited_at",
                "location_verified",
                "visibility",
                "experience_tags",
                "review",
                "created_at",
            ],
        ),
        "local_awareness_reports": rows(
            await all_of(LocalAwarenessReport, LocalAwarenessReport.author_user_id == user_id),
            ["id", "category", "title", "body", "location_label", "status", "created_at"],
        ),
        "crowd_alerts": rows(
            await all_of(CrowdAlertSubscription, CrowdAlertSubscription.user_id == user_id),
            ["destination_id", "trigger_level", "created_at"],
        ),
        "notification_preferences": rows(
            await all_of(NotificationPreferences, NotificationPreferences.user_id == user_id),
            ["push_enabled", "crowd_alerts", "community_activity", "creator_updates", "subscription_updates"],
        ),
        "notifications": rows(
            await all_of(Notification, Notification.user_id == user_id),
            ["id", "type", "title", "created_at", "read_at"],
        ),
        "entitlements": rows(
            await all_of(Entitlement, Entitlement.user_id == user_id), ["source", "status", "starts_at", "ends_at"]
        ),
        "purchases": rows(
            await all_of(Purchase, Purchase.user_id == user_id),
            ["provider", "product_id", "kind", "state", "started_at", "expires_at"],
        ),
        "creator_applications": rows(
            await all_of(CreatorApplication, CreatorApplication.user_id == user_id),
            ["id", "status", "instagram_handle", "x_handle", "audience_range", "submitted_at"],
        ),
        "points_ledger": rows(
            await all_of(PointsLedgerEntry, PointsLedgerEntry.user_id == user_id), ["delta", "reason", "created_at"]
        ),
        "support_requests": rows(
            await all_of(SupportRequest, SupportRequest.user_id == user_id),
            ["id", "category", "subject", "created_at", "status"],
        ),
    }


async def subscription_renewing(session: AsyncSession, user_id: uuid.UUID) -> bool:
    from app.domains.billing.models import Purchase

    return bool(
        await session.scalar(
            select(Purchase.id)
            .where(
                Purchase.user_id == user_id,
                Purchase.kind == "subscription",
                Purchase.auto_renewing.is_(True),
                Purchase.state.in_(("active", "in_grace", "on_hold")),
            )
            .limit(1)
        )
    )


async def delete_account(session: AsyncSession, user_id: uuid.UUID, request_id: str | None) -> bool:
    """Permanently delete the user and all personal data, and commit. Only the cleanup of an expired deletion
    request calls this (users/deletion.py). Returns True if a paid subscription was still renewing. Repeating it
    for a deleted account does nothing.

    Retained after deletion (unlinked from the person): purchases and billing events (financial records,
    user_id set NULL), audit events and the deletion tombstone, which hold the random account id only. Crowd
    observations are never linked to users and expire on their own retention schedule. Presence records and
    retained observations are keyed by a hash of the user id and are deleted here, under the account's presence
    lock. Photo files are removed by a job queued in the same transaction, so a failed removal is retried.
    """
    from app.core.models import AccountDeletion, IdempotencyKey, MediaUpload
    from app.domains.support.models import SupportRequest
    from app.domains.users import location

    await location.lock_presence_account(session, user_id)
    if await session.scalar(select(User.id).where(User.id == user_id).with_for_update()) is None:
        await session.commit()
        return False
    renewing = await subscription_renewing(session, user_id)
    media_keys = list(
        (await session.scalars(select(MediaUpload.storage_key).where(MediaUpload.owner_user_id == user_id))).all()
    )
    await session.execute(text("SET LOCAL rova.ledger_maintenance = 'on'"))
    audit.record(
        session,
        actor_type="user",
        actor_id=user_id,
        action="account.deleted",
        target_type="user",
        target_id=user_id,
        request_id=request_id,
        details={"subscription_still_renewing": renewing},
    )
    await location.purge_presence(session, user_id)
    await location.purge_retained_observations(session, user_id)
    # Rows that would otherwise outlive the account with its personal data: they have no cascading foreign key.
    await session.execute(delete(SupportRequest).where(SupportRequest.user_id == user_id))
    await session.execute(delete(IdempotencyKey).where(IdempotencyKey.scope == str(user_id)))
    counted = await _counted_content(session, user_id)
    await session.execute(delete(User).where(User.id == user_id))
    await _recount(session, *counted)
    if media_keys:
        await jobs.enqueue(session, "media_file_delete", {"keys": media_keys})
    await session.execute(
        update(AccountDeletion).where(AccountDeletion.user_id == user_id).values(completed_at=utcnow(), last_error=None)
    )
    await session.commit()
    return renewing


async def _counted_content(session: AsyncSession, user_id: uuid.UUID) -> tuple[list[uuid.UUID], list[uuid.UUID]]:
    """Other people's footprints and tips whose stored counters include this account, locked so that a concurrent
    reaction or vote cannot leave a stale count."""
    from app.domains.discovery.models import LocalAwarenessReport, LocalAwarenessVote
    from app.domains.engagement.models import Footprint, FootprintReaction

    async def locked(model: Any, author: Any, referenced: Any) -> list[uuid.UUID]:
        q = select(model.id).where(model.id.in_(referenced), author != user_id).order_by(model.id)
        return list((await session.scalars(q.with_for_update())).all())

    return (
        await locked(
            Footprint,
            Footprint.user_id,
            select(FootprintReaction.footprint_id).where(FootprintReaction.user_id == user_id),
        ),
        await locked(
            LocalAwarenessReport,
            LocalAwarenessReport.author_user_id,
            select(LocalAwarenessVote.report_id).where(LocalAwarenessVote.user_id == user_id),
        ),
    )


async def _recount(session: AsyncSession, footprints: list[uuid.UUID], reports: list[uuid.UUID]) -> None:
    from app.domains.discovery.models import LocalAwarenessReport, LocalAwarenessVote
    from app.domains.engagement.models import Footprint, FootprintReaction

    if footprints:
        counts = {
            column: select(func.count())
            .where(FootprintReaction.footprint_id == Footprint.id, FootprintReaction.kind == kind)
            .scalar_subquery()
            for column, kind in (("same_experience_count", "same_experience"), ("helpful_count", "helpful"))
        }
        await session.execute(update(Footprint).where(Footprint.id.in_(footprints)).values(**counts))
    if reports:
        votes = {
            column: select(func.count())
            .where(LocalAwarenessVote.report_id == LocalAwarenessReport.id, LocalAwarenessVote.value == value)
            .scalar_subquery()
            for column, value in (("upvotes", 1), ("downvotes", -1))
        }
        await session.execute(update(LocalAwarenessReport).where(LocalAwarenessReport.id.in_(reports)).values(**votes))
