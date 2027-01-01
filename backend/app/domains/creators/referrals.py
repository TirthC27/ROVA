"""Referral hand-off from registration to the referral domain.

Contract for the caller (registration): call `apply_at_registration` once, only for a newly created account, only
after age eligibility has passed, inside the registration transaction. An underage or incomplete registration never
reaches it.

Contract for the implementation: never raise for a bad, unknown or ineligible code (an optional code must not block
registration; use a savepoint for writes that can fail), never commit, and report the result as a status."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schemas import ApiModel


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
    """None when no code was submitted. Attribution itself is implemented by the referral domain."""
    if referral is None or not (referral.manual_code or referral.install_code):
        return None
    return ReferralOutcome(status="unavailable")
