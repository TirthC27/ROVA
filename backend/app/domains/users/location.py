"""Unified location authorization (owner requirement 2026-12-17, supersedes the separate crowd-contribution consent).

One disclosed location permission covers nearby discovery and anonymised crowd intelligence. The server keeps:
* the current state per user in `user_consents` (purpose `location`, `policy_version` = disclosure version),
* every change in `audit_events` (`location_authorization.updated`).

A grant authorizes crowd observations only if it was made under the currently required disclosure version, so a
permission given for an older (or general-purpose) disclosure is never reused for a newly disclosed purpose.
Revocation stops new observations immediately and deletes the user's still-retained raw observations and
presence records.

Presence ingestion, `set_authorization` and account deletion serialize on one per-account transaction-level
advisory lock (`lock_presence_account`), so nothing can be recreated after a withdrawal or deletion.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import timedelta

from sqlalchemy import case, delete, select, text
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
# First key of the two-int advisory lock space; distinct from the namespace in discovery/venues/pipeline.py.
PRESENCE_LOCK_NS = 0x524F5650


async def lock_presence_account(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Per-account lock held until the caller's transaction commits or rolls back. Take it in the writing
    transaction before reading the authorization or changing any record; do not commit in between."""
    digest = hashlib.sha256(b"rova:presence-account:" + user_id.bytes).digest()
    await session.execute(
        text("SELECT pg_advisory_xact_lock(CAST(:ns AS integer), CAST(:key AS integer))"),
        {"ns": PRESENCE_LOCK_NS, "key": int.from_bytes(digest[:4], "big", signed=True)},
    )


async def status(session: AsyncSession, user_id: uuid.UUID) -> LocationAuthorization:
    required = get_settings().required_location_disclosure
    row = await session.scalar(
        select(UserConsent)
        .where(UserConsent.user_id == user_id, UserConsent.purpose == LOCATION_PURPOSE)
        .execution_options(populate_existing=True)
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
        adult_confirmed=bool(row and row.granted and row.age_confirmed),
    )


async def require_authorized(session: AsyncSession, user_id: uuid.UUID) -> None:
    st = await status(session, user_id)
    if st.status != "granted":
        raise forbidden(
            "location_authorization_required", f"Location is not authorized for crowd intelligence ({st.status})."
        )


async def require_presence_authorized(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Authorization plus the 18+ declaration, for POST /crowds/presence."""
    await require_authorized(session, user_id)
    if not (await status(session, user_id)).adult_confirmed:
        raise forbidden("age_confirmation_required", "Venue presence requires an 18 or older declaration.")


async def purge_presence(session: AsyncSession, user_id: uuid.UUID) -> int:
    """Delete this account's current presence record and event hashes. The caller holds the account lock."""
    from app.domains.crowds.models import PresenceEvent, VenuePresence

    secret = get_settings().contributor_hash_secret.get_secret_value()
    if len(secret) < 32:
        return 0
    c = keyed_hash(secret, str(user_id), "presence")
    removed = (await session.execute(delete(VenuePresence).where(VenuePresence.contributor_hash == c))).rowcount or 0
    res = await session.execute(delete(PresenceEvent).where(PresenceEvent.contributor_hash == c))
    return removed + (res.rowcount or 0)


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
    session: AsyncSession,
    user_id: uuid.UUID,
    granted: bool,
    disclosure_version: str,
    request_id: str | None,
    age_18_or_over: bool | None = None,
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
    await lock_presence_account(session, user_id)
    age = age_18_or_over if granted else None
    stmt = insert(UserConsent).values(
        user_id=user_id,
        purpose=LOCATION_PURPOSE,
        granted=granted,
        policy_version=disclosure_version,
        age_confirmed=age,
    )
    keep_age = granted and age_18_or_over is None  # an omitted declaration survives only the same disclosure
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["user_id", "purpose"],
            set_={
                "granted": granted,
                "policy_version": disclosure_version,
                "age_confirmed": case(
                    (UserConsent.policy_version == disclosure_version, UserConsent.age_confirmed), else_=None
                )
                if keep_age
                else age,
                "updated_at": utcnow(),
            },
        )
    )
    purged = 0
    if not granted:
        purged = await purge_retained_observations(session, user_id)
    if not granted or age_18_or_over is False:
        await purge_presence(session, user_id)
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
