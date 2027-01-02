"""P0-4: connection lifecycle limits. Pool exhaustion sheds load quickly, and PostgreSQL ends sessions that leak an
open transaction."""

from __future__ import annotations

import asyncio

import httpx
from sqlalchemy import text

from app.core import db
from app.core.config import get_settings
from app.domains.crowds.besttime import service

COLA = (15.0469, 73.9750)


async def test_idle_in_transaction_timeout_is_applied_to_sessions(session):
    shown = (await session.execute(text("SHOW idle_in_transaction_session_timeout"))).scalar_one()
    expected = get_settings().db_idle_in_transaction_timeout_ms
    assert shown.strip() in {f"{expected}ms", f"{expected // 1000}s", f"{expected // 60000}min"}, shown


async def test_leaked_transaction_is_ended_by_the_server(monkeypatch):
    await db.dispose_engine()
    monkeypatch.setattr(get_settings(), "db_idle_in_transaction_timeout_ms", 300)
    try:
        async with db.get_sessionmaker()() as s:
            await s.execute(text("select 1"))  # opens a transaction and leaves it idle
            await asyncio.sleep(1.0)
            try:
                await s.execute(text("select 1"))
                ended = False
            except Exception:  # noqa: BLE001 - asyncpg reports the terminated session
                ended = True
            await s.rollback()
        assert ended
    finally:
        await db.dispose_engine()
        monkeypatch.undo()


async def test_pool_exhaustion_returns_retryable_503_quickly(monkeypatch):
    from app.main import app

    s = get_settings()
    await db.dispose_engine()
    for key, value in {"db_pool_size": 1, "db_max_overflow": 0, "db_pool_timeout_seconds": 1.0}.items():
        monkeypatch.setattr(s, key, value)
    try:
        async with db.get_sessionmaker()() as holder:
            await holder.execute(text("select 1"))  # the only pooled connection is now checked out
            transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
                t0 = asyncio.get_running_loop().time()
                r = await c.get("/api/v1/destinations", params={"lat": COLA[0], "lon": COLA[1]})
                waited = asyncio.get_running_loop().time() - t0
            await holder.rollback()
        assert r.status_code == 503, r.text
        assert r.json()["code"] == "service_busy" and r.headers.get("retry-after") == "2"
        assert waited < 5
    finally:
        await db.dispose_engine()
        monkeypatch.undo()


async def test_follower_polls_with_capped_backoff(session, monkeypatch):
    """A cross-process follower checks the leader's marker about once a second after the first second, not every
    0.2 s, and never sleeps past its deadline."""
    pauses: list[float] = []
    real_sleep = asyncio.sleep

    async def fake_sleep(seconds: float) -> None:
        pauses.append(seconds)
        await real_sleep(0)

    polls = 0

    async def never_gone(_session, _key) -> bool:  # noqa: ANN001
        nonlocal polls
        polls += 1
        return False

    async def taken(_session, _key, _ttl) -> bool:  # noqa: ANN001
        return False

    monkeypatch.setattr(get_settings(), "besttime_singleflight_wait_seconds", 5.0)
    monkeypatch.setattr(service, "_marker_gone", never_gone)
    monkeypatch.setattr(service, "_acquire", taken)
    clock = [0.0]

    def monotonic() -> float:
        return clock[0]

    async def advancing_sleep(seconds: float) -> None:
        clock[0] += seconds
        await fake_sleep(seconds)

    monkeypatch.setattr(service.time, "monotonic", monotonic)
    monkeypatch.setattr(service.asyncio, "sleep", advancing_sleep)

    async def run() -> str:
        raise AssertionError("a follower never calls the provider")

    result, deduplicated = await service.single_flight(session, "live:ven_X", run, "live")
    assert (result, deduplicated) == ("pending", True)
    assert pauses[0] == service._POLL_FIRST_S and max(pauses) == service._POLL_MAX_S
    assert abs(sum(pauses) - 5.0) < 1e-6  # stops exactly at the deadline
    assert polls == len(pauses) and polls <= 10  # 0.2 s polling would have made 25


async def test_operator_cli_can_lift_the_api_timeouts(session):
    await db.lift_timeouts(session)
    assert (await session.execute(text("SHOW statement_timeout"))).scalar_one() == "0"
    assert (await session.execute(text("SHOW idle_in_transaction_session_timeout"))).scalar_one() == "0"
    await session.close()  # the pooled connection keeps the setting; tests dispose the engine at the end
    await db.dispose_engine()


async def test_idempotent_mutation_needs_only_one_pooled_connection(monkeypatch):
    """Before batch 2 the request session held the authentication read's connection while the idempotency key row
    took a second one; with a one-connection pool that request timed out."""
    from app.main import app
    from tests.conftest import sign_in

    s = get_settings()
    await db.dispose_engine()
    for key, value in {"db_pool_size": 1, "db_max_overflow": 0, "db_pool_timeout_seconds": 2.0}.items():
        monkeypatch.setattr(s, key, value)
    try:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            user = await sign_in(c, "one-connection-user")
            body = {"category": "maps", "subject": "Download", "message": "Map download stalls at 40%."}
            headers = {**user["headers"], "Idempotency-Key": "one-conn-key-0001"}
            first = await c.post("/api/v1/support", json=body, headers=headers)
            again = await c.post("/api/v1/support", json=body, headers=headers)
        assert first.status_code == 201, first.text
        assert again.status_code == 201 and again.headers.get("idempotent-replayed") == "true"
    finally:
        await db.dispose_engine()
        monkeypatch.undo()
