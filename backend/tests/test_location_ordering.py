"""FIX C: an older location observation never replaces a newer accepted one, on either ingestion route.

Every destination, position and contributor here is synthetic. Real PostGIS."""

# ruff: noqa: F811  (pytest fixtures imported from test_presence)

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds import engine
from tests import factories as f
from tests.conftest import authorize_location, sign_in
from tests.test_geofences import LAT, LON, venue
from tests.test_presence import (  # noqa: F401
    URL,
    adult,
    clock,
    counts,
    event,
    post,
    put_auth,
    rows,
    version_of,
    withdraw_and_grant,
)

OBSERVATIONS = "/api/v1/crowds/observations"

# --- Venue presence ------------------------------------------------------------------------------------------


async def two_venues(client, session, sub: str):
    a = await venue(session, "A")
    b = await venue(session, "B", lat=LAT + 0.01)
    return a, await version_of(session, a), b, await version_of(session, b), await adult(client, sub)


async def held_at(session) -> list[uuid.UUID]:
    return [r[0] for r in await rows(session)]


async def test_presence_delayed_and_duplicate_events_keep_the_newer_record(client, session, clock):
    a, va, b, vb, u = await two_venues(client, session, "fc-delayed")
    first = event(a, va, clock.window(900))
    assert (await post(client, u, first))["status"] == "accepted"
    assert (await post(client, u, event(b, vb, clock.window())))["status"] == "accepted"
    newer = await rows(session)

    assert (await post(client, u, event(a, va, clock.window(600))))["status"] == "superseded"  # delayed in transit
    assert (await post(client, u, first))["status"] == "duplicate"  # redelivery of an accepted event
    assert await rows(session) == newer


async def test_presence_concurrent_updates_end_at_the_newest_observation(client, session, clock):
    a, va, b, vb, u = await two_venues(client, session, "fc-concurrent")
    events = [event(a, va, clock.window(1500)), event(a, va, clock.window(900)), event(b, vb, clock.window())]
    events += [event(a, va, clock.window(600)), event(a, va, clock.window(300))]
    await asyncio.gather(*(post(client, u, e) for e in events))
    assert await held_at(session) == [b]


@pytest.mark.parametrize("ahead", [False, True], ids=["past-window", "window-ahead-of-server-clock"])
async def test_presence_equal_timestamps_keep_the_accepted_record(client, session, clock, ahead):
    a, va, b, vb, u = await two_venues(client, session, "fc-equal")
    if ahead:  # 60 s before the window: accepted within the tolerance, `confirmed_at` capped at the receipt time
        clock.advance(210)
        window = (clock.now + timedelta(seconds=60)).isoformat()
    else:
        window = clock.window(600)
    assert (await post(client, u, event(a, va, window)))["status"] == "accepted"
    accepted = await rows(session)
    clock.advance(30)  # arrives later, observed at the same time
    assert (await post(client, u, event(b, vb, window)))["status"] == "superseded"
    assert await rows(session) == accepted


async def test_presence_newer_window_replaces_a_capped_record(client, session, clock):
    a, va, b, vb, u = await two_venues(client, session, "fc-next")
    clock.advance(210)
    window = clock.now + timedelta(seconds=60)
    assert (await post(client, u, event(a, va, window.isoformat())))["status"] == "accepted"
    clock.advance(360)
    later = (window + timedelta(seconds=300)).isoformat()
    assert (await post(client, u, event(b, vb, later)))["status"] == "accepted"
    assert await held_at(session) == [b]


async def test_presence_future_timestamp_is_refused_and_replaces_nothing(client, session, clock):
    a, va, b, vb, u = await two_venues(client, session, "fc-future")
    await post(client, u, event(a, va, clock.window()))
    accepted = await rows(session)
    future = event(b, vb, (datetime.fromisoformat(clock.window()) + timedelta(hours=1)).isoformat())
    r = await client.post(URL, json=future, headers=u["headers"])
    assert (r.status_code, r.json()["code"]) == (422, "observation_time_invalid")
    assert await rows(session) == accepted and await counts(session) == (1, 1)


async def test_presence_withdrawal_and_regrant(client, session, clock):
    a, va, b, vb, u = await two_venues(client, session, "fc-consent")
    queued = event(a, va, clock.window(), consent_generation=1)
    await post(client, u, event(b, vb, clock.window(), consent_generation=1))
    await put_auth(client, u, granted=False)
    r = await client.post(URL, json=queued, headers=u["headers"])
    assert r.status_code == 403 and await counts(session) == (0, 0)

    generation = (await put_auth(client, u, granted=True, age_18_or_over=True))["consent_generation"]
    current = event(a, va, clock.window(600), consent_generation=generation)
    assert (await post(client, u, current))["status"] == "accepted"
    assert (await post(client, u, queued))["status"] == "stale"  # later window, withdrawn authorization
    assert await held_at(session) == [a]


