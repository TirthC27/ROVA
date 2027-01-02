"""Batch 3, brief §7.6: BestTime budget enforcement and provider reliability.

Every test uses the fake provider client and synthetic credit values; the root `besttime_network` guard fails a test
on any real BestTime traffic, so no credit is ever consumed."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text, update

from app.core import db, jobs
from app.core.config import get_settings
from app.domains.crowds.besttime import credits, report, service
from app.domains.crowds.besttime.models import (
    BestTimeBudgetAlert,
    BestTimeMapping,
    BestTimeUsage,
    BestTimeVenue,
)
from app.domains.crowds.besttime.types import BestTimeError
from app.domains.discovery.models import Destination
from app.workers import scheduler, tasks  # noqa: F401 - registers the job handlers
from tests.besttime.test_service import GOA, FakeClient, _demand, _dest, fake  # noqa: F401
from tests.conftest import BACKEND, TEST_DB, sign_in

LIMITS = (
    "besttime_forecast_daily_limit",
    "besttime_forecast_monthly_limit",
    "besttime_query_daily_limit",
    "besttime_query_monthly_limit",
    "besttime_total_monthly_limit",
)


def _set(monkeypatch, **values) -> None:  # noqa: ANN001, ANN003
    for k, v in values.items():
        monkeypatch.setattr(get_settings(), k, v)


def _timeout() -> BestTimeError:
    return BestTimeError("timeout", "synthetic timeout", charged=None)


async def _used(session) -> int:  # noqa: ANN001
    return (await credits.budget_state(session))["month"]["total"]["used"]


async def _rows(session) -> int:  # noqa: ANN001
    return await session.scalar(select(func.count()).select_from(BestTimeUsage))


async def _expire_live(session) -> None:  # noqa: ANN001
    await session.execute(update(BestTimeVenue).values(live_valid_until=datetime.now(UTC) - timedelta(seconds=1)))
    await session.commit()


async def _ensure(session, did, **kw):  # noqa: ANN001, ANN003, ANN202
    dest = await session.get(Destination, did)
    return await service.ensure_fresh(session, dest, service.Demand(trigger="destination_view", want_live=True, **kw))


async def test_zero_budget_makes_no_paid_call(client, session, fake, monkeypatch):  # noqa: ANN001, F811
    _set(monkeypatch, **dict.fromkeys(LIMITS, 0))
    did = await _dest(session)
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "unavailable" and item["reason"] == "budget_limited" and item["level"] is None
    assert fake.calls == [] and await _rows(session) == 0


@pytest.mark.parametrize("missing", ["besttime_forecast_daily_limit", "besttime_total_monthly_limit"])
async def test_unconfigured_budget_disables_paid_calls_but_serves_cache(client, session, fake, monkeypatch, missing):  # noqa: ANN001, F811
    cached = await _dest(session)
    await _demand(client, cached)
    calls = list(fake.calls)
    _set(monkeypatch, **{missing: None})
    assert credits.paid_calls_allowed() == "budget_not_configured"
    new = await _dest(session, "New Fort", 15.9, 73.9)
    item = (await _demand(client, new))["items"][0]
    assert item["status"] == "unavailable" and item["reason"] == "provider_disabled"
    assert (await _demand(client, cached))["items"][0]["status"] == "estimated"
    with pytest.raises(credits.BudgetExceeded, match="budget_not_configured"):
        await credits.reserve(session, "live", trigger="test")
    assert fake.calls == calls
    state = await credits.budget_state(session)
    assert state["configured"] is False
    scope = "day" if "daily" in missing else "month"
    bucket = "total" if "total" in missing else "forecast"
    assert state[scope][bucket]["limit"] is None


async def test_exhausted_daily_budget(client, session, fake, monkeypatch):  # noqa: ANN001, F811
    _set(monkeypatch, besttime_forecast_daily_limit=3)  # forecast (2) + live (1)
    await _demand(client, await _dest(session))
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)
    item = (await _demand(client, await _dest(session, "B Fort", 15.9, 73.9)))["items"][0]
    assert item["reason"] == "budget_limited"
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1) and await _used(session) == 3


async def test_exhausted_monthly_budget(session, fake, monkeypatch):  # noqa: ANN001, F811
    """Credits spent earlier in the month block today's call although the daily limit is free."""
    _set(monkeypatch, besttime_forecast_monthly_limit=2)
    db.set_clock(lambda: datetime(2026, 5, 3, 12, tzinfo=UTC))
    await credits.reserve(session, "forecast_new", trigger="test")
    db.set_clock(lambda: datetime(2026, 5, 20, 12, tzinfo=UTC))
    out = await _ensure(session, await _dest(session))
    assert out.live_reason == "budget_limited" and fake.calls == []


