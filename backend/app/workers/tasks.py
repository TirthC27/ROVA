"""Job handlers (registered with app.core.jobs)."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError
from app.core.jobs import handler
from app.core.models import IdempotencyKey, Job, TriggerCounter
from app.domains.billing.models import Entitlement, Purchase
from app.domains.creators.service import evaluate_rewards
from app.domains.crowds import engine, presence
from app.domains.crowds.models import CrowdAggregate
from app.domains.discovery import ingestion as _ingestion  # noqa: F401  (registers ingest_wikidata)
from app.domains.discovery import publication
from app.domains.discovery.models import Destination
from app.domains.notifications import service as _notifications  # noqa: F401  (registers push_send)
from app.domains.users import deletion as _deletion  # noqa: F401  (registers account_cleanup, media_file_delete)
from app.domains.users.models import RefreshToken, UsedIdToken

log = logging.getLogger("rova.tasks")


@handler("crowd_aggregate")
async def crowd_aggregate(session: AsyncSession, _: dict[str, Any]) -> None:
    wm = get_settings().crowd_window_minutes
    current = engine.window_floor(utcnow(), wm)
    for i in (1, 2):  # the last two completed windows (late fixes land in the previous one)
        await engine.aggregate_window(session, current - timedelta(minutes=wm * i))
    await engine.refresh_conditions(session)


@handler("crowd_alerts")
async def crowd_alerts(session: AsyncSession, _: dict[str, Any]) -> None:
    await engine.evaluate_alerts(session)


@handler("crowd_purge")
async def crowd_purge(session: AsyncSession, _: dict[str, Any]) -> None:
    n = await engine.purge_observations(session) + await presence.purge_expired(session)
    # Aggregates are kept 400 days (enough for seasonal models), then dropped.
    await session.execute(delete(CrowdAggregate).where(CrowdAggregate.window_start < utcnow() - timedelta(days=400)))
    log.info("crowd_purge", extra={"job": "crowd_purge", "error_code": f"deleted={n}"})


@handler("crowd_train")
async def crowd_train(session: AsyncSession, _: dict[str, Any]) -> None:
    dest_ids = (
        await session.scalars(
            select(CrowdAggregate.destination_id)
            .where(CrowdAggregate.level.is_not(None), CrowdAggregate.window_start > utcnow() - timedelta(weeks=12))
            .group_by(CrowdAggregate.destination_id)
        )
    ).all()
    for d in dest_ids:
        await engine.train_destination(session, d)


@handler("entitlement_expire")
async def entitlement_expire(session: AsyncSession, _: dict[str, Any]) -> None:
    await session.execute(
        update(Entitlement)
        .where(
            Entitlement.status.in_(("active", "grace")),
            Entitlement.ends_at.is_not(None),
            Entitlement.ends_at <= utcnow(),
        )
        .values(status="expired")
    )


@handler("billing_reconcile")
async def billing_reconcile(session: AsyncSession, _: dict[str, Any]) -> None:
    from app.domains.billing.google_play import get_play_client
    from app.domains.billing.service import reconcile_token

    try:
        client = get_play_client()
    except ApiError:
        log.warning("billing_reconcile_skipped_not_configured")
        return
    now = utcnow()
    tokens = (
        await session.execute(
            select(Purchase.provider, Purchase.purchase_token, Purchase.product_id)
            .where(
                Purchase.state.in_(("active", "in_grace", "on_hold", "paused", "canceled", "pending")),
                (Purchase.last_verified_at < now - timedelta(hours=24))
                | (Purchase.expires_at < now + timedelta(hours=6)),
            )
            .limit(500)
        )
    ).all()
    for provider, token, product in tokens:
        await reconcile_token(session, client, provider, token, product)
        await session.commit()


@handler("creator_rewards")
async def creator_rewards(session: AsyncSession, _: dict[str, Any]) -> None:
    await evaluate_rewards(session)


@handler("housekeeping")
async def housekeeping(session: AsyncSession, _: dict[str, Any]) -> None:
    now = utcnow()
    await session.execute(delete(IdempotencyKey).where(IdempotencyKey.created_at < now - timedelta(hours=48)))
    await session.execute(delete(UsedIdToken).where(UsedIdToken.expires_at < now))
    await session.execute(delete(RefreshToken).where(RefreshToken.expires_at < now - timedelta(days=7)))
    await session.execute(delete(Job).where(Job.status == "succeeded", Job.finished_at < now - timedelta(days=7)))
    await session.execute(delete(TriggerCounter).where(TriggerCounter.expires_at < now))


@handler("besttime_housekeeping")
async def besttime_housekeeping(session: AsyncSession, _: dict[str, Any]) -> None:
    from app.domains.crowds.besttime import service as bt

    n = await bt.purge(session)
    log.info("besttime_housekeeping", extra={"job": "besttime_housekeeping", "error_code": str(n)})
    if n["held_unreconciled"]:
        # Operator action: each held venue serves cached data only until it is reconciled (admin route or
        # scripts/besttime_reconcile.py). Escalates to ERROR when holds accumulate or age.
        h = n["held_summary"]
        s = get_settings()
        oldest = h["oldest_age_seconds"] or 0
        level = (
            logging.ERROR
            if h["held"] >= s.besttime_hold_alert_count or oldest >= s.besttime_hold_alert_age_hours * 3600
            else logging.WARNING
        )
        log.log(
            level,
            "besttime_unreconciled_holds",
            extra={
                "job": "besttime_housekeeping",
                "error_code": f"held={h['held']} oldest_s={oldest} credits_at_stake={h['credits_at_stake']}",
            },
        )


@handler("besttime_proactive_live")
async def besttime_proactive_live(session: AsyncSession, _: dict[str, Any]) -> None:
    """Optional proactive live refresh of hot venues in their busiest hours. Disabled by default (Sprint 2)."""
    from app.domains.crowds.besttime import service as bt
    from app.domains.crowds.besttime.models import BestTimeMapping

    for venue_id in await bt.proactive_candidates(session):
        mapped = select(BestTimeMapping.destination_id).where(
            BestTimeMapping.besttime_venue_id == venue_id,
            # Several destinations may share a venue: take one the API serves.
            BestTimeMapping.destination_id.in_(select(Destination.id).where(publication.eligible())),
        )
        dest_id = await session.scalar(mapped.limit(1))
        dest = await session.get(Destination, dest_id) if dest_id else None
        if dest is None:
            continue
        out = await bt.ensure_fresh(
            session, dest, bt.Demand(trigger="refresh", want_live=True, enforce_abuse_limits=False)
        )
        if out.live_reason in ("budget_limited", "provider_outage"):
            break


@handler("demo_crowd_tick")
async def demo_crowd_tick(session: AsyncSession, _: dict[str, Any]) -> None:
    """Demo mode only: synthetic contributor observations feeding the real crowd pipeline."""
    if not get_settings().is_demo:
        return
    from app.demo import simulation

    await simulation.tick(session)