# --- Coordinate observations (legacy route) ------------------------------------------------------------------


@pytest.fixture
def window_clock(monkeypatch) -> datetime:
    """Five minutes into a window, so every fix of the last five minutes falls in it."""
    now = engine.window_floor(datetime.now(UTC), get_settings().crowd_window_minutes) + timedelta(minutes=5)
    monkeypatch.setattr(engine, "utcnow", lambda: now)
    return now


def fix(north: float, at: datetime) -> dict:
    return {"lat": LAT + north, "lon": LON, "accuracy_m": 10, "observed_at": at.isoformat()}


async def send(client, u: dict, *fixes: dict) -> tuple[int, int]:
    r = await client.post(OBSERVATIONS, json={"observations": list(fixes)}, headers=u["headers"])
    assert r.status_code == 200, r.text
    return r.json()["accepted"], r.json()["discarded"]


async def walker(client, session, sub: str):
    a = await f.destination(session, "Stop A", LAT, LON)
    b = await f.destination(session, "Stop B", LAT + 0.01, LON)
    u = await sign_in(client, sub)
    await authorize_location(client, u)
    return a, b, u


async def observed(session) -> list[uuid.UUID]:
    await session.rollback()
    return [r[0] for r in await f.raw(session, "select destination_id from sensitive.crowd_observations")]


async def test_fix_delivered_in_a_later_batch_does_not_replace_a_newer_one(client, session, window_clock):
    a, b, u = await walker(client, session, "fc-late")
    at = window_clock - timedelta(minutes=1)
    assert await send(client, u, fix(0.01, at)) == (1, 0)
    assert await send(client, u, fix(0, at - timedelta(minutes=2))) == (0, 1)
    assert await observed(session) == [b]


async def test_duplicate_fixes_count_once_and_advance_the_time_at_that_place(client, session, window_clock):
    a, b, u = await walker(client, session, "fc-dup")
    first, between, last = (window_clock - timedelta(minutes=m) for m in (4, 3, 2))
    assert await send(client, u, fix(0, first)) == (1, 0)
    assert await send(client, u, fix(0, first)) == (0, 1)
    assert await send(client, u, fix(0, last)) == (0, 1)  # still at A
    assert await send(client, u, fix(0, first)) == (0, 1)  # a redelivery never moves the time back
    assert await send(client, u, fix(0.01, between)) == (0, 1)  # delayed: the contributor was at A after this
    assert await observed(session) == [a]


async def test_equal_fix_times_keep_the_accepted_place(client, session, window_clock):
    a, b, u = await walker(client, session, "fc-tie")
    at = window_clock - timedelta(minutes=1)
    assert await send(client, u, fix(0, at)) == (1, 0)
    assert await send(client, u, fix(0.01, at)) == (0, 1)
    assert await observed(session) == [a]


async def test_concurrent_fixes_end_at_the_newest(client, session, window_clock):
    a, b, u = await walker(client, session, "fc-parallel")
    older = [fix(0, window_clock - timedelta(seconds=s)) for s in (240, 200, 160, 120)]
    newest = fix(0.01, window_clock - timedelta(seconds=30))
    await asyncio.gather(*(send(client, u, x) for x in [*older[:2], newest, *older[2:]]))
    assert await observed(session) == [b]


async def test_future_fix_is_discarded_and_replaces_nothing(client, session, window_clock):
    a, b, u = await walker(client, session, "fc-ahead")
    assert await send(client, u, fix(0, window_clock)) == (1, 0)
    assert await send(client, u, fix(0.01, window_clock + timedelta(minutes=2))) == (0, 1)
    assert await observed(session) == [a]
    # Nor does it block a later real fix.
    assert await send(client, u, fix(0.01, window_clock + timedelta(seconds=30))) == (1, 0)
    assert await observed(session) == [b]


async def test_fixes_made_before_a_regrant_never_count(client, session):
    a, b, u = await walker(client, session, "fc-regrant")
    before = fix(0, utcnow())
    assert await send(client, u, before) == (1, 0)
    await put_auth(client, u, granted=False)
    assert await observed(session) == []
    while_withdrawn = fix(0.01, utcnow())
    r = await client.post(OBSERVATIONS, json={"observations": [while_withdrawn]}, headers=u["headers"])
    assert r.status_code == 403

    await authorize_location(client, u)
    assert await send(client, u, before, while_withdrawn) == (0, 2)
    assert await observed(session) == []
    queued = fix(0, utcnow())
    await authorize_location(client, u)  # a repeated grant keeps the offline queue valid
    assert await send(client, u, queued) == (1, 0)
    assert await observed(session) == [a]
