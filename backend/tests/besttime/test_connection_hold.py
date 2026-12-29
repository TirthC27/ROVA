"""P0-4: no database connection stays in an open transaction while ROVA waits for the provider or for another
process's provider call (cross-process single-flight follower).

A probe connection with its own `application_name` samples `pg_stat_activity` while the fake provider is "on the
wire" and while a follower waits. Requests run one at a time, so any `rova-api` backend that is idle in a
transaction at that moment is a connection held across the wait."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime, timedelta

import asyncpg
import pytest
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.domains.crowds.besttime import service
from app.domains.crowds.besttime.models import BestTimeInflight
from tests.besttime.test_service import FakeClient, _demand, _dest, fake  # noqa: F401  (fixture)

IDLE_IN_TX = (
    "select count(*) from pg_stat_activity where datname = current_database() "
    "and application_name = 'rova-api' and state like 'idle in transaction%'"
)


@pytest.fixture
async def probe():  # noqa: ANN201
    url = get_settings().database_url.replace("+asyncpg", "")
    conn = await asyncpg.connect(url, server_settings={"application_name": "rova-test-probe"})
    try:
        yield conn
    finally:
        await conn.close()


class ProbingClient(FakeClient):
    """Records how many API connections are idle in a transaction while each provider call is in flight."""

    def __init__(self, conn: asyncpg.Connection) -> None:
        super().__init__(delay=0.15)
        self.conn = conn
        self.held: list[tuple[str, int]] = []

    async def _sample(self, op: str) -> None:
        await asyncio.sleep(0.05)  # the call is in flight now
        self.held.append((op, int(await self.conn.fetchval(IDLE_IN_TX))))

    async def forecast_new(self, q):  # noqa: ANN001, ANN201
        sample = asyncio.create_task(self._sample("forecast_new"))
        try:
            return await super().forecast_new(q)
        finally:
            await sample

    async def live(self, venue_id, now=None):  # noqa: ANN001, ANN201
        sample = asyncio.create_task(self._sample("live"))
        try:
            return await super().live(venue_id, now)
        finally:
            await sample


@pytest.fixture
def probing(fake, probe):  # noqa: ANN001, ANN201, F811
    c = ProbingClient(probe)
    service.set_client(c)
    return c


async def test_no_connection_is_held_during_provider_calls(client, session, probing):  # noqa: ANN001
    did = await _dest(session)
    await session.close()
    body = await _demand(client, did)
    assert body["items"][0]["source"] == "besttime"
    assert [op for op, _ in probing.held] == ["forecast_new", "live"]
    assert all(n == 0 for _, n in probing.held), probing.held


async def test_quiet_nearby_paid_path_holds_no_connection_during_calls(client, session, probing):  # noqa: ANN001
    origin = await _dest(session, "Fort Origin")
    await _dest(session, "Fort Nearby", 15.50, 73.78)
    await session.close()
    r = await client.get("/api/v1/quiet-nearby", params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200, r.text
    assert probing.held and all(n == 0 for _, n in probing.held), probing.held


async def test_cross_process_follower_holds_no_connection_while_waiting(client, session, probing, probe):  # noqa: ANN001
    """Another process owns the match marker for this venue: this request must wait without a transaction."""
    did = await _dest(session)
    await session.execute(
        insert(BestTimeInflight).values(
            key=f"match:{did}", owner="other-process", expires_at=datetime.now(UTC) + timedelta(seconds=30)
        )
    )
    await session.commit()
    await session.close()
    samples: list[int] = []

    async def sample() -> None:
        while True:
            await asyncio.sleep(0.05)
            samples.append(int(await probe.fetchval(IDLE_IN_TX)))

    async def finish_other_process() -> None:
        await asyncio.sleep(1.0)
        await probe.execute("delete from besttime_inflight where owner = 'other-process'")

    sampler = asyncio.create_task(sample())
    other = asyncio.create_task(finish_other_process())
    try:
        await _demand(client, did)
    finally:
        sampler.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await sampler
        await other
    assert len(samples) >= 10, samples  # the follower really waited
    assert max(samples) == 0, samples
