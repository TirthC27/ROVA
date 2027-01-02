"""DEF-02: only a signed-in caller can cause a paid provider request, within a per-account allowance."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update

from app.core.config import Settings, get_settings
from app.domains.crowds.besttime import service
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeMapping, BestTimeUsage
from app.domains.crowds.besttime.types import BestTimeError
from tests.besttime.test_service import GOA, PerVenueClient, _demand, _dest, fake  # noqa: F401  (fixture)
from tests.conftest import sign_in

CONDITIONS = "/api/v1/crowds/conditions"
WEEK = "/api/v1/crowds/typical-week"
QN = "/api/v1/quiet-nearby"
NAMES = ("Aguada", "Chapora", "Corjuem", "Cabo Rama", "Reis Magos", "Terekhol", "Nanus", "Alorna")


class OwnVenueClient(PerVenueClient):
    """PerVenueClient sets the venue before it yields, so concurrent calls would read each other's name."""

    async def forecast_new(self, q):  # noqa: ANN001, ANN201
        self.calls.append(("forecast_new", q.name))
        await asyncio.sleep(0.01)
        self.venue_override = {"name": q.name, "venue_id": f"ven_{q.name}"}
        return self._week()


async def _count(session, model) -> int:  # noqa: ANN001
    await session.rollback()
    return await session.scalar(select(func.count()).select_from(model))


async def test_anonymous_demand_is_cache_only(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)  # the name the fake provider matches
    auth = client.headers.pop("Authorization")
    calls = [(CONDITIONS, {}), (WEEK, {}), (QN, {})]
    for path, extra in calls * 2:
        r = await client.get(path, params={"destination_id": str(did), "fetch": "demand", **extra})
        assert r.status_code == 200, r.text
    assert fake.calls == []
    for model in (BestTimeUsage, BestTimeMapping, BestTimeInflight):
        assert await _count(session, model) == 0  # nothing claimed that could block a signed-in caller
    await _demand(client, did, headers={"Authorization": auth})
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)
    cached = (await client.get(CONDITIONS, params={"destination_id": str(did), "fetch": "demand"})).json()
    assert cached["items"][0]["status"] == "estimated" and len(fake.calls) == 2  # anonymous still reads the cache


async def test_invalid_token_is_rejected_and_spends_nothing(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session, "Token Fort")
    r = await client.get(
        CONDITIONS,
        params={"destination_id": str(did), "fetch": "demand"},
        headers={"Authorization": "Bearer not-a-token"},
    )
    assert r.status_code == 401 and fake.calls == []


async def test_one_account_cannot_exhaust_the_shared_daily_budget(client, session, monkeypatch, fake):  # noqa: ANN001, F811
    s = get_settings()
    default = Settings.model_fields["besttime_user_daily_triggers"].default
    monkeypatch.setattr(s, "besttime_user_daily_triggers", default)
    monkeypatch.setattr(s, "rate_limit_enabled", True)
    provider = OwnVenueClient(delay=0.01)
    service.set_client(provider)
    ids = [await _dest(session, f"{n} Fort", GOA[0] + 0.0003 * i, GOA[1]) for i, n in enumerate(NAMES)]
    results = await asyncio.gather(*(_demand(client, d) for d in ids))
    assert len(provider.calls) == default
    assert any(r["items"][0]["reason"] == "request_limited" for r in results)
    reserved = await session.scalar(select(func.sum(BestTimeUsage.reserved_credits)))
    assert reserved <= s.besttime_forecast_daily_limit / 2
    # Another account still has its own allowance.
    other = (await sign_in(client, "second-account"))["headers"]
    before = len(provider.calls)
    limited = next(d for d, r in zip(ids, results, strict=True) if r["items"][0]["reason"] == "request_limited")
    await _demand(client, limited, headers=other)
    assert len(provider.calls) > before


