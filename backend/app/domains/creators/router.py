from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ConfigDict, EmailStr, Field, ValidationError, model_validator
from sqlalchemy import and_, func, or_, select

from app.core.config import get_settings
from app.core.deps import DB, CurrentUser
from app.core.errors import ApiError, ErrorResponse, conflict, forbidden, not_found
from app.core.idempotency import run_idempotent
from app.core.ratelimit import Limit, enforce
from app.core.schemas import (
    ApiModel,
    cursor_int,
    cursor_time,
    cursor_uuid,
    decode_cursor,
    encode_cursor,
)
from app.domains.billing.service import has_active_plus
from app.domains.creators import catalogue, points, service
from app.domains.creators.handles import (
    AT_LEAST_ONE_HANDLE,
    Handles,
    HandlesUpdate,
    InstagramHandle,
    XHandle,
    require_one_handle,
)
from app.domains.creators.models import (
    Creator,
    CreatorApplication,
    CreatorRewardEligibility,
    PointsLedgerEntry,
    ReferralAttribution,
)
from app.domains.users.lifecycle import require_active

router = APIRouter(prefix="/creators", tags=["creators"])
router.include_router(catalogue.router)
E = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}
AudienceRange = Literal["under_1k", "1k_10k", "10k_50k", "50k_100k", "100k_500k", "500k_plus"]


class ApplicationCreate(ApiModel):
    """At least one of `instagram_handle` or `x_handle` is required; either one alone is enough."""

    model_config = ConfigDict(json_schema_extra={"anyOf": AT_LEAST_ONE_HANDLE})

    full_name: str = Field(min_length=2, max_length=120)
    contact_email: EmailStr
    instagram_handle: InstagramHandle = None
    x_handle: XHandle = None
    audience_range: AudienceRange = Field(description="Total follower range across the profiles given")
    accepted_terms_version: str = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def _one_social(self) -> ApplicationCreate:
        require_one_handle(self.instagram_handle, self.x_handle)
        return self


class Application(ApiModel):
    id: uuid.UUID
    status: Literal["pending", "approved", "rejected", "withdrawn"]
    full_name: str
    instagram_handle: str | None
    x_handle: str | None
    audience_range: AudienceRange
    submitted_at: datetime
    reviewed_at: datetime | None


class Programme(ApiModel):
    capacity: int
    active_creators: int
    is_full: bool
    terms_version: str | None = Field(description="Null until the owner publishes creator programme terms.")
    terms_url: str | None
    trip_threshold: int


class CreatorProfile(ApiModel):
    id: uuid.UUID
    referral_code: str
    status: Literal["active", "suspended", "revoked"]
    approved_at: datetime
    plus_included: bool


class CreatorMe(ApiModel):
    application_status: Literal["none", "pending", "approved", "rejected", "withdrawn"]
    application: Application | None
    creator: CreatorProfile | None
    programme: Programme


class ReferralApply(ApiModel):
    code: str = Field(min_length=6, max_length=24, pattern=r"^[A-Za-z0-9-]+$")
    source: Literal["manual", "install"] = Field(
        default="manual", description="`install` when the code came from an App Link or Play Install Referrer."
    )


class ReferralApplied(ApiModel):
    status: Literal["joined"]
    attributed_at: datetime


class ReferralItem(ApiModel):
    """Anonymous: referred users are never identified to creators."""

    status: Literal["joined", "converted", "reversed", "rejected"]
    attributed_at: datetime
    converted_at: datetime | None


class ReferralStats(ApiModel):
    referral_code: str
    referral_link: str = Field(description="Shareable link carrying the code.")
    joined: int
    subscribed: int = Field(description="Referred users with a verified paid conversion (not reversed).")
    active_paying_subscribers: int
    items: list[ReferralItem]
    next_cursor: str | None


class LedgerEntry(ApiModel):
    id: int
    delta: int
    reason: Literal["qualifying_footprint", "verified_referral", "reversal", "adjustment"]
    source_type: str
    created_at: datetime


class Eligibility(ApiModel):
    reward: Literal["sponsored_international_trip"]
    status: Literal["pending_review", "approved", "rejected"]
    qualified_at: datetime
    active_paying_subscribers_at_qualification: int


class Rewards(ApiModel):
    points_balance: int
    recent_entries: list[LedgerEntry]
    next_cursor: str | None
    is_creator: bool
    active_paying_subscribers: int | None
    trip_threshold: int
    remaining_to_threshold: int | None
    eligibility: Eligibility | None
    note: str = "Rewards are reviewed manually. Nothing is booked or paid automatically."


