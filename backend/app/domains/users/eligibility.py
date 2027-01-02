"""18+ eligibility and the registration records (spec: launch audience is 18 and above).

Age is completed calendar years on the current calendar date in `REFERENCE_TIME_ZONE` (the launch market, India):
the server clock decides, never the client's clock or zone. The 18th birthday itself is eligible. Someone born on
29 February completes a year on 1 March in years without that day. The date of birth is used for this check only:
it is not stored, logged or returned."""

from __future__ import annotations

import re
import uuid
from datetime import date
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.core.errors import ApiError, FieldError
from app.domains.users import policies
from app.domains.users.models import AccountEligibility, PolicyRecord

MINIMUM_AGE = 18
REFERENCE_TIME_ZONE = "Asia/Kolkata"
_MAXIMUM_AGE = 120
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def completed_years(born: date, on: date) -> int:
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def reference_date() -> date:
    return utcnow().astimezone(ZoneInfo(REFERENCE_TIME_ZONE)).date()


def _refuse(status: int, code: str, message: str) -> ApiError:
    # Never echo the submitted value.
    return ApiError(status, code, message, [FieldError(field="date_of_birth", code=code, message=message)])


def require_adult(date_of_birth: str | None) -> None:
    """Raise unless `date_of_birth` (YYYY-MM-DD) is a real date at least `MINIMUM_AGE` completed years ago."""
    if not date_of_birth:
        raise _refuse(422, "date_of_birth_required", "Enter your date of birth.")
    invalid = _refuse(422, "date_of_birth_invalid", "Enter a real date as YYYY-MM-DD.")
    if not _ISO_DATE.fullmatch(date_of_birth):
        raise invalid
    try:
        born = date.fromisoformat(date_of_birth)
    except ValueError:
        raise invalid from None
    today = reference_date()
    if born > today:
        raise _refuse(422, "date_of_birth_in_future", "The date of birth cannot be in the future.")
    age = completed_years(born, today)
    if age > _MAXIMUM_AGE:
        raise invalid
    if age < MINIMUM_AGE:
        raise _refuse(403, "age_requirement_not_met", f"You must be {MINIMUM_AGE} or older to use a ROVA account.")


async def complete_registration(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    date_of_birth: str | None,
    terms_version: str | None,
    privacy_version: str | None,
    flow: str,
) -> None:
    """Check eligibility and the shown versions, then record both. Raises before writing; the caller commits."""
    terms, privacy = policies.required()
    require_adult(date_of_birth)
    policies.require_shown(terms, terms_version)
    policies.require_shown(privacy, privacy_version)
    now = utcnow()
    await session.execute(
        insert(AccountEligibility)
        .values(user_id=user_id, confirmed_at=now, minimum_age=MINIMUM_AGE, reference_time_zone=REFERENCE_TIME_ZONE)
        .on_conflict_do_nothing()
    )
    for policy, action in ((terms, "accepted"), (privacy, "presented")):
        await session.execute(
            insert(PolicyRecord)
            .values(
                user_id=user_id,
                document=policy.document,
                version=policy.version,
                action=action,
                recorded_at=now,
                flow=flow,
                mechanism=policies.ACCEPTANCE_MECHANISM,
                policy_url=policy.url,
            )
            .on_conflict_do_nothing()
        )


async def confirmed(session: AsyncSession, user_id: uuid.UUID) -> AccountEligibility | None:
    return await session.scalar(select(AccountEligibility).where(AccountEligibility.user_id == user_id))


async def require_confirmed(session: AsyncSession, user_id: uuid.UUID) -> None:
    if await confirmed(session, user_id) is None:
        raise ApiError(
            403, "eligibility_required", "Complete registration (POST /auth/registration) before finishing setup."
        )


async def accepted_terms(session: AsyncSession, user_id: uuid.UUID) -> PolicyRecord | None:
    return await session.scalar(
        select(PolicyRecord)
        .where(PolicyRecord.user_id == user_id, PolicyRecord.document == "terms")
        .order_by(PolicyRecord.recorded_at.desc())
        .limit(1)
    )
