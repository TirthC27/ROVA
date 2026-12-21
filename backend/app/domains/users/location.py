"""Unified location authorization (owner requirement 2026-12-17, supersedes the separate crowd-contribution consent).

One disclosed location permission covers nearby discovery and anonymised crowd intelligence. The server keeps:
* the current state per user in `user_consents` (purpose `location`, `policy_version` = disclosure version),
* every change in `audit_events` (`location_authorization.updated`).

A grant authorizes crowd observations only if it was made under the currently required disclosure version, so a
permission given for an older (or general-purpose) disclosure is never reused for a newly disclosed purpose.
Revocation stops new observations immediately and deletes the user's still-retained raw observations.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit
from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError, forbidden, not_configured
from app.core.security import keyed_hash
from app.domains.users.models import LOCATION_PURPOSE, UserConsent
from app.domains.users.schemas import LocationAuthorization

PURPOSES = ["nearby_discovery", "crowd_intelligence"]


async def status(session: AsyncSession, user_id: uuid.UUID) -> LocationAuthorization:
    required = get_settings().required_location_disclosure
    row = await session.scalar(
        select(UserConsent).where(UserConsent.user_id == user_id, UserConsent.purpose == LOCATION_PURPOSE)
    )
    if row is None:
        st = "not_granted"
    elif not row.granted:
        st = "revoked"
    elif required is None or row.policy_version != required:
        st = "reauthorization_required"
    else:
        st = "granted"
    return LocationAuthorization(
        status=st,
        disclosure_version=row.policy_version if row else None,
        required_disclosure_version=required,
        purposes=PURPOSES,
        crowd_contribution_active=st == "granted",
        updated_at=row.updated_at if row else None,
    )


async def require_authorized(session: AsyncSession, user_id: uuid.UUID) -> None:
    st = await status(session, user_id)
    if st.status != "granted":
        raise forbidden(
            "location_authorization_required", f"Location is not authorized for crowd intelligence ({st.status})."
        )


async def purge_retained_observations(session: AsyncSession, user_id: uuid.UUID) -> int:
    """Delete this user's raw observations still inside the retention window (hash = HMAC(user, day))."""
    from app.domains.crowds.models import CrowdObservation

    s = get_settings()
    secret = s.contributor_hash_secret.get_secret_value()
    if len(secret) < 32:
        return 0
    today = utcnow().date()
    days = s.crowd_observation_retention_hours // 24 + 2
    hashes = [keyed_hash(secret, str(user_id), (today - timedelta(days=i)).isoformat()) for i in range(days)]
    res = await session.execute(delete(CrowdObservation).where(CrowdObservation.contributor_hash.in_(hashes)))
    return res.rowcount or 0


async def set_authorization(
    session: AsyncSession, user_id: uuid.UUID, granted: bool, disclosure_version: str, request_id: str | None
) -> LocationAuthorization:
    required = get_settings().required_location_disclosure
    if granted:
        if required is None:
            raise not_configured("location_disclosure")
        if disclosure_version != required:
            raise ApiError(
                422,
                "disclosure_version_outdated",
                f"Show the current location disclosure ({required}) before granting.",
            )
    await session.execute(
        insert(UserConsent)
        .values(user_id=user_id, purpose=LOCATION_PURPOSE, granted=granted, policy_version=disclosure_version)
        .on_conflict_do_update(
            index_elements=["user_id", "purpose"],
            set_={"granted": granted, "policy_version": disclosure_version, "updated_at": utcnow()},
        )
    )
    purged = 0 if granted else await purge_retained_observations(session, user_id)
    audit.record(
        session,
        actor_type="user",
        actor_id=user_id,
        action="location_authorization.updated",
        target_type="user",
        target_id=user_id,
        request_id=request_id,
        details={"granted": granted, "disclosure_version": disclosure_version, "purged_observations": purged},
    )
    await session.flush()
    return await status(session, user_id)
