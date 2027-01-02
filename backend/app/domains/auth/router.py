from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, Response

from app.core.deps import DB, CurrentUser
from app.core.errors import ApiError, ErrorResponse
from app.core.ratelimit import Limit, by_ip
from app.domains.auth import service
from app.domains.auth.google import verify_google_id_token
from app.domains.auth.schemas import (
    GoogleSignInRequest,
    PolicyDocument,
    RefreshRequest,
    RegistrationDetails,
    RegistrationStatus,
    SignInResponse,
    SignUpPolicies,
    TokenPair,
)
from app.domains.creators.referrals import apply_at_registration
from app.domains.users import eligibility, lifecycle, policies
from app.domains.users.service import build_me

router = APIRouter(prefix="/auth", tags=["auth"])
E = {401: {"model": ErrorResponse}, 429: {"model": ErrorResponse}, 503: {"model": ErrorResponse}}


@router.post(
    "/google",
    response_model=SignInResponse,
    responses={**E, 403: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    operation_id="signInWithGoogle",
    summary="Exchange a Google ID token for a ROVA session",
    dependencies=[Depends(by_ip(Limit("auth_google", 20, 60)))],
)
async def sign_in_with_google(body: GoogleSignInRequest, session: DB, request: Request) -> SignInResponse:
    """Google is the only sign-in method. The ID token is verified server-side (signature, issuer, approved
    audience, expiry, subject) and may be exchanged only once. Creates the account on first sign-in, which needs
    `registration`: 422 `registration_required`, `date_of_birth_required`, `date_of_birth_invalid`,
    `date_of_birth_in_future`, `terms_version_required`, `terms_version_outdated`, `privacy_version_required` or
    `privacy_version_outdated`; 403 `age_requirement_not_met`; 503 `registration_policy_not_configured`. A refused
    registration creates nothing and leaves the ID token usable."""
    ident = await verify_google_id_token(body.id_token)
    await service.consume_id_token(session, body.id_token, ident.expires_at)
    user_id, is_new = await service.upsert_google_user(session, ident)
    await lifecycle.ensure_can_sign_in(session, user_id)
    referral = None
    if is_new:
        # Any refusal here rolls the whole transaction back: no account, session or ID token use remains.
        details = body.registration
        if details is None:
            policies.required()
            raise ApiError(422, "registration_required", "Send `registration` to create an account.")
        await eligibility.complete_registration(
            session,
            user_id,
            date_of_birth=details.date_of_birth,
            terms_version=details.terms_version,
            privacy_version=details.privacy_version,
            flow="google_sign_up",
        )
        referral = await apply_at_registration(
            session, user_id, details.referral, request_id=getattr(request.state, "request_id", None)
        )
    registration_required = await eligibility.confirmed(session, user_id) is None
    tokens = await service.create_session(session, user_id, body.device_label)
    me = await build_me(session, user_id)
    await session.commit()
    return SignInResponse(
        **tokens.model_dump(),
        is_new_user=is_new,
        user=me,
        registration_required=registration_required,
        referral=referral,
    )


@router.get(
    "/policies",
    response_model=SignUpPolicies,
    responses={503: {"model": ErrorResponse}},
    operation_id="getSignUpPolicies",
    summary="Terms and Privacy to link beside account creation, and the age rule",
)
async def sign_up_policies() -> SignUpPolicies:
    terms, privacy = policies.required()
    return SignUpPolicies(
        terms=PolicyDocument.model_validate(terms),
        privacy=PolicyDocument.model_validate(privacy),
        notice=policies.NOTICE,
        acceptance_mechanism=policies.ACCEPTANCE_MECHANISM,
        minimum_age=eligibility.MINIMUM_AGE,
        age_reference_time_zone=eligibility.REFERENCE_TIME_ZONE,
    )


async def _registration_status(session: DB, user_id: uuid.UUID) -> RegistrationStatus:
    adult = await eligibility.confirmed(session, user_id)
    terms = await eligibility.accepted_terms(session, user_id)
    return RegistrationStatus(
        registration_required=adult is None,
        eligibility_confirmed_at=adult.confirmed_at if adult else None,
        terms_version_accepted=terms.version if terms else None,
        terms_accepted_at=terms.recorded_at if terms else None,
    )


@router.get(
    "/registration",
    response_model=RegistrationStatus,
    responses=E,
    operation_id="getRegistrationStatus",
    summary="Whether this account has confirmed eligibility, and which Terms version it accepted",
)
async def registration_status(p: CurrentUser, session: DB) -> RegistrationStatus:
    return await _registration_status(session, p.user_id)


@router.post(
    "/registration",
    response_model=RegistrationStatus,
    responses={**E, 403: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
    operation_id="completeRegistration",
    summary="Confirm eligibility for an account created before it was required",
)
async def complete_registration(body: RegistrationDetails, p: CurrentUser, session: DB) -> RegistrationStatus:
    """Same values, checks and error codes as a new registration. An already confirmed account is returned unchanged:
    nothing is re-accepted."""
    await lifecycle.require_active(session, p.user_id)
    if await eligibility.confirmed(session, p.user_id) is None:
        await eligibility.complete_registration(
            session,
            p.user_id,
            date_of_birth=body.date_of_birth,
            terms_version=body.terms_version,
            privacy_version=body.privacy_version,
            flow="existing_account_completion",
        )
    out = await _registration_status(session, p.user_id)
    await session.commit()
    return out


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
