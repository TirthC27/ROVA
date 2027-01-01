from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from app.core.deps import DB, CurrentUser
from app.core.errors import ErrorResponse
from app.core.ratelimit import Limit, by_ip
from app.domains.auth import service
from app.domains.auth.google import verify_google_id_token
from app.domains.auth.schemas import GoogleSignInRequest, RefreshRequest, SignInResponse, TokenPair
from app.domains.users import lifecycle
from app.domains.users.service import build_me

router = APIRouter(prefix="/auth", tags=["auth"])
E = {401: {"model": ErrorResponse}, 429: {"model": ErrorResponse}, 503: {"model": ErrorResponse}}


@router.post(
    "/google",
    response_model=SignInResponse,
    responses=E,
    operation_id="signInWithGoogle",
    summary="Exchange a Google ID token for a ROVA session",
    dependencies=[Depends(by_ip(Limit("auth_google", 20, 60)))],
)
async def sign_in_with_google(body: GoogleSignInRequest, session: DB, request: Request) -> SignInResponse:
    """Google is the only sign-in method. The ID token is verified server-side (signature, issuer, approved
    audience, expiry, subject) and may be exchanged only once. Creates the account on first sign-in."""
    ident = await verify_google_id_token(body.id_token)
    await service.consume_id_token(session, body.id_token, ident.expires_at)
    user_id, is_new = await service.upsert_google_user(session, ident)
    await lifecycle.ensure_can_sign_in(session, user_id)
    tokens = await service.create_session(session, user_id, body.device_label)
    me = await build_me(session, user_id)
    await session.commit()
    return SignInResponse(**tokens.model_dump(), is_new_user=is_new, user=me)


@router.post(
    "/refresh",
    response_model=TokenPair,
    responses=E,
    operation_id="refreshSession",
    summary="Rotate the refresh token and obtain a new access token",
    dependencies=[Depends(by_ip(Limit("auth_refresh", 60, 60)))],
)
async def refresh(body: RefreshRequest, session: DB, request: Request) -> TokenPair:
    """Single-use rotation. Presenting an already-rotated refresh token revokes the session
    (`refresh_token_reused`); the app must then return to sign-in."""
    return await service.rotate_refresh(session, body.refresh_token, getattr(request.state, "request_id", None))


@router.post("/logout", status_code=204, responses=E, operation_id="logout", summary="End the current session")
async def logout(p: CurrentUser, session: DB) -> Response:
    await service.revoke_session(session, p.session_id, "logout")
    await session.commit()
    return Response(status_code=204)
