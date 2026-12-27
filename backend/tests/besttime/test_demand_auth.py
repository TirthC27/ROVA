"""DEF-02: only a signed-in caller can cause a paid provider request, within a per-account allowance."""

from __future__ import annotations

import asyncio

from sqlalchemy import func, select

from app.core.config import Settings, get_settings
from app.domains.crowds.besttime import service
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeMapping, BestTimeUsage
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
