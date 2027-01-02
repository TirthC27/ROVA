from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit
from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import unauthorized
from app.core.security import issue_access_token, new_opaque_token, sha256
from app.domains.auth.google import GoogleIdentity
from app.domains.auth.schemas import TokenPair
from app.domains.users.lifecycle import access_error
from app.domains.users.models import AuthIdentity, AuthSession, RefreshToken, UsedIdToken, User
from app.domains.users.service import ensure_preferences

# First key of the two-int advisory lock space (see also users/location.py).
_SIGN_IN_LOCK_NS = 0x524F5649


async def consume_id_token(session: AsyncSession, id_token: str, expires_at: int) -> None:
    """One-time use: a captured ID token cannot be replayed to mint another session."""
    await session.execute(delete(UsedIdToken).where(UsedIdToken.expires_at < utcnow()))
    res = await session.execute(
        insert(UsedIdToken)
        .values(token_hash=sha256(id_token), expires_at=datetime.fromtimestamp(expires_at + 120, UTC))
        .on_conflict_do_nothing()
        .returning(UsedIdToken.token_hash)
    )
    if res.scalar_one_or_none() is None:
        raise unauthorized("id_token_replayed", "This Google ID token was already used. Sign in again.")


async def upsert_google_user(session: AsyncSession, ident: GoogleIdentity) -> tuple[uuid.UUID, bool]:
    """The account of this Google subject, created if there is none. The caller commits.

    One sign-in per subject at a time, until commit or rollback: a concurrent one waits, then finds the committed
    account, or creates it itself if the first was refused. Rows are locked user first, then identity, which is the
    order restoration and permanent cleanup use."""
    await session.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:ns AS integer), hashtext(:subject))"),
        {"ns": _SIGN_IN_LOCK_NS, "subject": ident.subject},
    )
    this_subject = (AuthIdentity.provider == "google", AuthIdentity.subject == ident.subject)
    user_id = await session.scalar(select(AuthIdentity.user_id).where(*this_subject))
    # Waits for a restoration or cleanup of the account. No row afterwards means cleanup removed it (and, by
    # cascade, the identity).
    if user_id is not None and await session.scalar(
        select(User.id).where(User.id == user_id).with_for_update(read=True)
    ):
        identity = (await session.scalars(select(AuthIdentity).where(*this_subject))).one()
        identity.last_login_at = utcnow()
        identity.email = ident.email
        identity.email_verified = ident.email_verified
        return user_id, False
    user = User()
    session.add(user)
    await session.flush()
    session.add(
        AuthIdentity(
            user_id=user.id,
            provider="google",
            subject=ident.subject,
            email=ident.email,
            email_verified=ident.email_verified,
            last_login_at=utcnow(),
        )
    )
    await session.flush()
    await ensure_preferences(session, user.id)
    return user.id, True


async def _issue_refresh(session: AsyncSession, session_id: uuid.UUID) -> tuple[str, datetime]:
    token = new_opaque_token()
    exp = utcnow() + timedelta(days=get_settings().refresh_token_ttl_days)
    session.add(RefreshToken(session_id=session_id, token_hash=sha256(token), expires_at=exp))
    return token, exp


async def create_session(session: AsyncSession, user_id: uuid.UUID, device_label: str | None) -> TokenPair:
    sess = AuthSession(user_id=user_id, device_label=device_label, last_used_at=utcnow())
    session.add(sess)
    await session.flush()
    access, access_exp = issue_access_token(user_id, sess.id)
    refresh, refresh_exp = await _issue_refresh(session, sess.id)
    return TokenPair(
        access_token=access, access_expires_at=access_exp, refresh_token=refresh, refresh_expires_at=refresh_exp
    )


async def rotate_refresh(session: AsyncSession, refresh_token: str, request_id: str | None) -> TokenPair:
    invalid = unauthorized("invalid_refresh_token", "The refresh token is invalid or expired.")
    rt = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == sha256(refresh_token)).with_for_update()
    )
    if rt is None:
        raise invalid
    sess = await session.scalar(select(AuthSession).where(AuthSession.id == rt.session_id).with_for_update())
    if sess is None or sess.revoked_at is not None:
        raise unauthorized("session_revoked", "This session has ended. Please sign in again.")
    now = utcnow()
    if rt.used_at is not None:
        # Reuse of a rotated token => likely theft. Kill the whole session.
        sess.revoked_at, sess.revoke_reason = now, "refresh_reuse"
        audit.record(
            session,
            actor_type="system",
            actor_id=None,
            action="session.refresh_reuse_revoked",
            target_type="session",
            target_id=sess.id,
            request_id=request_id,
        )
        await session.commit()
        raise unauthorized("refresh_token_reused", "Session revoked because a refresh token was reused.")
    if rt.expires_at <= now:
        raise invalid
    user_status = await session.scalar(select(User.status).where(User.id == sess.user_id))
    if (error := access_error(user_status)) is not None:
        raise unauthorized(error.code, error.message)
    rt.used_at = now
    sess.last_used_at = now
    access, access_exp = issue_access_token(sess.user_id, sess.id)
    new_refresh, refresh_exp = await _issue_refresh(session, sess.id)
    await session.commit()
    return TokenPair(
        access_token=access, access_expires_at=access_exp, refresh_token=new_refresh, refresh_expires_at=refresh_exp
    )


async def revoke_session(session: AsyncSession, session_id: uuid.UUID, reason: str) -> None:
    from app.domains.notifications.models import PushToken

    await session.execute(
        update(AuthSession)
        .where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utcnow(), revoke_reason=reason)
    )
    # A signed-out device must stop receiving this user's notifications.
    await session.execute(
        update(PushToken)
        .where(PushToken.session_id == session_id, PushToken.invalidated_at.is_(None))
        .values(invalidated_at=utcnow())
    )
