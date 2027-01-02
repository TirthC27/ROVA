"""Unified location authorization (owner requirement 2026-12-17, supersedes the separate crowd-contribution consent).

One disclosed location permission covers nearby discovery and anonymised crowd intelligence. The server keeps:
* the current state per user in `user_consents` (purpose `location`, `policy_version` = disclosure version),
* every change in `audit_events` (`location_authorization.updated`).

A grant authorizes crowd observations only if it was made under the currently required disclosure version, so a
permission given for an older (or general-purpose) disclosure is never reused for a newly disclosed purpose.
Revocation stops new observations immediately and deletes the user's still-retained raw observations and
presence records.

Presence ingestion, `set_authorization` and account deletion serialize on one per-account transaction-level
advisory lock (`lock_presence_account`), so nothing can be recreated after a withdrawal or deletion. A repeated
withdrawal changes nothing and returns the same response.

Contributor records are keyed with ROVA_CONTRIBUTOR_HASH_SECRET. The database holds a fingerprint of the secret in
use: writers with another secret are refused, and a purge that cannot compute the account's hash deletes every
transient record. Rotation: docs/backend/geofencing/SECRET_ROTATION.md.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import case, delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit
from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError, forbidden, not_configured
from app.core.models import AuditEvent
from app.core.security import keyed_hash
from app.domains.users.models import LOCATION_PURPOSE, UserConsent
from app.domains.users.schemas import LocationAuthorization

PURPOSES = ["nearby_discovery", "crowd_intelligence"]
# First key of the two-int advisory lock space; distinct from the namespace in discovery/venues/pipeline.py.
PRESENCE_LOCK_NS = 0x524F5650
# Shared by every writer or purger of contributor records, exclusive for secret rotation. Always taken after the
# account lock.
SECRET_LOCK_NS = 0x524F5653

log = logging.getLogger("rova.location")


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
        consent_generation=row.generation if row else 1,
    )


async def require_authorized(session: AsyncSession, user_id: uuid.UUID) -> LocationAuthorization:
    st = await status(session, user_id)
    if st.status != "granted":
        raise forbidden(
            "location_authorization_required", f"Location is not authorized for crowd intelligence ({st.status})."
        )
    return st


async def require_presence_authorized(session: AsyncSession, user_id: uuid.UUID) -> LocationAuthorization:
    """Authorization plus the 18+ declaration, for POST /crowds/presence."""
    st = await require_authorized(session, user_id)
    if not st.adult_confirmed:
        raise forbidden("age_confirmation_required", "Venue presence requires an 18 or older declaration.")
    return st


async def regranted_at(session: AsyncSession, user_id: uuid.UUID) -> datetime | None:
    """When the grant that followed the latest withdrawal was made; None for an account that never withdrew.

    A coordinate fix observed before then was made under a withdrawn authorization and must not count: what
    `consent_generation` does for presence events, on the route whose body carries no generation. A repeated grant
    does not move it."""
    generation = await session.scalar(
        select(UserConsent.generation).where(UserConsent.user_id == user_id, UserConsent.purpose == LOCATION_PURPOSE)
    )
    if (generation or 1) == 1:
        return None
    changes = (
        AuditEvent.target_type == "user",
        AuditEvent.target_id == str(user_id),
        AuditEvent.action == "location_authorization.updated",
    )
    granted = AuditEvent.details["granted"].astext
    withdrawal = select(func.max(AuditEvent.id)).where(*changes, granted == "false").scalar_subquery()
    return await session.scalar(
        select(func.min(AuditEvent.created_at)).where(*changes, granted == "true", AuditEvent.id > withdrawal)
    )


def _fingerprint(secret: str) -> bytes:
    return keyed_hash(secret, "rova:contributor-secret-fingerprint")


async def _registered_fingerprint(session: AsyncSession) -> bytes | None:
    """Holds off a rotation until the caller's transaction ends."""
    from app.domains.crowds.models import ContributorSecretEpoch

    await session.execute(text("SELECT pg_advisory_xact_lock_shared(CAST(:ns AS integer), 0)"), {"ns": SECRET_LOCK_NS})
    return await session.scalar(select(ContributorSecretEpoch.fingerprint))


async def require_current_secret(session: AsyncSession) -> str:
    """The secret to key a new contributor record with, in the transaction that writes it. 503 if it is missing or
    is not the registered one (a process still running the old secret, or a secret changed without rotation)."""
    from app.domains.crowds.models import ContributorSecretEpoch

    secret = get_settings().contributor_hash_secret.get_secret_value()
    if len(secret) < 32:
        raise not_configured("crowd_contributions")
    registered = await _registered_fingerprint(session)
    if registered is None:  # first write on this database
        await session.execute(
            insert(ContributorSecretEpoch).values(id=1, fingerprint=_fingerprint(secret)).on_conflict_do_nothing()
        )
        registered = await session.scalar(select(ContributorSecretEpoch.fingerprint))
    if registered != _fingerprint(secret):
        raise not_configured("crowd_contributions")
    return secret


