"""Demo-mode sign-in and environment description. Present in the contract in both modes; inert in live."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import DB
from app.core.errors import ErrorResponse, not_found
from app.core.mode import require_demo
from app.core.ratelimit import Limit, by_ip
from app.core.schemas import ApiModel
from app.domains.auth import service
from app.domains.auth.schemas import SignInResponse
from app.domains.users.models import AuthIdentity
from app.domains.users.service import build_me

router = APIRouter(tags=["environment"])

DemoAccount = Literal["traveller", "plus", "creator", "newcomer", "admin"]
DEMO_ACCOUNTS: dict[str, str] = {
    "traveller": "Free traveller with wishlist, footprints and notifications",
    "plus": "ROVA Plus subscriber (test monthly subscription)",
    "creator": "Approved creator with referrals, points and complimentary Plus",
    "newcomer": "Fresh account that has not completed onboarding",
    "admin": "Moderator/admin for the internal admin API",
}


def _admin_allowed() -> bool:
    settings = get_settings()
    return settings.environment in ("development", "test") and settings.api_base_url.startswith(
        ("http://localhost:", "http://127.0.0.1:")
    )


class DemoAccountInfo(ApiModel):
    key: DemoAccount
    description: str


class EnvironmentInfo(ApiModel):
    mode: Literal["demo", "live"]
    simulated_data: bool = Field(
        description="True in demo: crowds, tips, footprints, users and payments are "
        "simulated. Show a persistent 'Demo - simulated data' label."
    )
    demo_sign_in: bool
    simulated_payments: bool
    notice: str | None
    demo_accounts: list[DemoAccountInfo]
    contract_version: str


class DemoSignInRequest(ApiModel):
    account: DemoAccount


@router.get(
    "/environment",
    response_model=EnvironmentInfo,
    operation_id="getEnvironment",
    summary="Which environment this API serves (demo or live)",
)
async def environment() -> EnvironmentInfo:
    from app.main import CONTRACT_VERSION

    demo = get_settings().is_demo
    return EnvironmentInfo(
        mode="demo" if demo else "live",
        simulated_data=demo,
        demo_sign_in=demo,
        simulated_payments=demo,
        notice="Demo environment: users, crowd levels, tips, footprints, notifications and payments are test data. "
        "Destinations, photos, boundaries and maps are real open data."
        if demo
        else None,
        demo_accounts=[
            DemoAccountInfo(key=k, description=v) for k, v in DEMO_ACCOUNTS.items() if k != "admin" or _admin_allowed()
        ] if demo else [],
        contract_version=CONTRACT_VERSION,
    )


@router.post(
    "/auth/demo",
    response_model=SignInResponse,
    operation_id="signInDemo",
    tags=["auth"],
    summary="Demo only: sign in as a seeded test account (404 demo_mode_disabled in live)",
    responses={404: {"model": ErrorResponse}},
    dependencies=[Depends(by_ip(Limit("auth_demo", 30, 60)))],
)
async def demo_sign_in(body: DemoSignInRequest, session: DB) -> SignInResponse:
    require_demo()
    if body.account == "admin" and not _admin_allowed():
        raise not_found("demo account")
    user_id = await session.scalar(
        select(AuthIdentity.user_id).where(AuthIdentity.provider == "demo", AuthIdentity.subject == body.account)
    )
    if user_id is None:
        raise not_found("demo account (run the demo seed command)")
    tokens = await service.create_session(session, user_id, f"demo:{body.account}")
    me = await build_me(session, user_id)
    await session.commit()
    return SignInResponse(**tokens.model_dump(), is_new_user=False, user=me)
