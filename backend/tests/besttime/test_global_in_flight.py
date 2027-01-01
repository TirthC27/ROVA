"""Batch 2: a global cap on provider calls in flight across processes, enforced in the ledger reservation."""

from __future__ import annotations

import asyncio

import pytest

from app.core.config import get_settings
from app.domains.crowds.besttime import credits, service
from tests.besttime.test_demand_auth import NAMES, OwnVenueClient
from tests.besttime.test_service import GOA, _demand, _dest, fake  # noqa: F401  (fixture)


async def test_reservation_refused_at_the_global_limit(session, fake, monkeypatch):  # noqa: ANN001, F811
    monkeypatch.setattr(get_settings(), "besttime_global_max_in_flight", 2)
    for v in ("ven_A", "ven_B"):  # in flight in "other processes"
        await credits.reserve(session, "live", trigger="destination_view", provider_venue_id=v)
    with pytest.raises(credits.ProviderBusy):
        await credits.reserve(session, "live", trigger="destination_view", provider_venue_id="ven_C")
    assert (await credits.budget_state(session))["day"]["forecast"]["used"] == 2  # nothing reserved for C


class Probe(OwnVenueClient):
    def __init__(self) -> None:
        super().__init__(delay=0.2)
        self.now = self.peak = 0

    async def forecast_new(self, q):  # noqa: ANN001, ANN201
        self.now += 1
        self.peak = max(self.peak, self.now)
        try:
            await asyncio.sleep(0.2)
            return await super().forecast_new(q)
        finally:
            self.now -= 1


async def test_concurrent_demands_never_exceed_the_global_limit(client, session, fake, monkeypatch):  # noqa: ANN001, F811
    s = get_settings()
    monkeypatch.setattr(s, "besttime_global_max_in_flight", 2)
    monkeypatch.setattr(s, "besttime_max_concurrency", 8)  # the per-process limit is not what stops them
    probe = Probe()
    service.set_client(probe)
    ids = [await _dest(session, f"{n} Fort", GOA[0] + 0.0003 * i, GOA[1]) for i, n in enumerate(NAMES)]
    await asyncio.gather(*(_demand(client, d) for d in ids))
    assert probe.peak <= 2 and probe.count("forecast_new") == len(ids)  # all served, two at a time


async def test_crashed_process_slots_free_after_the_flight_ttl(session, fake, monkeypatch):  # noqa: ANN001, F811
    """A crashed process leaves `reserved` rows. They occupy global slots for one flight TTL (85 s by default) and
    then stop counting, while each still holds its own venue until reconciled (DEF-01)."""
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import update

    from app.domains.crowds.besttime.models import BestTimeUsage

    monkeypatch.setattr(get_settings(), "besttime_global_max_in_flight", 2)
    for v in ("ven_DEAD1", "ven_DEAD2"):
        await credits.reserve(session, "live", trigger="destination_view", provider_venue_id=v)
    ttl = credits.flight_ttl_seconds()
    assert ttl == 85
    await session.execute(update(BestTimeUsage).values(created_at=datetime.now(UTC) - timedelta(seconds=ttl - 5)))
    await session.commit()
    with pytest.raises(credits.ProviderBusy):
        await credits.reserve(session, "live", trigger="destination_view", provider_venue_id="ven_NEW")
    await session.execute(update(BestTimeUsage).values(created_at=datetime.now(UTC) - timedelta(seconds=ttl + 1)))
    await session.commit()
    await credits.reserve(session, "live", trigger="destination_view", provider_venue_id="ven_NEW")
    assert await credits.held(session, "live", destination_id=None, provider_venue_id="ven_DEAD1")