async def _purge_secret(session: AsyncSession) -> tuple[str | None, bool]:
    """(secret that can find this account's records or None, whether records may exist that it cannot find)."""
    secret = get_settings().contributor_hash_secret.get_secret_value()
    registered = await _registered_fingerprint(session)
    if len(secret) >= 32 and (registered is None or registered == _fingerprint(secret)):
        return secret, False
    if registered is None:
        return None, False  # no usable secret and nothing was ever written
    log.warning("contributor_secret_mismatch: purging all transient records")
    return None, True


async def purge_presence(session: AsyncSession, user_id: uuid.UUID) -> int:
    """Delete this account's current presence record and event hashes. The caller holds the account lock. If the
    configured secret is not the registered one, delete every account's: they expire within 48 hours anyway."""
    from app.domains.crowds.models import PresenceEvent, VenuePresence

    secret, delete_all = await _purge_secret(session)
    records, events = delete(VenuePresence), delete(PresenceEvent)
    if secret is not None:
        c = keyed_hash(secret, str(user_id), "presence")
        records = records.where(VenuePresence.contributor_hash == c)
        events = events.where(PresenceEvent.contributor_hash == c)
    elif not delete_all:
        return 0
    removed = (await session.execute(records)).rowcount or 0
    return removed + ((await session.execute(events)).rowcount or 0)


async def purge_retained_observations(session: AsyncSession, user_id: uuid.UUID) -> int:
    """Delete this user's raw observations still inside the retention window (hash = HMAC(user, day)). Deletes
    every retained observation if the configured secret is not the registered one."""
    from app.domains.crowds.models import CrowdObservation

    secret, delete_all = await _purge_secret(session)
    stmt = delete(CrowdObservation)
    if secret is not None:
        today = utcnow().date()
        days = get_settings().crowd_observation_retention_hours // 24 + 2
        hashes = [keyed_hash(secret, str(user_id), (today - timedelta(days=i)).isoformat()) for i in range(days)]
        stmt = stmt.where(CrowdObservation.contributor_hash.in_(hashes))
    elif not delete_all:
        return 0
    res = await session.execute(stmt)
    return res.rowcount or 0


def _transient_tables() -> dict[str, type]:
    from app.domains.crowds.models import CrowdObservation, PresenceEvent, VenuePresence

    return {
        "venue_presence": VenuePresence,
        "presence_events": PresenceEvent,
        "crowd_observations": CrowdObservation,
    }


async def rotate_contributor_secret(session: AsyncSession) -> dict[str, int]:
    """Delete every record keyed under any secret and register the configured one. Waits for in-flight writers.
    The caller commits. Returns rows deleted per table."""
    from app.domains.crowds.models import ContributorSecretEpoch

    secret = get_settings().contributor_hash_secret.get_secret_value()
    if len(secret) < 32:
        raise not_configured("crowd_contributions")
    await session.execute(text("SELECT pg_advisory_xact_lock(CAST(:ns AS integer), 0)"), {"ns": SECRET_LOCK_NS})
    values = {"fingerprint": _fingerprint(secret), "registered_at": utcnow()}
    await session.execute(
        insert(ContributorSecretEpoch).values(id=1, **values).on_conflict_do_update(index_elements=["id"], set_=values)
    )
    return {name: (await session.execute(delete(m))).rowcount or 0 for name, m in _transient_tables().items()}


async def contributor_secret_state(session: AsyncSession) -> tuple[str, dict[str, int]]:
    """For the rotation script: "matches", "differs" or "none", and transient row counts."""
    secret = get_settings().contributor_hash_secret.get_secret_value()
    registered = await _registered_fingerprint(session)
    state = "none" if registered is None else "matches" if registered == _fingerprint(secret) else "differs"
    counts = {
        name: await session.scalar(select(func.count()).select_from(m)) or 0 for name, m in _transient_tables().items()
    }
    return state, counts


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
    # A withdrawal retires every event made before it, whatever timestamp the event carries.
    if not granted:  # the `where` below limits this to a row that was granted
        retired = {"generation": UserConsent.generation + 1}
    elif age_18_or_over is False:
        retired = {"generation": UserConsent.generation + case((UserConsent.age_confirmed.is_(True), 1), else_=0)}
    else:
        retired = {}
    res = await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["user_id", "purpose"],
            where=None if granted else UserConsent.granted.is_(True),  # a repeated withdrawal changes nothing
            set_={
                "granted": granted,
                "policy_version": disclosure_version,
                "age_confirmed": case(
                    (UserConsent.policy_version == disclosure_version, UserConsent.age_confirmed), else_=None
                )
                if keep_age
                else age,
                "updated_at": utcnow(),
                **retired,
            },
        ).returning(UserConsent.user_id)
    )
    changed = res.first() is not None
    purged = 0
    if not granted:
        purged = await purge_retained_observations(session, user_id)
    if not granted or age_18_or_over is False:
        await purge_presence(session, user_id)
    if changed:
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