async def test_concurrency_near_exhaustion_never_overspends(session, fake, monkeypatch):  # noqa: ANN001, F811
    _set(monkeypatch, besttime_forecast_daily_limit=5, besttime_global_max_in_flight=64)
    for _ in range(4):
        await credits.reserve(session, "live", trigger="test")

    async def one() -> bool:
        async with db.get_sessionmaker()() as s:
            try:
                await credits.reserve(s, "live", trigger="test")
            except credits.BudgetExceeded:
                return False
            return True

    assert sum(await asyncio.gather(*[one() for _ in range(20)])) == 1
    assert await _used(session) == 5


# One OS process per worker: only PostgreSQL coordinates them.
_WORKER = """
import asyncio
from app.core.db import dispose_engine, get_sessionmaker
from app.domains.crowds.besttime import credits

async def main():
    won = 0
    for _ in range(6):
        async with get_sessionmaker()() as s:
            try:
                await credits.reserve(s, "live", trigger="test")
                won += 1
            except credits.BudgetExceeded:
                pass
    await dispose_engine()
    print(won)

asyncio.run(main())
"""


async def test_separate_processes_cannot_overspend(session):  # noqa: ANN001
    env = {
        **os.environ,
        "ROVA_DATABASE_URL": TEST_DB,
        "ROVA_BESTTIME_GLOBAL_MAX_IN_FLIGHT": "64",
        "ROVA_BESTTIME_FORECAST_DAILY_LIMIT": "7",
        "ROVA_BESTTIME_FORECAST_MONTHLY_LIMIT": "100",
        "ROVA_BESTTIME_TOTAL_MONTHLY_LIMIT": "100",
    }
    procs = [
        await asyncio.create_subprocess_exec(
            sys.executable, "-c", _WORKER, cwd=BACKEND, env=env, stdout=asyncio.subprocess.PIPE
        )
        for _ in range(3)
    ]
    outputs = await asyncio.gather(*[p.communicate() for p in procs])
    assert [p.returncode for p in procs] == [0, 0, 0]
    assert sum(int(out.split()[-1]) for out, _ in outputs) == 7
    assert await _rows(session) == 7


class _NotShared(dict):
    """Replaces the in-process single-flight futures, so every request behaves like its own worker process."""

    def get(self, key, default=None):  # noqa: ANN001, ANN201
        return default

    def __setitem__(self, key, value) -> None:  # noqa: ANN001
        pass

    def pop(self, key, default=None):  # noqa: ANN001, ANN201
        return default


async def test_multiple_workers_same_destination_pay_once(session, fake, monkeypatch):  # noqa: ANN001, F811
    monkeypatch.setattr(service, "_local", _NotShared())
    fake.delay = 0.4
    did = await _dest(session)

    async def worker() -> None:
        async with db.get_sessionmaker()() as s:
            await _ensure(s, did)

    await asyncio.gather(*[worker() for _ in range(4)])
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)
    assert await _used(session) == 3


async def test_provider_timeout_is_counted_conservatively(session, fake):  # noqa: ANN001, F811
    fake.forecast = _timeout()
    out = await _ensure(session, await _dest(session))
    assert out.failed and out.live_reason == "provider_outage"
    row = (await session.scalars(select(BestTimeUsage))).one()
    assert (row.status, row.charged_credits) == ("unknown", 2) and await _used(session) == 2
    assert fake.count("forecast_new") == 1


async def test_verified_free_failure_is_not_charged_or_retried(session, fake):  # noqa: ANN001, F811
    fake.forecast = BestTimeError("rate_limited", "synthetic 429", http_status=429, charged=False)
    did = await _dest(session)
    await _ensure(session, did)
    await _ensure(session, did)  # temporary cooldown
    assert await _used(session) == 0 and fake.count("forecast_new") == 1


async def test_failed_refresh_job_does_not_retry_spend(session, fake, monkeypatch):  # noqa: ANN001, F811
    """The provider answered (paid) but storing it failed: the job retries and must not pay again."""
    did = await _dest(session)
    await _ensure(session, did)
    await _expire_live(session)
    _set(
        monkeypatch,
        besttime_proactive_live_enabled=True,
        besttime_hot_venue_requests_7d=1,
        besttime_proactive_hours_per_day=24,
    )

    async def broken(*_a, **_k):  # noqa: ANN002, ANN003, ANN202
        raise RuntimeError("synthetic write failure")

    monkeypatch.setattr(service, "_save_live", broken)
    await jobs.enqueue(session, "besttime_proactive_live", max_attempts=3)
    await session.commit()
    for _ in range(3):
        await session.execute(text("update jobs set run_at = now() - interval '1 second' where status = 'queued'"))
        await session.commit()
        await jobs.run_one("test-worker", ["besttime_proactive_live"])
    assert fake.count("live") == 2  # the first demand, then one job attempt
    assert await _used(session) == 4  # 2 + 1, plus 1 reserved for the unrecorded call


