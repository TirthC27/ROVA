"""Venue presence (Sprint 3): one current, expiring record per account, updated by on-device confirmations.

No coordinates arrive or are stored, and nothing here is logged or audited per contributor. Presence never writes
`crowd_aggregates` or `crowd_conditions`, so it cannot replace provider values or reach the heatmap. The server
stores the device's claim; it does not verify physical location. Correctness relies on PostgreSQL only.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError, conflict, not_found
from app.core.security import keyed_hash
from app.domains.crowds.models import PresenceEvent, VenuePresence
from app.domains.crowds.schemas import CommunityPresence, PresenceEventIn, PresenceEventResult
from app.domains.discovery.geofences import venue_eligibility
from app.domains.users import location

MIN_PUBLIC_COHORT = 10  # the published bands start here, whatever ROVA_CROWD_MIN_COHORT says


def _floor(t: datetime, seconds: int) -> datetime:
    return datetime.fromtimestamp(int(t.timestamp()) // seconds * seconds, UTC)


def _window_of(confirmed_at: datetime, seconds: int) -> datetime:
    """The `observation_window` behind a stored `confirmed_at`, which is capped at the receipt time: the next bucket
    boundary. With a future tolerance shorter than a bucket (the default) this is the window that was sent."""
    return _floor(confirmed_at + timedelta(seconds=seconds, microseconds=-1), seconds)


async def ingest(session: AsyncSession, user_id: uuid.UUID, event: PresenceEventIn) -> PresenceEventResult:
    """Process one event in one transaction. 4xx/5xx leave the event id unconsumed."""
    s = get_settings()
    # The lock comes before the authorization check, so a concurrent withdrawal or deletion either sees this
    # event's rows and deletes them, or commits first and makes the check fail.
    await location.lock_presence_account(session, user_id)
    secret = await location.require_current_secret(session)
    authorization = await location.require_presence_authorized(session, user_id)

    now = utcnow()
    window = event.observation_window
    if (
        window.tzinfo is None
        or window.timestamp() % s.presence_bucket_seconds != 0
        or window > now + timedelta(seconds=s.presence_max_future_seconds)
    ):
        raise ApiError(422, "observation_time_invalid", "observation_window is not aligned or lies in the future.")
    venue = await venue_eligibility(session, event.venue_id)
    if venue is None:
        raise not_found("venue")
    eligible, version = venue
    if not eligible:
        raise ApiError(422, "venue_not_eligible", "This venue does not accept presence observations.")
    if version != event.boundary_version:
        raise conflict("boundary_version_mismatch", "The venue boundary changed. Fetch the cell again.")

    confirmed_at = min(now, window)
    contributor = keyed_hash(secret, str(user_id), "presence")

    async def current() -> VenuePresence | None:
        return await session.scalar(
            select(VenuePresence)
            .where(VenuePresence.contributor_hash == contributor)
            .execution_options(populate_existing=True)
        )

    async def result(status: str) -> PresenceEventResult:
        row = await current()
        out = PresenceEventResult(
            event_id=event.event_id,
            status=status,  # type: ignore[arg-type]
            expires_at=row.expires_at if row and row.destination_id == event.venue_id else None,
            next_heartbeat_seconds=s.presence_heartbeat_seconds,
            server_time=utcnow(),
            consent_generation=authorization.consent_generation,
        )
        await session.commit()  # releases the account lock
        return out

    stale_after = timedelta(seconds=s.presence_queue_expiry_seconds + s.presence_bucket_seconds)
    # Made under an authorization that has since been withdrawn: never counts, and the id is not consumed.
    obsolete = (event.consent_generation or 1) != authorization.consent_generation
    if obsolete or confirmed_at <= now - stale_after:
        return await result("stale")
    inserted = await session.scalar(
        insert(PresenceEvent)
        .values(
            event_hash=keyed_hash(secret, str(user_id), "presence-event", str(event.event_id)),
            contributor_hash=contributor,
        )
        .on_conflict_do_nothing()
        .returning(PresenceEvent.event_hash)
    )
    if inserted is None:
        return await result("duplicate")
    row = await current()
    if row is not None:
        if row.destination_id != event.venue_id:
            # Ordered by observation window, not arrival. In the same window neither is newer: the accepted one stays.
            if _window_of(row.confirmed_at, s.presence_bucket_seconds) >= window:
                return await result("superseded")
        elif confirmed_at - row.confirmed_at < timedelta(seconds=s.presence_min_interval_seconds):
            return await result("too_soon")
    values = {
        "destination_id": event.venue_id,
        "confirmed_at": confirmed_at,
        "expires_at": confirmed_at + timedelta(seconds=s.presence_fresh_seconds + s.presence_grace_seconds),
        "accuracy_band": event.accuracy_band,
    }
    await session.execute(
        insert(VenuePresence)
        .values(contributor_hash=contributor, **values)
        .on_conflict_do_update(index_elements=["contributor_hash"], set_=values)
    )
    return await result("accepted")


def _insufficient(destination_id: uuid.UUID, reason: str) -> CommunityPresence:
    s = get_settings()
    return CommunityPresence(
        destination_id=destination_id,
        status="insufficient_data",
        reason=reason,  # type: ignore[arg-type]
        contributor_band=None,
        freshness=None,
        window_seconds=s.presence_fresh_seconds + s.presence_grace_seconds,
        as_of=None,
    )


async def community(session: AsyncSession, destination_id: uuid.UUID) -> CommunityPresence:
    """The public view: `signal` only while public display is on."""
    if not get_settings().presence_public_enabled:
        return _insufficient(destination_id, "display_disabled")
    return await signal(session, destination_id)


async def signal(session: AsyncSession, destination_id: uuid.UUID) -> CommunityPresence:
    """Thresholded, banded view of unexpired records. Never exact counts, identities or per-user times.

    It describes participating users only, not how many people are there. Computed whether or not public display is
    on, so it can be verified without publishing; `community` is the only caller that serves it. A venue that no
    longer accepts presence (sensitive, not for visitors, disabled, unpublished, unknown) reads `below_threshold`,
    so records made before the exclusion are not shown."""
    s = get_settings()
    out = _insufficient(destination_id, "below_threshold")
    venue = await venue_eligibility(session, destination_id)
    if venue is None or not venue[0]:
        return out
    now = utcnow()
    k = max(MIN_PUBLIC_COHORT, s.crowd_min_cohort)
    fresh_after = now - timedelta(seconds=s.presence_fresh_seconds)
    total, fresh = (
        await session.execute(
            select(
                func.count(VenuePresence.contributor_hash.distinct()),
                func.count(VenuePresence.contributor_hash.distinct()).filter(VenuePresence.confirmed_at > fresh_after),
            ).where(VenuePresence.destination_id == destination_id, VenuePresence.expires_at > now)
        )
    ).one()
    if total < k:
        return out
    out.status, out.reason = "available", None
    out.contributor_band = "100+" if total >= 100 else "25-99" if total >= 25 else "10-24"
    out.freshness = "fresh" if fresh >= k else "recent"
    out.as_of = _floor(now, s.presence_bucket_seconds)
    return out


async def purge_expired(session: AsyncSession, now: datetime | None = None) -> int:
    """Delete expired presence records and event hashes past the raw retention window."""
    now = now or utcnow()
    cutoff = now - timedelta(hours=get_settings().crowd_observation_retention_hours)
    expired = await session.execute(delete(VenuePresence).where(VenuePresence.expires_at <= now))
    events = await session.execute(delete(PresenceEvent).where(PresenceEvent.received_at < cutoff))
    return (expired.rowcount or 0) + (events.rowcount or 0)
