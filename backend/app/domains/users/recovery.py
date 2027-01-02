"""Explicit restoration of an account scheduled for deletion (see deletion.py). Signing in never restores."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import Field
from sqlalchemy import delete, select, update

from app.core import audit
from app.core.db import utcnow
from app.core.deps import DB
from app.core.errors import ApiError, ErrorResponse, forbidden
from app.core.models import AccountDeletion
from app.core.ratelimit import Limit, by_ip
from app.domains.auth import service as auth
from app.domains.auth.google import verify_google_id_token
from app.domains.auth.schemas import GoogleSignInRequest, SignInResponse
from app.domains.users import eligibility
from app.domains.users.lifecycle import DELETING, PENDING_DELETION
from app.domains.users.models import AuthIdentity, User
from app.domains.users.service import build_me

router = APIRouter(prefix="/auth/account", tags=["auth"])
E = {code: {"model": ErrorResponse} for code in (401, 403, 404, 422, 429, 503)}


class RestoreAccountRequest(GoogleSignInRequest):
    confirm: Literal["RESTORE"] = Field(description="Must be the literal string RESTORE.")


class RestoreAccountResult(SignInResponse):
    restored: bool = Field(description="False when the account was not scheduled for deletion.")


@router.post(
    "/restore",
    response_model=RestoreAccountResult,
    responses=E,
    operation_id="restoreAccount",
    summary="Cancel a scheduled account deletion and sign in",
    dependencies=[Depends(by_ip(Limit("auth_restore", 20, 60)))],
)
async def restore_account(body: RestoreAccountRequest, session: DB, request: Request) -> RestoreAccountResult:
    """Ownership is proven with a fresh Google ID token. Allowed strictly before the recovery deadline, otherwise
    403 `account_recovery_expired`; 404 `account_not_found` if there is no account (never creates one). Content
    returns with its previous visibility. Location authorization stays withdrawn and push devices must register
    again. A moderation suspension is kept. For an account that is not scheduled for deletion this signs in."""
    ident = await verify_google_id_token(body.id_token)
    await auth.consume_id_token(session, body.id_token, ident.expires_at)
    identity = await session.scalar(
        select(AuthIdentity).where(AuthIdentity.provider == "google", AuthIdentity.subject == ident.subject)
    )
    # The lock orders this against permanent cleanup (and a concurrent restoration).
    status = identity and await session.scalar(
        select(User.status).where(User.id == identity.user_id).with_for_update(key_share=True)
    )
    if identity is None or status is None:
        raise ApiError(404, "account_not_found", "There is no account to restore.")
    user_id = identity.user_id
    restored = False
    if status in (PENDING_DELETION, DELETING):
        record = await session.get(AccountDeletion, user_id, populate_existing=True)
        if status == DELETING or record is None or utcnow() >= record.deadline_at:
            raise forbidden("account_recovery_expired", "The recovery period for this account has ended.")
        await session.execute(update(User).where(User.id == user_id).values(status=record.previous_status))
        await session.execute(delete(AccountDeletion).where(AccountDeletion.user_id == user_id))
        audit.record(
            session,
            actor_type="user",
            actor_id=user_id,
            action="account.restored",
            target_type="user",
            target_id=user_id,
            request_id=getattr(request.state, "request_id", None),
        )
        restored = True
    identity.last_login_at = utcnow()
    tokens = await auth.create_session(session, user_id, body.device_label)
    me = await build_me(session, user_id)
    registration_required = await eligibility.confirmed(session, user_id) is None
    await session.commit()
    return RestoreAccountResult(
        **tokens.model_dump(),
        is_new_user=False,
        user=me,
        restored=restored,
        registration_required=registration_required,
    )
