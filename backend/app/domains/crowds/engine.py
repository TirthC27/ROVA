"""Crowd engine: ingestion -> k-anonymous aggregation -> published conditions -> predictions -> alerts.

Methodology (docs/backend/CROWD_METHODOLOGY.md):
* Only fixes from users with a current unified location authorization are accepted. A fix is matched to
  a destination by `attribution.destination_for_fix`; unmatched and uncertain fixes are discarded, never
  stored. Sensitive destinations take none. No coordinates or user ids are stored, only a per-day keyed
  contributor hash used to count distinct contributors per window, at one destination per window: that of the
  latest observed fix, whatever order fixes arrive in.
* Aggregates count distinct contributors per destination per window. Counts below the minimum cohort
  (ROVA_CROWD_MIN_COHORT, default 10) are suppressed (stored as NULL) and never published.
* The level is *relative busyness for that place*: the percentile of the current distinct-contributor
  count within the destination's own publishable (>= k) windows of the last 28 days. It needs at least
  ROVA_CROWD_MIN_BASELINE_WINDOWS such windows. It is a sample-based indicator, not a visitor count.
* `observed` with `estimated_visitors` is only produced from authorized sources reporting real counts.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError
from app.core.security import keyed_hash
from app.domains.crowds import attribution
from app.domains.crowds.models import (
    CrowdAggregate,
    CrowdAlertSubscription,
    CrowdCondition,
    CrowdObservation,
    CrowdPrediction,
    CrowdSourceReading,
    PredictionModel,
)
from app.domains.crowds.schemas import CrowdCondition as CrowdConditionOut
from app.domains.crowds.schemas import ObservationBatch, ObservationResult
from app.domains.discovery import publication
from app.domains.discovery.models import Destination
from app.domains.users import location

LEVEL_RANK = {"low": 0, "moderate": 1, "high": 2}
MAX_OBS_AGE = timedelta(minutes=10)
MAX_OBS_FUTURE = timedelta(minutes=1)


def window_floor(t: datetime, minutes: int) -> datetime:
    t = t.replace(second=0, microsecond=0)
    return t - timedelta(minutes=t.minute % minutes)


# --- Ingestion ----------------------------------------------------------------------------------


async def ingest_observations(session: AsyncSession, user_id: uuid.UUID, batch: ObservationBatch) -> ObservationResult:
    """Caller must hold the account lock (app.domains.users.location.lock_presence_account), which makes the order
    check below atomic, and must have verified location authorization (require_authorized)."""
    s = get_settings()
    secret = await location.require_current_secret(session)
    regranted = await location.regranted_at(session, user_id)
    now = utcnow()
    accepted = discarded = 0
    counted: set[tuple[uuid.UUID, datetime]] = set()  # stored by this batch
    # Oldest first (naive times are discarded below), so a batch that moves on counts only its latest place.
    for obs in sorted(batch.observations, key=lambda o: o.observed_at.timestamp()):
        t = obs.observed_at
        if (
            t.tzinfo is None
            or not (now - MAX_OBS_AGE <= t <= now + MAX_OBS_FUTURE)
            or obs.accuracy_m > 100
            or (regranted is not None and t < regranted)  # observed before the current authorization
        ):
            discarded += 1
            continue
        dest_id = await attribution.destination_for_fix(session, obs.lat, obs.lon, obs.accuracy_m)
        if dest_id is None:
            discarded += 1
            continue
        ws = window_floor(min(t, now), s.crowd_window_minutes)
        h = keyed_hash(secret, str(user_id), ws.date().isoformat())
        mine = (CrowdObservation.window_start == ws, CrowdObservation.contributor_hash == h)
        # A delayed fix never replaces a newer one elsewhere; at equal times the one already accepted stays.
        newer = await session.scalar(
            select(CrowdObservation.id)
            .where(*mine, CrowdObservation.destination_id != dest_id, CrowdObservation.observed_at >= t)
            .limit(1)
        )
        if newer is not None:
            discarded += 1
            continue
        res = await session.execute(
            insert(CrowdObservation)
            .values(
                destination_id=dest_id,
                window_start=ws,
                contributor_hash=h,
                accuracy_m=int(obs.accuracy_m),
                observed_at=t,
            )
            .on_conflict_do_nothing(constraint="uq_obs_dedupe")
            .returning(CrowdObservation.id)
        )
        if res.scalar_one_or_none() is None:
            discarded += 1
            # Counted once, but still here at `t`: an in-between fix from elsewhere must not move the contributor.
            await session.execute(
                update(CrowdObservation)
                .where(*mine, CrowdObservation.destination_id == dest_id)
                .values(observed_at=func.greatest(CrowdObservation.observed_at, t))
            )
        else:
            accepted += 1
            counted.add((dest_id, ws))
        # One place per contributor and window, as for presence records: moving on replaces the earlier place.
        left = await session.scalars(
            delete(CrowdObservation)
            .where(*mine, CrowdObservation.destination_id != dest_id)
            .returning(CrowdObservation.destination_id)
        )
        for previous in left:
            if (previous, ws) in counted:
                counted.remove((previous, ws))
                accepted -= 1
                discarded += 1
    await session.commit()
    return ObservationResult(accepted=accepted, discarded=discarded)


# --- Aggregation --------------------------------------------------------------------------------


def level_from_percentile(pct: float) -> str:
    return "low" if pct <= 0.4 else "moderate" if pct <= 0.8 else "high"


async def aggregate_window(session: AsyncSession, window_start: datetime) -> int:
    """Upsert aggregates for one completed window. Idempotent. Returns destinations aggregated."""
    s = get_settings()
    k = s.crowd_min_cohort
    wm = s.crowd_window_minutes
    counts = (
        await session.execute(
            select(CrowdObservation.destination_id, func.count(func.distinct(CrowdObservation.contributor_hash)))
            .where(CrowdObservation.window_start == window_start)
            .group_by(CrowdObservation.destination_id)
        )
    ).all()
    # Excluded since the fixes arrived (sensitive, not for visitors, disabled): no aggregate is written.
    allowed = await attribution.contribution_ids(session, [dest_id for dest_id, _ in counts])
    counts = [row for row in counts if row[0] in allowed]
    for dest_id, n in counts:
        count = int(n) if n >= k else None
        level = None
        if count is not None:
            hist = (
                (
                    await session.execute(
                        select(CrowdAggregate.contributor_count).where(
                            CrowdAggregate.destination_id == dest_id,
                            CrowdAggregate.window_start < window_start,
                            CrowdAggregate.window_start >= window_start - timedelta(days=28),
                        )
                    )
                )
                .scalars()
                .all()
            )
            # Baseline = this place's own publishable windows (>= k contributors). Suppressed windows are
            # excluded: counting them as zero would push every visible window to a high percentile.
            values = [v for v in hist if v is not None]
            if len(values) >= s.crowd_min_baseline_windows:
                pct = sum(1 for v in values if v <= count) / len(values)
                level = level_from_percentile(pct)
        await session.execute(
            insert(CrowdAggregate)
            .values(
                destination_id=dest_id,
                window_start=window_start,
                window_minutes=wm,
                contributor_count=count,
                suppressed=count is None,
                level=level,
            )
            .on_conflict_do_update(
                constraint="uq_aggregate_window",
                set_={"contributor_count": count, "suppressed": count is None, "level": level, "computed_at": utcnow()},
            )
        )
    return len(counts)


def _confidence(count: int, baseline: int, k: int) -> str:
    if count >= 4 * k and baseline >= 200:
        return "high"
    if count >= 2 * k and baseline >= 48:
        return "medium"
    return "low"


def _band(count: int) -> str:
    return "5-9" if count < 10 else "10-24" if count < 25 else "25-99" if count < 100 else "100+"


def _source_level(r: CrowdSourceReading) -> str | None:
    if r.level:
        return r.level
    if r.visitor_count is not None and r.capacity:
        ratio = r.visitor_count / r.capacity
        return "low" if ratio < 0.4 else "moderate" if ratio < 0.75 else "high"
    return None


async def refresh_conditions(session: AsyncSession, now: datetime | None = None) -> int:
    """Recompute published conditions for destinations with recent signals. Returns rows written."""
    s = get_settings()
    now = now or utcnow()
    wm = s.crowd_window_minutes
    validity = timedelta(minutes=s.crowd_condition_validity_minutes)
    recent_since = window_floor(now, wm) - timedelta(minutes=2 * wm)
    written = 0

    readings = (
        await session.scalars(
            select(CrowdSourceReading)
            .where(CrowdSourceReading.valid_until > now, CrowdSourceReading.observed_at <= now)
            .order_by(CrowdSourceReading.destination_id, CrowdSourceReading.observed_at.desc())
        )
    ).all()
    latest_reading: dict[uuid.UUID, CrowdSourceReading] = {}
    for r in readings:
        latest_reading.setdefault(r.destination_id, r)

    aggs = (
        await session.scalars(
            select(CrowdAggregate)
            .where(
                CrowdAggregate.window_start >= recent_since, CrowdAggregate.window_start + timedelta(minutes=wm) <= now
            )
            .order_by(CrowdAggregate.destination_id, CrowdAggregate.window_start.desc())
        )
    ).all()
    latest_agg: dict[uuid.UUID, CrowdAggregate] = {}
    for a in aggs:
        latest_agg.setdefault(a.destination_id, a)

    baseline_sizes: dict[uuid.UUID, int] = {}
    if latest_agg:
        rows = (
            await session.execute(
                select(CrowdAggregate.destination_id, func.count())
                .where(
                    CrowdAggregate.destination_id.in_(list(latest_agg)),
                    CrowdAggregate.window_start >= now - timedelta(days=28),
                )
                .group_by(CrowdAggregate.destination_id)
            )
        ).all()
        baseline_sizes = {d: int(c) for d, c in rows}

    # A contributor sample aggregated before a destination was excluded must not be published.
    allowed = set(latest_agg) if s.is_demo else await attribution.contribution_ids(session, latest_agg)

    for dest_id in set(latest_reading) | set(latest_agg):
        values: dict
        r = latest_reading.get(dest_id)
        a = latest_agg.get(dest_id) if dest_id in allowed else None
        if r is not None and _source_level(r) is not None:
            values = dict(
                status="observed",
                level=_source_level(r),
                basis="authorized_source",
                confidence="high",
                estimated_visitors=r.visitor_count,
                sample_size_band=None,
                reason=None,
                source_id=r.source_id,
                as_of=r.observed_at,
                valid_until=r.valid_until,
            )
        elif a is not None and a.level is not None and a.contributor_count is not None:
            as_of = a.window_start + timedelta(minutes=wm)
            values = dict(
                status="estimated",
                level=a.level,
                basis="simulated" if s.is_demo else "rova_contributor_sample",
                confidence=_confidence(a.contributor_count, baseline_sizes.get(dest_id, 0), s.crowd_min_cohort),
                estimated_visitors=None,
                sample_size_band=_band(a.contributor_count),
                reason=None,
                source_id=None,
                as_of=as_of,
                valid_until=as_of + validity,
            )
        else:
            reason = (
                "insufficient_history" if a is not None and a.contributor_count is not None else "insufficient_sample"
            )
            as_of = a.window_start + timedelta(minutes=wm) if a else now
            values = dict(
                status="unavailable",
                level=None,
                basis=None,
                confidence=None,
                estimated_visitors=None,
                sample_size_band=None,
                reason=reason,
                source_id=None,
                as_of=as_of,
                valid_until=as_of + validity,
            )
        await session.execute(
            insert(CrowdCondition)
            .values(destination_id=dest_id, computed_at=now, **values)
            .on_conflict_do_update(index_elements=["destination_id"], set_={**values, "computed_at": now})
        )
        written += 1
    return written


async def purge_observations(session: AsyncSession, now: datetime | None = None) -> int:
    now = now or utcnow()
    cutoff = now - timedelta(hours=get_settings().crowd_observation_retention_hours)
    res = await session.execute(delete(CrowdObservation).where(CrowdObservation.received_at < cutoff))
    # Fixes held for a destination that no longer takes crowd data are not kept for the rest of the window.
    held = set(await session.scalars(select(CrowdObservation.destination_id).distinct()))
    excluded = held - await attribution.contribution_ids(session, held)
    removed = 0
    if excluded:
        gone = await session.execute(delete(CrowdObservation).where(CrowdObservation.destination_id.in_(excluded)))
        removed = gone.rowcount or 0
    return (res.rowcount or 0) + removed


# --- Reads ------------------------------------------------------------------------------------


def unavailable(dest_id: uuid.UUID, reason: str) -> CrowdConditionOut:
    """Built without validation: every value is a constant or a UUID from the database, and lists of up to 500
    destinations create one per destination (batch 3). A test checks it equals the validated model."""
    return CrowdConditionOut.model_construct(
        destination_id=dest_id,
        status="unavailable",
        level=None,
        basis=None,
        estimated_visitors=None,
        confidence=None,
        reason=reason,
        as_of=None,
        valid_until=None,
        source=None,
        relative_busyness=None,
        retrieved_at=None,
        typical=None,
    )


OPERATOR_BASES = ("authorized_source", "simulated")


async def has_operator_reading(session: AsyncSession, dest_id: uuid.UUID) -> bool:
    """A current reading that `conditions_for` ranks above any BestTime data."""
    return (
        await session.scalar(
            select(CrowdCondition.destination_id).where(
                CrowdCondition.destination_id == dest_id,
                CrowdCondition.basis.in_(OPERATOR_BASES),
                CrowdCondition.status.in_(("observed", "estimated")),
                CrowdCondition.valid_until > utcnow(),
            )
        )
        is not None
    )


async def conditions_for(session: AsyncSession, dest_ids: list[uuid.UUID]) -> dict[uuid.UUID, CrowdConditionOut]:
    now = utcnow()
    out = {d: unavailable(d, "no_recent_data") for d in dest_ids}
    if not dest_ids:
        return out
    rows = (await session.scalars(select(CrowdCondition).where(CrowdCondition.destination_id.in_(dest_ids)))).all()
    for c in rows:
        if c.valid_until is None or c.valid_until <= now:
            out[c.destination_id] = unavailable(c.destination_id, "stale")
            continue
        out[c.destination_id] = CrowdConditionOut(
            destination_id=c.destination_id,
            status=c.status,
            level=c.level,
            basis=c.basis,
            estimated_visitors=c.estimated_visitors,
            confidence=c.confidence,
            reason=c.reason,
            as_of=c.as_of,
            valid_until=c.valid_until,
            source="rova",
        )
    # Precedence: operator and demo rows, then BestTime live, then the legacy ROVA contributor sample, then what the
    # cache can say without a current level (closed, typical, why it is missing). Cache only: this function never calls
    # the provider, so lists and map viewports cannot spend credits.
    others = [d for d, c in out.items() if c.status == "unavailable" or c.basis not in OPERATOR_BASES]
    if others:
        from app.domains.crowds.besttime.read import cached_live

        for d, cached in (await cached_live(session, others)).items():
            current = out[d]
            if cached.status == "unavailable":
                if current.status != "unavailable":
                    continue
                if cached.reason == "no_recent_data":
                    cached = cached.model_copy(update={"reason": current.reason})
            out[d] = cached
    return out


# --- Predictions (Plus) ----------------------------------------------------------------------


@dataclass
class TrainResult:
    status: str
    holdout_accuracy: float | None
    baseline_accuracy: float | None
    training_windows: int
    holdout_windows: int


MIN_TRAIN_WEEKS = 6
HOLDOUT_DAYS = 14
MIN_HOLDOUT_WINDOWS = 30
MIN_ACCURACY = 0.6


def _key(t: datetime, tz: ZoneInfo) -> tuple[int, int]:
    lt = t.astimezone(tz)
    return lt.weekday(), lt.hour


def _fit(rows: list[tuple[datetime, str]], tz: ZoneInfo) -> dict[tuple[int, int], Counter]:
    m: dict[tuple[int, int], Counter] = defaultdict(Counter)
    for t, lvl in rows:
        m[_key(t, tz)][lvl] += 1
    return m


async def train_destination(session: AsyncSession, dest_id: uuid.UUID, now: datetime | None = None) -> TrainResult:
    """Seasonal (weekday x hour) modal-level model with a time-based hold-out and a majority baseline."""
    now = now or utcnow()
    dest = await session.get(Destination, dest_id)
    tz = ZoneInfo(dest.timezone) if dest and dest.timezone else ZoneInfo("UTC")
    rows = [
        (t, lvl)
        for t, lvl in (
            await session.execute(
                select(CrowdAggregate.window_start, CrowdAggregate.level)
                .where(
                    CrowdAggregate.destination_id == dest_id,
                    CrowdAggregate.level.is_not(None),
                    CrowdAggregate.window_start >= now - timedelta(weeks=12),
                )
                .order_by(CrowdAggregate.window_start)
            )
        ).all()
    ]
    split = now - timedelta(days=HOLDOUT_DAYS)
    train = [(t, lv) for t, lv in rows if t < split]
    hold = [(t, lv) for t, lv in rows if t >= split]
    span_weeks = (split - train[0][0]).days / 7 if train else 0

    def save(status: str, acc: float | None, base: float | None) -> TrainResult:
        session.add(
            PredictionModel(
                destination_id=dest_id,
                method="weekday_hour_mode_v1",
                status=status,
                training_windows=len(train),
                holdout_windows=len(hold),
                holdout_accuracy=acc,
                baseline_accuracy=base,
            )
        )
        return TrainResult(status, acc, base, len(train), len(hold))

    if span_weeks < MIN_TRAIN_WEEKS or len(hold) < MIN_HOLDOUT_WINDOWS:
        return save("insufficient_data", None, None)
    model = _fit(train, tz)
    majority = Counter(lv for _, lv in train).most_common(1)[0][0]
    scored = [(model[_key(t, tz)].most_common(1)[0][0] if model.get(_key(t, tz)) else majority) == lv for t, lv in hold]
    acc = sum(scored) / len(scored)
    base = sum(1 for _, lv in hold if lv == majority) / len(hold)
    if acc < MIN_ACCURACY or acc <= base:
        return save("failed_validation", acc, base)

    result = save("ready", acc, base)
    await session.flush()
    pm = await session.scalar(
        select(PredictionModel)
        .where(PredictionModel.destination_id == dest_id)
        .order_by(PredictionModel.trained_at.desc(), PredictionModel.id.desc())
        .limit(1)
    )
    assert pm is not None
    full = _fit(rows, tz)
    start = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    for i in range(48):
        ws = start + timedelta(hours=i)
        c = full.get(_key(ws, tz))
        if not c:
            continue
        lvl, n = c.most_common(1)[0]
        share = n / sum(c.values())
        conf = "high" if share >= 0.8 and sum(c.values()) >= 8 else "medium" if share >= 0.6 else "low"
        session.add(
            CrowdPrediction(
                model_id=pm.id, destination_id=dest_id, window_start=ws, window_minutes=60, level=lvl, confidence=conf
            )
        )
    return result


async def latest_model(session: AsyncSession, dest_id: uuid.UUID) -> PredictionModel | None:
    return await session.scalar(
        select(PredictionModel)
        .where(PredictionModel.destination_id == dest_id)
        .order_by(PredictionModel.trained_at.desc())
        .limit(1)
    )


async def prediction_windows(
    session: AsyncSession, model_id: uuid.UUID, start: datetime, end: datetime
) -> list[CrowdPrediction]:
    return list(
        (
            await session.scalars(
                select(CrowdPrediction)
                .where(
                    CrowdPrediction.model_id == model_id,
                    CrowdPrediction.window_start >= start,
                    CrowdPrediction.window_start < end,
                )
                .order_by(CrowdPrediction.window_start)
            )
        ).all()
    )


# --- Alerts ------------------------------------------------------------------------------------

ALERT_MIN_INTERVAL = timedelta(hours=3)


async def evaluate_alerts(session: AsyncSession, now: datetime | None = None) -> int:
    """Create deduplicated, throttled notifications for opted-in alert subscriptions."""
    from app.domains.notifications.service import create_notification
    from app.domains.users.models import UserConsent

    now = now or utcnow()
    # A withdrawn or merged destination sends no alert (its deep link cannot be opened). A reviewed merge moves its
    # subscriptions to the survivor (engagement.service.reassign_destination); one whose level conflicts with the
    # user's survivor subscription stays here, silent.
    visible = (publication.eligible(),) if publication.publication_filter_enabled() else ()
    rows = (
        await session.execute(
            select(CrowdAlertSubscription, CrowdCondition, Destination.name)
            .join(CrowdCondition, CrowdCondition.destination_id == CrowdAlertSubscription.destination_id)
            .join(Destination, Destination.id == CrowdAlertSubscription.destination_id)
            .join(
                UserConsent,
                and_(
                    UserConsent.user_id == CrowdAlertSubscription.user_id,
                    UserConsent.purpose == "crowd_alerts",
                    UserConsent.granted.is_(True),
                ),
            )
            .where(
                CrowdCondition.status.in_(("observed", "estimated")),
                CrowdCondition.valid_until > now,
                CrowdCondition.level == CrowdAlertSubscription.trigger_level,
                or_(Destination.status == "active", Destination.inactive_reason.is_distinct_from("merged")),
                *visible,
            )
        )
    ).all()
    created = 0
    for sub, cond, name in rows:
        if sub.last_notified_at and now - sub.last_notified_at < ALERT_MIN_INTERVAL:
            continue
        if (
            sub.last_notified_level == cond.level
            and sub.last_notified_at
            and cond.as_of
            and cond.as_of <= sub.last_notified_at
        ):
            continue
        busy = cond.level == "high"
        title = f"{name} is busy right now" if busy else f"{name} is quiet right now"
        body = (
            "Crowds are higher than usual. Open ROVA for quieter places nearby."
            if busy
            else "Crowds are lower than usual based on recent ROVA contributor data."
        )
        made = await create_notification(
            session,
            sub.user_id,
            "crowd_alert",
            title,
            body,
            deep_link=f"rova://destinations/{sub.destination_id}",
            data={"destination_id": str(sub.destination_id), "level": cond.level},
            dedupe_key=f"crowd_alert:{sub.id}:{cond.as_of.isoformat() if cond.as_of else now.isoformat()}",
            preference="crowd_alerts",
        )
        sub.last_notified_at, sub.last_notified_level = now, cond.level
        created += int(made)
    return created


def ensure(cond: bool, code: str, msg: str) -> None:
    if not cond:
        raise ApiError(422, code, msg)