async def test_repeated_requests_reuse_cache(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    for _ in range(5):
        await _demand(client, did)
    r = await client.get("/api/v1/crowds/typical-week", params={"destination_id": str(did), "fetch": "demand"})
    assert r.json()["status"] == "available"
    assert (fake.count("forecast_new"), fake.count("live"), fake.count("forecast_refresh")) == (1, 1, 0)


async def test_restart_keeps_consumption(session, fake, monkeypatch):  # noqa: ANN001, F811
    _set(monkeypatch, besttime_forecast_daily_limit=3)
    await _ensure(session, await _dest(session))
    service.reset_state()
    await db.dispose_engine()
    async with db.get_sessionmaker()() as s:
        assert await _used(s) == 3
        out = await _ensure(s, await _dest(s, "B Fort", 15.9, 73.9))
    assert out.live_reason == "budget_limited" and len(fake.calls) == 2


async def test_rollover_uses_configured_timezone(session, fake, monkeypatch):  # noqa: ANN001, F811
    """Asia/Kolkata midnight is 18:30 UTC, both for the day and (on 31 May) for the month."""
    _set(monkeypatch, besttime_budget_timezone="Asia/Kolkata", besttime_forecast_daily_limit=1)
    _set(monkeypatch, besttime_forecast_monthly_limit=2)

    async def live_at(*when: int) -> None:
        db.set_clock(lambda: datetime(2026, *when, tzinfo=UTC))
        await credits.reserve(session, "live", trigger="test")

    await live_at(5, 30, 18, 29)  # 30 May local
    await live_at(5, 30, 18, 31)  # 31 May local: a new day although the UTC date is unchanged
    with pytest.raises(credits.BudgetExceeded, match="day.forecast"):
        await live_at(5, 31, 0, 5)  # a new UTC date, still 31 May local
    with pytest.raises(credits.BudgetExceeded, match="month.forecast"):
        _set(monkeypatch, besttime_forecast_daily_limit=5)
        await live_at(5, 31, 18, 29)
    await live_at(5, 31, 18, 31)  # 1 June local
    periods = set((await session.scalars(select(BestTimeBudgetAlert.period))).all())
    assert {"day:2026-05-31", "month:2026-05", "month:2026-06"} <= periods


async def test_emergency_suspension(client, session, fake, monkeypatch):  # noqa: ANN001, F811
    did = await _dest(session)
    await _demand(client, did)
    await _expire_live(session)
    calls = list(fake.calls)
    _set(monkeypatch, besttime_paid_calls_suspended=True)
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "unavailable" and item["reason"] == "provider_disabled"
    for op in credits.COSTS:
        with pytest.raises(credits.BudgetExceeded, match="suspended"):
            await credits.reserve(session, op, trigger="test")
    assert fake.calls == calls and await _used(session) == 3
    assert (await credits.budget_state(session))["suspended"] is True
    _set(monkeypatch, besttime_paid_calls_suspended=False)
    await _demand(client, did)
    assert fake.count("live") == 2


async def test_valid_cached_data_served_when_exhausted(client, session, fake, monkeypatch):  # noqa: ANN001, F811
    did = await _dest(session)
    await _demand(client, did)
    _set(monkeypatch, **dict.fromkeys(LIMITS, 0))
    body = await _demand(client, did)
    assert body["items"][0]["status"] == "estimated" and body["items"][0]["basis"] == "provider_live"
    r = await client.get("/api/v1/crowds/typical-week", params={"destination_id": str(did), "fetch": "demand"})
    assert r.json()["status"] == "available"
    assert (await client.get(f"/api/v1/destinations/{did}")).status_code == 200
    assert len(fake.calls) == 2


async def test_expired_observation_never_live(client, session, fake, monkeypatch):  # noqa: ANN001, F811
    did = await _dest(session)
    await _demand(client, did)
    await _expire_live(session)
    _set(monkeypatch, **dict.fromkeys(LIMITS, 0))
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "unavailable" and item["level"] is None and item["basis"] is None
    assert item["reason"] == "budget_limited" and len(fake.calls) == 2


async def test_provider_unavailable_opens_circuit(session, fake, monkeypatch):  # noqa: ANN001, F811
    _set(monkeypatch, besttime_circuit_failure_threshold=2)
    fake.forecast = BestTimeError("server", "synthetic 503", http_status=503, charged=False)
    reasons = []
    for i in range(4):
        did = await _dest(session, f"Fort {i}", 15.0 + i * 0.1, 73.0)
        reasons.append((await _ensure(session, did)).live_reason)
    assert reasons == ["provider_outage"] * 4
    assert fake.count("forecast_new") == 2 and await _used(session) == 0


async def test_unknown_charging_outcome_holds_venue(session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    await _ensure(session, did)
    await _expire_live(session)
    fake.live_mode = _timeout()
    await _ensure(session, did)
    # After the temporary cooldown the unresolved charge still holds the venue.
    later = datetime.now(UTC) + timedelta(hours=2)
    db.set_clock(lambda: later)
    service.reset_state()
    fake.live_mode = "ok"
    out = await _ensure(session, did)
    assert out.live_reason == "provider_outage" and fake.count("live") == 2
    assert (await credits.held_summary(session))["credits_at_stake"] == 1


async def test_multiple_users_same_destination_single_call(client, session, fake):  # noqa: ANN001, F811
    fake.delay = 0.3
    did = await _dest(session)
    users = [await sign_in(client, f"user-{i}") for i in range(5)]
    results = await asyncio.gather(*[_demand(client, did, headers=u["headers"]) for u in users])
    assert all(r["items"][0]["status"] == "estimated" for r in results)
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)


async def test_configured_costs_and_separate_pools(session, fake, monkeypatch):  # noqa: ANN001, F811
    _set(
        monkeypatch,
        besttime_cost_forecast_new=7,
        besttime_cost_live=4,
        besttime_cost_query_week=3,
        besttime_cost_forecast_unsuccessful=0,
        besttime_forecast_daily_limit=11,
        besttime_query_daily_limit=3,
        besttime_budget_warning_thresholds=[10],
        besttime_subscription_price_minor=12345,
        besttime_subscription_currency="USD",
    )
    await _ensure(session, await _dest(session))
    assert await _used(session) == 11  # two requests, eleven credits
    await credits.reserve(session, "query_week", trigger="test")  # its own pool
    with pytest.raises(credits.BudgetExceeded, match="day.query"):
        await credits.reserve(session, "query_week", trigger="test")
    with pytest.raises(credits.BudgetExceeded, match="day.forecast"):
        await credits.reserve(session, "live", trigger="test")
    fake.forecast = "unavailable"
    _set(monkeypatch, besttime_forecast_daily_limit=30)
    await _ensure(session, await _dest(session, "B Fort", 15.9, 73.9))
    state = await credits.budget_state(session)
    assert state["day"]["forecast"]["used"] == 11 and state["day"]["query"]["used"] == 3
    usage = await report.usage_report(session)
    assert usage["configuration"]["credits_reserved_per_call"]["live"] == {"bucket": "forecast", "credits": 4}
    assert usage["subscription"] == {"price_minor": 12345, "currency": "USD"}
    assert {a["threshold"] for a in usage["alerts"]} == {10}


async def test_duplicate_refresh_jobs_suppressed(session):  # noqa: ANN001
    now = datetime(2026, 5, 3, 12, 1, tzinfo=UTC)

    async def tick() -> None:
        async with db.get_sessionmaker()() as s:
            await scheduler.schedule_due(s, now)
            await s.commit()

    await asyncio.gather(tick(), tick(), tick())
    n = await session.scalar(text("select count(*) from jobs where kind = 'besttime_proactive_live'"))
    assert n == 1


@pytest.mark.parametrize("switch", [{"besttime_paid_calls_suspended": True}, dict.fromkeys(LIMITS)])
async def test_screen_open_cannot_bypass_disabled_budget(client, session, fake, monkeypatch, switch):  # noqa: ANN001, F811
    """Lists, search, detail, prefetch, demand screens and the proactive job: none pays while disabled."""
    _set(
        monkeypatch,
        besttime_proactive_live_enabled=True,
        besttime_hot_venue_requests_7d=1,
        besttime_proactive_hours_per_day=24,
    )
    did = await _dest(session)
    await _demand(client, did)
    await _expire_live(session)
    assert await service.proactive_candidates(session)
    calls = list(fake.calls)
    _set(monkeypatch, **switch)
    other = await _dest(session, "Other Fort", GOA[0] + 0.01, GOA[1])
    point = {"lat": GOA[0], "lon": GOA[1]}
    for path, params in (
        ("/api/v1/explore", point),
        ("/api/v1/search", {"q": "Fort"}),
        (f"/api/v1/destinations/{other}", {}),
        ("/api/v1/crowds/conditions", {"destination_id": str(did)}),
        ("/api/v1/crowds/conditions", {"destination_id": str(other), "fetch": "demand"}),
        ("/api/v1/crowds/typical-week", {"destination_id": str(other), "fetch": "demand"}),
        ("/api/v1/quiet-nearby", {"destination_id": str(other), "fetch": "demand"}),
    ):
        r = await client.get(path, params=params)
        assert r.status_code == 200, f"{path}: {r.text}"
    assert await service.proactive_candidates(session) == []
    await tasks.besttime_proactive_live(session, {})
    assert fake.calls == calls
    mapping = await session.get(BestTimeMapping, other)
    assert mapping is None or mapping.state == "unmapped"  # never shown as checked or quiet
