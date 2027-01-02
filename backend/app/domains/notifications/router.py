from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Response
from pydantic import Field
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from app.core.db import utcnow
from app.core.deps import DB, CurrentUser
from app.core.errors import ErrorResponse, not_found
from app.core.schemas import ApiModel, cursor_time, cursor_uuid, decode_cursor, encode_cursor
from app.domains.discovery import publication
from app.domains.notifications.models import Notification as NotificationRow
from app.domains.notifications.models import PushToken
from app.domains.notifications.service import ensure_prefs

router = APIRouter(tags=["notifications"])
E = {401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}}


class NotificationOut(ApiModel):
    id: uuid.UUID
    type: Literal["crowd_alert", "creator_application", "creator_reward", "subscription", "support", "community"]
    title: str
    body: str
    deep_link: str | None = Field(description="rova:// deep link, see API_ROUTES.md#deep-links")
    data: dict[str, Any]
    created_at: datetime
    read_at: datetime | None


class NotificationPage(ApiModel):
    items: list[NotificationOut]
    next_cursor: str | None
    unread_count: int


class NotificationPrefs(ApiModel):
    push_enabled: bool
    crowd_alerts: bool
    community_activity: bool
    creator_updates: bool
    subscription_updates: bool
    quiet_hours_start: str | None = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    quiet_hours_end: str | None = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    timezone: str | None


class NotificationPrefsUpdate(ApiModel):
    push_enabled: bool | None = None
    crowd_alerts: bool | None = None
    community_activity: bool | None = None
    creator_updates: bool | None = None
    subscription_updates: bool | None = None
    quiet_hours_start: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    quiet_hours_end: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    timezone: str | None = Field(default=None, max_length=64)


class PushTokenIn(ApiModel):
    token: str = Field(min_length=20, max_length=4096, description="FCM registration token")
    platform: Literal["android"] = "android"


_DESTINATION_LINK = "rova://destinations/"


async def _items(session: DB, rows: list[NotificationRow]) -> list[NotificationOut]:
    """A stored notification keeps its text; its link is left out while that destination cannot be opened."""
    linked = {
        r.id: uuid.UUID(r.deep_link.removeprefix(_DESTINATION_LINK))
        for r in rows
        if r.deep_link and r.deep_link.startswith(_DESTINATION_LINK)
    }
    open_ids = await publication.eligible_ids(session, set(linked.values()))
    items = [NotificationOut.model_validate(r) for r in rows]
    return [
        i if i.id not in linked or linked[i.id] in open_ids else i.model_copy(update={"deep_link": None}) for i in items
    ]


@router.get("/notifications", response_model=NotificationPage, responses=E, operation_id="listNotifications")
async def list_notifications(
    p: CurrentUser,
    session: DB,
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    cursor: str | None = None,
) -> NotificationPage:
    q = select(NotificationRow).where(NotificationRow.user_id == p.user_id)
    if unread_only:
        q = q.where(NotificationRow.read_at.is_(None))
    c = decode_cursor(cursor)
    if c:
        q = q.where(
            or_(
                NotificationRow.created_at < cursor_time(c),
                and_(NotificationRow.created_at == cursor_time(c), NotificationRow.id < cursor_uuid(c)),
            )
        )
    rows = list(
        (
            await session.scalars(
                q.order_by(NotificationRow.created_at.desc(), NotificationRow.id.desc()).limit(limit + 1)
            )
        ).all()
    )
    nxt = None
    if len(rows) > limit:
        rows = rows[:limit]
        nxt = encode_cursor({"t": rows[-1].created_at.isoformat(), "id": str(rows[-1].id)})
    unread = await session.scalar(
        select(func.count()).where(NotificationRow.user_id == p.user_id, NotificationRow.read_at.is_(None))
    )
    return NotificationPage(items=await _items(session, rows), next_cursor=nxt, unread_count=int(unread or 0))


@router.post("/notifications/{notification_id}/read", status_code=204, responses=E, operation_id="markNotificationRead")
async def mark_read(notification_id: uuid.UUID, p: CurrentUser, session: DB) -> Response:
    res = await session.execute(
        update(NotificationRow)
        .where(NotificationRow.id == notification_id, NotificationRow.user_id == p.user_id)
        .values(read_at=func.coalesce(NotificationRow.read_at, utcnow()))
    )
    if res.rowcount == 0:
        raise not_found("notification")
    await session.commit()
    return Response(status_code=204)


@router.post("/notifications/read-all", status_code=204, responses=E, operation_id="markAllNotificationsRead")
async def mark_all(p: CurrentUser, session: DB) -> Response:
    await session.execute(
        update(NotificationRow)
        .where(NotificationRow.user_id == p.user_id, NotificationRow.read_at.is_(None))
        .values(read_at=utcnow())
    )
    await session.commit()
    return Response(status_code=204)


@router.get(
    "/notifications/preferences",
    response_model=NotificationPrefs,
    responses=E,
    operation_id="getNotificationPreferences",
)
async def get_prefs(p: CurrentUser, session: DB) -> NotificationPrefs:
    prefs = await ensure_prefs(session, p.user_id)
    await session.commit()
    return NotificationPrefs.model_validate(prefs)


@router.patch(
    "/notifications/preferences",
    response_model=NotificationPrefs,
    responses=E,
    operation_id="updateNotificationPreferences",
)
async def update_prefs(body: NotificationPrefsUpdate, p: CurrentUser, session: DB) -> NotificationPrefs:
    prefs = await ensure_prefs(session, p.user_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(prefs, k, v)
    await session.commit()
    return NotificationPrefs.model_validate(prefs)


@router.put(
    "/devices/push-token",
    status_code=204,
    responses=E,
    operation_id="registerPushToken",
    summary="Register/refresh this device's FCM token (bound to the current session)",
)
async def register_token(body: PushTokenIn, p: CurrentUser, session: DB) -> Response:
    """A token moves to the newest user/session that registers it, so a shared device never receives a
    previous user's notifications."""
    await session.execute(
        insert(PushToken)
        .values(user_id=p.user_id, session_id=p.session_id, token=body.token, platform=body.platform)
        .on_conflict_do_update(
            index_elements=["token"],
            set_={"user_id": p.user_id, "session_id": p.session_id, "last_seen_at": utcnow(), "invalidated_at": None},
        )
    )
    await session.commit()
    return Response(status_code=204)


@router.delete("/devices/push-token", status_code=204, responses=E, operation_id="unregisterPushToken")
async def unregister_token(body: PushTokenIn, p: CurrentUser, session: DB) -> Response:
    await session.execute(
        update(PushToken)
        .where(PushToken.token == body.token, PushToken.user_id == p.user_id)
        .values(invalidated_at=utcnow())
    )
    await session.commit()
    return Response(status_code=204)
