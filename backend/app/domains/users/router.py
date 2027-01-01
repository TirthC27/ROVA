from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import Field
from sqlalchemy import update

from app.core.db import utcnow
from app.core.deps import DB, CurrentUser
from app.core.errors import ErrorResponse
from app.core.schemas import ApiModel
from app.domains.users import deletion, eligibility, lifecycle, location, service
from app.domains.users.models import User
from app.domains.users.schemas import (
    ConsentPurpose,
    ConsentUpdate,
    DataExport,
    DeleteAccountRequest,
    LocationAuthorization,
    LocationAuthorizationUpdate,
    Me,
    MeUpdate,
    Preferences,
    PreferencesUpdate,
)

router = APIRouter(prefix="/me", tags=["profile"])
E = {401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}}


@router.get("", response_model=Me, responses=E, operation_id="getMe", summary="Current user profile")
async def get_me(p: CurrentUser, session: DB) -> Me:
    me = await service.build_me(session, p.user_id)
    await session.commit()
    return me


@router.patch(
    "",
    response_model=Me,
    responses={**E, 403: {"model": ErrorResponse}},
    operation_id="updateMe",
    summary="Update display name / mark onboarding complete",
)
async def update_me(body: MeUpdate, p: CurrentUser, session: DB) -> Me:
    values: dict = {}
    if body.display_name is not None:
        values["display_name"] = body.display_name
    if body.onboarding_completed:
        await eligibility.require_confirmed(session, p.user_id)
        values["onboarding_completed_at"] = utcnow()
    if values:
        await session.execute(update(User).where(User.id == p.user_id).values(**values))
    me = await service.build_me(session, p.user_id)
    await session.commit()
    return me


@router.get("/preferences", response_model=Preferences, responses=E, operation_id="getPreferences")
async def get_preferences(p: CurrentUser, session: DB) -> Preferences:
    prefs = await service.ensure_preferences(session, p.user_id)
    await session.commit()
    return Preferences.model_validate(prefs)


@router.patch(
    "/preferences",
    response_model=Preferences,
    responses=E,
    operation_id="updatePreferences",
    summary="Update theme (beach/mountain), appearance (light/dark/system), locale, units",
)
async def update_preferences(body: PreferencesUpdate, p: CurrentUser, session: DB) -> Preferences:
    prefs = await service.ensure_preferences(session, p.user_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is not None or k == "travel_theme":
            setattr(prefs, k, v)
    prefs.updated_at = utcnow()
    await session.commit()
    return Preferences.model_validate(prefs)


@router.put(
    "/consents/{purpose}",
    response_model=Me,
    responses=E,
    operation_id="setConsent",
    summary="Grant or revoke an optional consent",
)
async def set_consent(
    purpose: ConsentPurpose, body: ConsentUpdate, p: CurrentUser, session: DB, request: Request
) -> Me:
    """All consents are optional and revocable. Revocation applies immediately:
    `community_sharing` makes footprints private and removes Local Awareness posts; `crowd_alerts`
    deletes alert subscriptions; `push_notifications` disables push. Location is not managed here: see
    `/me/location-authorization`."""
    await service.set_consent(
        session, p.user_id, purpose, body.granted, body.policy_version, getattr(request.state, "request_id", None)
    )
    me = await service.build_me(session, p.user_id)
    await session.commit()
    return me


@router.get(
    "/export",
    response_model=DataExport,
    responses=E,
    operation_id="exportMyData",
    summary="Download a copy of my personal data",
)
async def export_data(p: CurrentUser, session: DB) -> DataExport:
    return DataExport(generated_at=utcnow(), data=await service.export_user_data(session, p.user_id))


class DeleteAccountResult(ApiModel):
    deleted: Literal[True] = Field(
        description="The request was accepted and the account is deactivated. Personal data is permanently deleted "
        "after `recovery_deadline`, not before."
    )
    status: Literal["pending_deletion"]
    requested_at: datetime
    recovery_deadline: datetime = Field(
        description="30 days after `requested_at`. Restore before this instant with POST /auth/account/restore."
    )
    subscription_notice: str | None = Field(
        description="Set when a Google Play subscription is still renewing; it must be cancelled in Google Play."
    )


@router.post(
    "/delete",
    response_model=DeleteAccountResult,
    responses=E,
    operation_id="deleteAccount",
    summary="Deactivate my account and schedule its permanent deletion",
)
async def delete_account(
    body: DeleteAccountRequest, p: CurrentUser, session: DB, request: Request
) -> DeleteAccountResult:
    """Takes effect at once: every session of the account ends, its content is hidden, location authorization is
    withdrawn and push stops. The account can be restored for 30 days with POST /auth/account/restore."""
    renewing = await service.subscription_renewing(session, p.user_id)
    record = await deletion.request_deletion(session, p.user_id, getattr(request.state, "request_id", None))
    notice = (
        "Your Google Play subscription is still active. Cancel it in Google Play to stop future charges."
        if renewing
        else None
    )
    out = DeleteAccountResult(
        deleted=True,
        status="pending_deletion",
        requested_at=record.requested_at,
        recovery_deadline=record.deadline_at,
        subscription_notice=notice,
    )
    await session.commit()
    return out


@router.get(
    "/location-authorization",
    response_model=LocationAuthorization,
    responses=E,
    operation_id="getLocationAuthorization",
    summary="Unified location authorization status and the disclosure version to show",
)
async def get_location_authorization(p: CurrentUser, session: DB) -> LocationAuthorization:
    return await location.status(session, p.user_id)


@router.put(
    "/location-authorization",
    response_model=LocationAuthorization,
    responses=E,
    operation_id="setLocationAuthorization",
    summary="Record the result of the single disclosed location permission flow",
)
async def set_location_authorization(
    body: LocationAuthorizationUpdate, p: CurrentUser, session: DB, request: Request
) -> LocationAuthorization:
    """Call after the permission screen (one user interaction) and whenever the OS location permission changes.
    `granted: true` requires `disclosure_version` = `required_disclosure_version` (else 422
    `disclosure_version_outdated`); it covers nearby discovery **and** anonymised crowd intelligence, including
    venue presence detection (POST /crowds/presence, which also requires `age_18_or_over`). `granted: false` stops
    acceptance immediately and deletes the user's retained observations and presence records."""
    if body.granted:  # a grant already in flight must not survive a deletion request
        await location.lock_presence_account(session, p.user_id)
        await lifecycle.require_active(session, p.user_id)
    out = await location.set_authorization(
        session,
        p.user_id,
        body.granted,
        body.disclosure_version,
        getattr(request.state, "request_id", None),
        body.age_18_or_over,
    )
    await session.commit()
    return out
