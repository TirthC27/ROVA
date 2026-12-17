from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import Field
from sqlalchemy import update

from app.core.db import utcnow
from app.core.deps import DB, CurrentUser
from app.core.errors import ErrorResponse
from app.core.schemas import ApiModel
from app.domains.users import service
from app.domains.users.models import User
from app.domains.users.schemas import (
    ConsentPurpose,
    ConsentUpdate,
    DataExport,
    DeleteAccountRequest,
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
    responses=E,
    operation_id="updateMe",
    summary="Update display name / mark onboarding complete",
)
async def update_me(body: MeUpdate, p: CurrentUser, session: DB) -> Me:
    values: dict = {}
    if body.display_name is not None:
        values["display_name"] = body.display_name
    if body.onboarding_completed:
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
    deletes alert subscriptions; `push_notifications` disables push; `location_contribution` stops
    accepting crowd observations (none stored are linkable to the user)."""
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
    deleted: Literal[True]
    subscription_notice: str | None = Field(
        description="Set when a Google Play subscription is still renewing; it must be cancelled in Google Play."
    )


@router.post(
    "/delete",
    response_model=DeleteAccountResult,
    responses=E,
    operation_id="deleteAccount",
    summary="Permanently delete my account and personal data",
)
async def delete_account(
    body: DeleteAccountRequest, p: CurrentUser, session: DB, request: Request
) -> DeleteAccountResult:
    renewing = await service.delete_account(session, p.user_id, getattr(request.state, "request_id", None))
    notice = (
        "Your Google Play subscription is still active. Cancel it in Google Play to stop future charges."
        if renewing
        else None
    )
    return DeleteAccountResult(deleted=True, subscription_notice=notice)
