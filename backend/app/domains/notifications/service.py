from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import jobs
from app.core.db import utcnow
from app.domains.notifications.fcm import get_sender
from app.domains.notifications.models import (
    Notification,
    NotificationPreferences,
    PushDelivery,
    PushToken,
)
from app.domains.users.lifecycle import DELETION_STATES
from app.domains.users.models import User, UserConsent

# Deep links the Android app must handle (docs/backend/API_ROUTES.md#deep-links).
DEEP_LINK_PREFIXES = (
    "rova://destinations/",
    "rova://quiet-nearby",
    "rova://notifications",
    "rova://plus",
    "rova://creator",
    "rova://maps/regions/",
    "rova://local-awareness/",
    "rova://footprints/",
)


async def ensure_prefs(session: AsyncSession, user_id: uuid.UUID) -> NotificationPreferences:
    await session.execute(insert(NotificationPreferences).values(user_id=user_id).on_conflict_do_nothing())
    prefs = await session.get(NotificationPreferences, user_id, populate_existing=True)
    assert prefs is not None
    return prefs


async def create_notification(
    session: AsyncSession,
    user_id: uuid.UUID,
    type_: str,
    title: str,
    body: str,
    *,
    deep_link: str | None = None,
    data: dict[str, Any] | None = None,
    dedupe_key: str | None = None,
    preference: str | None = None,
) -> bool:
    """Create an inbox notification (deduplicated) and queue push delivery if the user allows it.
    Returns False when suppressed by preference or deduplicated."""
    if deep_link is not None and not deep_link.startswith(DEEP_LINK_PREFIXES):
        raise ValueError(f"unsupported deep link {deep_link}")
    if await session.scalar(select(User.status).where(User.id == user_id)) in DELETION_STATES:
        return False  # no background processing for an account scheduled for deletion
    prefs = await ensure_prefs(session, user_id)
    if preference and not getattr(prefs, preference):
        return False
    res = await session.execute(
        insert(Notification)
        .values(
            user_id=user_id,
            type=type_,
            title=title,
            body=body,
            deep_link=deep_link,
            data=data or {},
            dedupe_key=dedupe_key,
        )
        .on_conflict_do_nothing(constraint="uq_notification_dedupe")
        .returning(Notification.id)
    )
    nid = res.scalar_one_or_none()
    if nid is None:
        return False
    push_ok = prefs.push_enabled and bool(
        await session.scalar(
            select(UserConsent.granted).where(
                UserConsent.user_id == user_id, UserConsent.purpose == "push_notifications"
            )
        )
    )
    if push_ok:
        tokens = (
            await session.scalars(
                select(PushToken.id).where(PushToken.user_id == user_id, PushToken.invalidated_at.is_(None))
            )
        ).all()
        for tid in tokens:
            await session.execute(
                insert(PushDelivery).values(notification_id=nid, push_token_id=tid).on_conflict_do_nothing()
            )
        if tokens:
            await jobs.enqueue(session, "push_send", {"notification_id": str(nid)}, dedupe_key=f"push:{nid}")
    return True


@jobs.handler("push_send")
async def push_send(session: AsyncSession, payload: dict[str, Any]) -> None:
    sender = get_sender()
    nid = uuid.UUID(payload["notification_id"])
    n = await session.get(Notification, nid)
    if n is None:
        return
    rows = (
        await session.execute(
            select(PushDelivery, PushToken)
            .join(PushToken, PushToken.id == PushDelivery.push_token_id)
            .where(PushDelivery.notification_id == nid, PushDelivery.status == "pending")
            .with_for_update(of=PushDelivery, skip_locked=True)
        )
    ).all()
    if sender is None:
        for d, _ in rows:
            d.status, d.last_error = "skipped", "push_not_configured"
        return
    data = {"notification_id": str(n.id), "type": n.type, **({"deep_link": n.deep_link} if n.deep_link else {})}
    retry = False
    for d, tok in rows:
        if tok.invalidated_at is not None:
            d.status = "invalid_token"
            continue
        d.attempts += 1
        r = await sender.send(tok.token, n.title, n.body, data)
        if r.outcome == "sent":
            d.status, d.sent_at, d.provider_message_id = "sent", utcnow(), r.message_id
        elif r.outcome == "invalid_token":
            d.status, d.last_error = "invalid_token", r.error
            await session.execute(update(PushToken).where(PushToken.id == tok.id).values(invalidated_at=utcnow()))
        elif r.outcome == "retry" and d.attempts < 5:
            d.last_error = r.error
            retry = True
        else:
            d.status, d.last_error = "failed", r.error
    if retry:
        await session.commit()
        raise RuntimeError("push delivery will be retried")  # job runner applies backoff
