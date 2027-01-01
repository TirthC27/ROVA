"""Referral hand-off from registration to the referral domain.

Contract for the caller (registration): call `apply_at_registration` once, only for a newly created account, only
after age eligibility has passed, inside the registration transaction. An underage or incomplete registration never
reaches it.

Contract for the implementation: never raise for a bad, unknown or ineligible code (an optional code must not block
registration; use a savepoint for writes that can fail), never commit, and report the result as a status."""

from __future__ import annotations

import logging
import uuid
from typing import Literal

from pydantic import Field
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.core.schemas import ApiModel
from app.domains.creators import service
from app.domains.users.models import User

log = logging.getLogger("rova.referrals")
# Anything else attach_referral refuses is reported as `not_eligible`.
_OUTCOMES = {
    "invalid_referral_code": "invalid_code",
    "self_referral": "self_referral",
    "referral_already_applied": "already_attributed",
}


class RegistrationReferral(ApiModel):
    # Lengths are generous on purpose: a malformed code is reported in ReferralOutcome, not as a 422.
    manual_code: str | None = Field(default=None, max_length=512, description="Code typed by the user.")
    install_code: str | None = Field(
        default=None, max_length=512, description="Code from an App Link or Play Install Referrer."
    )
    selected: Literal["manual", "install"] | None = Field(
        default=None, description="The user's choice when the two codes differ."
    )


class ReferralOutcome(ApiModel):
    status: Literal[
        "attributed", "invalid_code", "self_referral", "conflict", "not_eligible", "already_attributed", "unavailable"
    ]


async def apply_at_registration(
    session: AsyncSession, user_id: uuid.UUID, referral: RegistrationReferral | None, *, request_id: str | None
) -> ReferralOutcome | None:
    """None when no code was submitted.

    Two different well-formed codes with no `selected` give `conflict` and attribute nothing: the client asks the
    user and submits the choice to POST /creators/referrals. A malformed code never competes with a well-formed one."""
    if referral is None:
        return None
    submitted = {
        source: code
        for source, raw in (("manual", referral.manual_code), ("install", referral.install_code))
        if (code := service.normalise_code(raw or ""))
    }
    if not submitted:
        return None
    if await session.get(User, user_id) is None:
        return ReferralOutcome(status="unavailable")
    usable = {source: code for source, code in submitted.items() if service.REFERRAL_CODE.fullmatch(code)}
    if not usable:
        return ReferralOutcome(status="invalid_code")
    if len(set(usable.values())) > 1:
        if referral.selected is None:
            return ReferralOutcome(status="conflict")
        source = referral.selected
    else:  # the link is the source when both carry the same code
        source = "install" if "install" in usable else "manual"
    try:
        async with session.begin_nested():
            await service.attach_referral(session, user_id, usable[source], source=source)
    except ApiError as exc:
        return ReferralOutcome(status=_OUTCOMES.get(exc.code, "not_eligible"))
    except DBAPIError as exc:
        log.warning("referral_unavailable", extra={"request_id": request_id, "error_class": type(exc).__name__})
        return ReferralOutcome(status="unavailable")
    return ReferralOutcome(status="attributed")
