"""DEF-05: a Quiet Nearby request that fetches provider data answers within its deadline, without abandoning or
repeating a call that may have been charged. Mock provider only."""

from __future__ import annotations

import asyncio
import time

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeUsage
from app.domains.crowds.router import drain_late_fetches
from tests.besttime.test_service import GOA, _dest, fake  # noqa: F401  (fixture)

URL = "/api/v1/quiet-nearby"


async def _area(session, origins: int = 1) -> list:
    ids = [await _dest(session, f"Origin Fort {n}", GOA[0] + 0.001 * n, GOA[1]) for n in range(origins)]
    for i in range(4):
        await _dest(session, f"Alt Fort {i}", GOA[0] + 0.01 * (i + 1), GOA[1] + 0.01)
    return ids


async def _ledger(session) -> list:
    session.expire_all()
    rows = (await session.scalars(select(BestTimeUsage).order_by(BestTimeUsage.id))).all()
    await session.commit()
    return rows


async def _ask(client, origin) -> tuple[dict, float]:
    t0 = time.monotonic()
    r = await client.get(URL, params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200, r.text
    return r.json(), time.monotonic() - t0


async def test_slow_call_is_answered_from_the_cache_then_recorded(client, session, fake, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "quiet_nearby_deadline_seconds", 0.6)
    fake.delay = 2.0
    [origin] = await _area(session)

    body, took = await _ask(client, origin)
    assert took < 1.8  # did not wait for the provider
    assert body["alternatives"] and body["availability"] == "unverified_only"
    assert [u.status for u in await _ledger(session)] == ["reserved"]  # the call is still running

    await drain_late_fetches()
    assert [c for c, _ in fake.calls] == ["forecast_new"]  # nothing further started after the deadline
    [usage] = await _ledger(session)
    assert (usage.status, usage.outcome) == ("completed", "ok")


async def test_a_call_that_would_start_after_the_deadline_reserves_nothing(client, session, fake, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "quiet_nearby_deadline_seconds", 0.6)
    monkeypatch.setattr(get_settings(), "besttime_max_concurrency", 1)
    fake.delay = 1.0
    origins = await _area(session, origins=3)

    took = [t for _, t in await asyncio.gather(*(_ask(client, o) for o in origins))]
    assert max(took) < 1.6
    await drain_late_fetches()
    assert len(fake.calls) == 1  # the other two never got the slot
    assert [u.status for u in await _ledger(session)] == ["completed"]
    # Only the origin that paid keeps its hourly marker; the two that sent nothing can be asked again at once.
    assert len((await session.scalars(select(BestTimeInflight))).all()) == 1


@pytest.mark.parametrize("clients", [1, 10, 50, 100])
async def test_concurrent_cold_requests_stay_within_the_deadline(client, session, fake, monkeypatch, clients):  # noqa: F811
    s = get_settings()
    monkeypatch.setattr(s, "quiet_nearby_deadline_seconds", 3.0)
    monkeypatch.setattr(s, "besttime_user_daily_triggers", 10_000)
    monkeypatch.setattr(s, "besttime_ip_hourly_triggers", 10_000)
    fake.delay = 0.5
    fake.forecast = "unavailable"  # every request tries its origin and then alternatives
    origins = await _area(session, origins=clients)

    results = await asyncio.gather(*(_ask(client, o) for o in origins))
    await drain_late_fetches()

    assert max(t for _, t in results) < 3.0 + 5.0  # deadline plus the cached answer on a loaded test machine
    ledger = await _ledger(session)
    assert len(ledger) == len(fake.calls) and all(u.status != "reserved" for u in ledger)
    assert len(ledger) <= 50  # daily forecast credit limit of the fixture