async def test_quiet_nearby_and_retries_cannot_bypass_the_account_limit(client, session, monkeypatch, fake):  # noqa: ANN001, F811
    s = get_settings()
    default = Settings.model_fields["besttime_user_daily_triggers"].default
    monkeypatch.setattr(s, "besttime_user_daily_triggers", default)
    monkeypatch.setattr(s, "rate_limit_enabled", True)
    monkeypatch.setattr(s, "besttime_circuit_failure_threshold", 100)  # the account limit must be what stops calls

    async def cluster(n: int) -> uuid.UUID:
        lat = GOA[0] + n  # far apart, so clusters are not each other's alternatives
        origin = await _dest(session, f"Origin {n}", lat, GOA[1])
        for i in range(4):
            await _dest(session, f"Alt {n}-{i}", lat + 0.01 * (i + 1), GOA[1])
        return origin

    async def quiet(origin: uuid.UUID) -> None:
        r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
        assert r.status_code == 200, r.text

    async def retry(did: uuid.UUID) -> dict:
        await session.execute(update(BestTimeMapping).values(retry_after=datetime.now(UTC) - timedelta(seconds=1)))
        await session.commit()
        return (await _demand(client, did))["items"][0]

    cached = await _dest(session)  # the name the fake provider matches
    await _demand(client, cached)
    assert len(fake.calls) == 2

    fake.forecast = "unavailable"
    await quiet(await cluster(1))
    enriched = len(fake.calls) - 2
    assert enriched == 4  # the origin and three alternatives, each counted

    fake.forecast = BestTimeError("server", "boom", http_status=503, charged=False)
    failing = await _dest(session, "Failing Fort", GOA[0] - 1, GOA[1])
    items = [await retry(failing) for _ in range(default)]
    assert len(fake.calls) == default
    assert items[-1]["reason"] == "request_limited"

    reserved = await _count(session, BestTimeUsage)
    fake.forecast = "ok"
    await quiet(await cluster(2))
    await retry(failing)
    assert len(fake.calls) == default and await _count(session, BestTimeUsage) == reserved
    assert (await _demand(client, cached))["items"][0]["status"] == "estimated"
    await quiet(cached)
    anonymous = {"Authorization": ""}
    assert (await _demand(client, cached, headers=anonymous))["items"][0]["status"] == "estimated"
    assert len(fake.calls) == default


async def test_account_allowance_survives_restart_and_other_workers(client, session, monkeypatch, fake):  # noqa: ANN001, F811
    """DEF-02: the per-account trigger allowance is counted in PostgreSQL, not per process."""
    from app.core import ratelimit
    from app.core.models import TriggerCounter

    s = get_settings()
    monkeypatch.setattr(s, "besttime_user_daily_triggers", 2)
    monkeypatch.setattr(s, "rate_limit_enabled", True)
    provider = OwnVenueClient(delay=0.01)
    service.set_client(provider)
    ids = [await _dest(session, f"{n} Fort", GOA[0] + 0.0003 * i, GOA[1]) for i, n in enumerate(NAMES[:4])]
    for d in ids[:2]:
        await _demand(client, d)
    paid = len(provider.calls)
    assert paid > 0
    ratelimit.reset_memory_store()  # a restart, or the next request landing on another worker
    service.reset_state()
    service.set_client(provider)
    item = (await _demand(client, ids[2]))["items"][0]
    assert item["reason"] == "request_limited" and len(provider.calls) == paid
    await session.rollback()
    rows = (await session.scalars(select(TriggerCounter))).all()
    assert rows and all(len(r.subject_hash) == 32 for r in rows)  # keyed hashes only, no raw ids or addresses


async def test_uncountable_trigger_is_not_paid_for(client, session, monkeypatch, fake):  # noqa: ANN001, F811
    """Fail closed: if the counter cannot be written, no provider call is made."""
    from tests.besttime.test_ledger_recovery import db_fault

    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    did = await _dest(session)
    async with db_fault(session, "trigger_counters", "insert"):
        item = (await _demand(client, did))["items"][0]
    assert fake.calls == [] and item["status"] == "unavailable"