async def _programme(session: DB) -> Programme:
    prog = await service.programme(session)
    n = await service.active_creator_count(session)
    return Programme(
        capacity=prog.capacity,
        active_creators=n,
        is_full=n >= prog.capacity,
        terms_version=prog.terms_version,
        terms_url=prog.terms_url,
        trip_threshold=get_settings().creator_trip_threshold,
    )


@router.get("/me", response_model=CreatorMe, responses=E, operation_id="getCreatorMe")
async def creator_me(p: CurrentUser, session: DB) -> CreatorMe:
    app_row = await session.scalar(
        select(CreatorApplication)
        .where(CreatorApplication.user_id == p.user_id)
        .order_by(CreatorApplication.submitted_at.desc())
        .limit(1)
    )
    c = await session.scalar(select(Creator).where(Creator.user_id == p.user_id))
    return CreatorMe(
        application_status=app_row.status if app_row else "none",
        application=Application.model_validate(app_row) if app_row else None,
        creator=CreatorProfile(
            id=c.id,
            referral_code=c.referral_code,
            status=c.status,
            approved_at=c.approved_at,
            plus_included=c.status == "active" and await has_active_plus(session, p.user_id),
        )
        if c
        else None,
        programme=await _programme(session),
    )


@router.post(
    "/applications",
    status_code=201,
    response_model=Application,
    responses=E,
    operation_id="submitCreatorApplication",
    summary="Apply to the Creator Programme",
)
async def apply(
    body: ApplicationCreate,
    p: CurrentUser,
    session: DB,
    request: Request,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> JSONResponse:
    async def handler() -> tuple[int, Application]:
        await require_active(session, p.user_id)
        prog = await service.programme(session)
        if prog.terms_version is None:
            raise ApiError(503, "creator_terms_not_published", "Creator programme terms are not yet published.")
        if body.accepted_terms_version != prog.terms_version:
            raise ApiError(422, "terms_version_mismatch", "Please review and accept the current programme terms.")
        if await session.scalar(
            select(CreatorApplication.id).where(
                CreatorApplication.user_id == p.user_id, CreatorApplication.status.in_(("pending", "approved"))
            )
        ):
            raise conflict("application_exists", "You already have an open or approved application.")
        row = CreatorApplication(
            user_id=p.user_id,
            full_name=body.full_name.strip(),
            contact_email=body.contact_email,
            instagram_handle=body.instagram_handle,
            x_handle=body.x_handle,
            audience_range=body.audience_range,
            terms_version=prog.terms_version,
        )
        session.add(row)
        await session.flush()
        out = Application.model_validate(row)
        await session.commit()
        return 201, out

    return await run_idempotent(request, session, str(p.user_id), idempotency_key, body, handler)


@router.get("/applications", response_model=list[Application], responses=E, operation_id="listMyCreatorApplications")
async def my_applications(p: CurrentUser, session: DB) -> list[Application]:
    rows = (
        await session.scalars(
            select(CreatorApplication)
            .where(CreatorApplication.user_id == p.user_id)
            .order_by(CreatorApplication.submitted_at.desc())
        )
    ).all()
    return [Application.model_validate(r) for r in rows]


@router.patch(
    "/applications/{application_id}",
    response_model=Application,
    responses=E,
    operation_id="updateCreatorApplication",
    summary="Add, replace or remove the social handles of a pending application",
)
async def update_application(
    application_id: uuid.UUID, body: HandlesUpdate, p: CurrentUser, session: DB
) -> Application:
    await require_active(session, p.user_id)
    row = await session.get(CreatorApplication, application_id, with_for_update=True)
    if row is None or row.user_id != p.user_id:
        raise not_found("application")
    if row.status != "pending":
        raise conflict("application_not_pending", f"Application is {row.status}.")
    current = {"instagram_handle": row.instagram_handle, "x_handle": row.x_handle}
    try:
        result = Handles.model_validate(current | body.model_dump(exclude_unset=True))
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    row.instagram_handle, row.x_handle = result.instagram_handle, result.x_handle
    await session.commit()
    return Application.model_validate(row)


@router.post(
    "/applications/{application_id}/withdraw",
    response_model=Application,
    responses=E,
    operation_id="withdrawCreatorApplication",
)
async def withdraw(application_id: uuid.UUID, p: CurrentUser, session: DB) -> Application:
    row = await session.get(CreatorApplication, application_id, with_for_update=True)
    if row is None or row.user_id != p.user_id:
        raise not_found("application")
    if row.status != "pending":
        raise conflict("application_not_pending", f"Application is {row.status}.")
    row.status = "withdrawn"
    await session.commit()
    return Application.model_validate(row)


@router.post(
    "/referrals",
    status_code=201,
    response_model=ReferralApplied,
    responses=E,
    operation_id="applyReferralCode",
    summary="Apply a creator's referral code to my account",
)
async def apply_referral(body: ReferralApply, p: CurrentUser, session: DB) -> ReferralApplied:
    """Allowed once, within the referral window after sign-up, before any paid purchase. Creators cannot use
    codes. The creator earns 10 points only when this account makes a verified paid purchase.

    A confirmed referral is never replaced: a repeated submission answers 409 `referral_already_applied`, which a
    client retrying after a lost response should treat as done. Also the way to submit the user's choice after
    registration reported a `conflict` between the typed and the link code."""
    await enforce(Limit("referral_apply", 5, 86_400), str(p.user_id))
    attr = await service.attach_referral(session, p.user_id, body.code, source=body.source)
    await session.commit()
    return ReferralApplied(status="joined", attributed_at=attr.attributed_at)


@router.get(
    "/referrals",
    response_model=ReferralStats,
    responses=E,
    operation_id="getMyReferrals",
    summary="Creator: referral statistics and anonymous activity",
)
async def referrals(
    p: CurrentUser, session: DB, limit: Annotated[int, Query(ge=1, le=100)] = 30, cursor: str | None = None
) -> ReferralStats:
    c = await session.scalar(select(Creator).where(Creator.user_id == p.user_id))
    if c is None:
        raise forbidden("not_a_creator", "Only approved creators have referral statistics.")
    counts = dict(
        (
            await session.execute(
                select(ReferralAttribution.status, func.count())
                .where(ReferralAttribution.creator_id == c.id)
                .group_by(ReferralAttribution.status)
            )
        ).all()
    )
    q = select(ReferralAttribution).where(ReferralAttribution.creator_id == c.id)
    cur = decode_cursor(cursor)
    if cur:
        q = q.where(
            or_(
                ReferralAttribution.attributed_at < cursor_time(cur),
                and_(ReferralAttribution.attributed_at == cursor_time(cur), ReferralAttribution.id < cursor_uuid(cur)),
            )
        )
    rows = list(
        (
            await session.scalars(
                q.order_by(ReferralAttribution.attributed_at.desc(), ReferralAttribution.id.desc()).limit(limit + 1)
            )
        ).all()
    )
    nxt = None
    if len(rows) > limit:
        rows = rows[:limit]
        nxt = encode_cursor({"t": rows[-1].attributed_at.isoformat(), "id": str(rows[-1].id)})
    return ReferralStats(
        referral_code=c.referral_code,
        referral_link=service.referral_link(c.referral_code),
        joined=sum(counts.values()),
        subscribed=int(counts.get("converted", 0)),
        active_paying_subscribers=await service.active_paying_subscribers(session, c.id),
        items=[ReferralItem(status=r.status, attributed_at=r.attributed_at, converted_at=r.converted_at) for r in rows],
        next_cursor=nxt,
    )


@router.get(
    "/rewards",
    response_model=Rewards,
    responses=E,
    operation_id="getRewards",
    summary="Points balance, ledger and creator trip eligibility progress",
)
async def rewards(
    p: CurrentUser, session: DB, limit: Annotated[int, Query(ge=1, le=100)] = 30, cursor: str | None = None
) -> Rewards:
    q = select(PointsLedgerEntry).where(PointsLedgerEntry.user_id == p.user_id)
    cur = decode_cursor(cursor)
    if cur:
        q = q.where(PointsLedgerEntry.id < cursor_int(cur, "id"))
    rows = list((await session.scalars(q.order_by(PointsLedgerEntry.id.desc()).limit(limit + 1))).all())
    nxt = None
    if len(rows) > limit:
        rows = rows[:limit]
        nxt = encode_cursor({"id": rows[-1].id})
    c = await session.scalar(select(Creator).where(Creator.user_id == p.user_id))
    threshold = get_settings().creator_trip_threshold
    aps = await service.active_paying_subscribers(session, c.id) if c else None
    elig = (
        await session.scalar(select(CreatorRewardEligibility).where(CreatorRewardEligibility.creator_id == c.id))
        if c
        else None
    )
    return Rewards(
        points_balance=await points.balance(session, p.user_id),
        recent_entries=[LedgerEntry.model_validate(r) for r in rows],
        next_cursor=nxt,
        is_creator=c is not None,
        active_paying_subscribers=aps,
        trip_threshold=threshold,
        remaining_to_threshold=max(0, threshold - aps) if aps is not None else None,
        eligibility=Eligibility(
            reward=elig.reward,
            status=elig.status,
            qualified_at=elig.qualified_at,
            active_paying_subscribers_at_qualification=elig.active_paying_subscribers,
        )
        if elig
        else None,
    )
