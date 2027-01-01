"""Account lifecycle state, kept in `users.status` (the only account status mechanism).

active -> pending_deletion (recoverable) -> deleting (permanent cleanup under way) -> row removed.
`suspended` is moderation and is independent of deletion. Only an `active` account has ordinary access."""

from __future__ import annotations

import uuid

from sqlalchemy import ColumnElement, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError, forbidden, not_found
from app.domains.users.models import User

ACTIVE = "active"
SUSPENDED = "suspended"
PENDING_DELETION = "pending_deletion"
DELETING = "deleting"
DELETION_STATES = (PENDING_DELETION, DELETING)


def access_error(status: str) -> ApiError | None:
    """The 403 for an account without ordinary access; None for an active one. Both deletion states answer alike."""
    if status == ACTIVE:
        return None
    if status in DELETION_STATES:
        return forbidden("account_pending_deletion", "This account is scheduled for deletion.")
    return forbidden("account_suspended", "This account is suspended.")


async def require_active(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Raise unless the account is active, holding the row FOR SHARE until commit, so that a concurrent deletion
    request or suspension runs entirely before (and is seen) or after. Take it before locking other rows of the
    account."""
    status = await session.scalar(select(User.status).where(User.id == user_id).with_for_update(read=True))
    if status is None:
        raise not_found("user")
    if (error := access_error(status)) is not None:
        raise error


async def ensure_can_sign_in(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Ordinary sign-in gate: a deletion state gets no session. Suspended accounts sign in as before and are refused
    on each authenticated request."""
    status = await session.scalar(select(User.status).where(User.id == user_id).with_for_update(read=True))
    if status in DELETION_STATES:
        error = access_error(status)
        assert error is not None
        raise error


def user_has_status(user_id_column: ColumnElement, *statuses: str) -> ColumnElement[bool]:
    """SQL predicate for queries over user-linked rows, e.g. `~user_has_status(Footprint.user_id,
    *DELETION_STATES)` to hide content, or `user_has_status(Creator.user_id, ACTIVE)` for an eligible referrer."""
    return exists(select(User.id).where(User.id == user_id_column, User.status.in_(statuses)))
