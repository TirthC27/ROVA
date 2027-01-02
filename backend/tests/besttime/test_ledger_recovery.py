"""DEF-01: a paid call whose outcome cannot be recorded is never repeated, until a person reconciles it.

Database faults are injected with PostgreSQL triggers; the provider is the FakeClient test double."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text, update

from app.core.db import get_sessionmaker
from app.domains.crowds.besttime import credits, service
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeMapping, BestTimeUsage, BestTimeVenue
from app.domains.crowds.besttime.types import BestTimeError
from tests.besttime.test_service import _demand, _dest, fake  # noqa: F401  (fixture)

QN = "/api/v1/quiet-nearby"


@asynccontextmanager
async def db_fault(session, table: str, event: str):  # noqa: ANN001, ANN201
    """Every `event` on `table` raises, as a broken or unreachable database would."""
    await session.execute(
        text(
            "create or replace function def01_fail() returns trigger language plpgsql as "
            "$$ begin raise exception 'injected failure'; end $$"
        )
    )
    await session.execute(
        text(f"create trigger def01 before {event} on {table} for each row execute function def01_fail()")
    )
    await session.commit()
    try:
        yield
    finally:
        await session.rollback()
        await session.execute(text(f"drop trigger def01 on {table}"))
        await session.execute(text("drop function def01_fail()"))
        await session.commit()


async def rows(session) -> list[BestTimeUsage]:  # noqa: ANN001
    await session.rollback()
    q = select(BestTimeUsage).order_by(BestTimeUsage.id).execution_options(populate_existing=True)
    return list((await session.scalars(q)).all())


async def age(session, delta: timedelta) -> None:  # noqa: ANN001
    await session.execute(update(BestTimeUsage).values(created_at=datetime.now(UTC) - delta))
    await session.commit()


async def test_success_with_unwritable_completion_record_is_not_retried(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)  # the name the fake provider matches
    async with db_fault(session, "besttime_usage", "update"):
        first = (await _demand(client, did))["items"][0]
        for _ in range(4):
            await _demand(client, did)
        results = await asyncio.gather(*(_demand(client, did) for _ in range(10)))
    assert [op for op, _ in fake.calls] == ["forecast_new"]  # no retry, and no live call on an unrecorded venue
    assert first["reason"] == "provider_outage" and {r["items"][0]["reason"] for r in results} == {"provider_outage"}
    [row] = await rows(session)
    assert (row.status, row.reserved_credits, row.charged_credits) == ("reserved", 2, None)
    assert (await credits.budget_state(session))["day"]["forecast"]["used"] == 2


async def test_success_with_unwritable_result_is_held_for_every_retry(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)  # the name the fake provider matches
    async with db_fault(session, "besttime_venues", "insert"):
        with pytest.raises(Exception, match="injected failure"):
            await _demand(client, did)
        await asyncio.gather(*(_demand(client, did) for _ in range(10)))
    service.reset_state()  # a restart keeps the hold: it is read from the ledger
    item = (await _demand(client, did))["items"][0]
    assert item["reason"] == "provider_outage" and fake.count("forecast_new") == 1 and fake.count("live") == 0
    assert [r.status for r in await rows(session)] == ["reserved"]


async def test_unrecorded_live_call_is_held_after_the_cache_expires(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)  # the name the fake provider matches
    await _demand(client, did)
    await session.execute(update(BestTimeVenue).values(live_valid_until=datetime.now(UTC) - timedelta(seconds=1)))
    await session.commit()
    async with db_fault(session, "besttime_usage", "update"):
        await _demand(client, did)  # the second live call succeeds but cannot be closed
    await session.execute(update(BestTimeVenue).values(live_valid_until=datetime.now(UTC) - timedelta(seconds=1)))
    await session.commit()
    await age(session, timedelta(days=2))  # far past the temporary cooldown
    await asyncio.gather(*(_demand(client, did) for _ in range(5)))
    await client.get(QN, params={"destination_id": str(did), "fetch": "demand"})
    assert fake.count("live") == 2


async def test_interrupted_call_stays_held_until_reconciled(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)  # the name the fake provider matches
    async with get_sessionmaker()() as s:  # a process that died between reserving and completing
        usage = await credits.reserve(s, "forecast_new", trigger="destination_view", destination_id=did)
    assert not await credits.resolve(session, usage, 0)  # may still be in flight
    await age(session, timedelta(days=2))
    assert await credits.expire_stale(session) == 1
    service.reset_state()
    assert (await _demand(client, did))["items"][0]["reason"] == "provider_outage" and fake.calls == []
    async with get_sessionmaker()() as s:
        with pytest.raises(credits.Unresolved):
            await credits.reserve(s, "forecast_new", trigger="destination_view", destination_id=did)
    assert [r.id for r in await credits.unresolved(session)] == [usage]
    assert not await credits.resolve(session, usage, 3)  # more than was reserved
    assert await credits.resolve(session, usage, 0)  # the provider balance shows no charge
    assert not await credits.resolve(session, usage, 0)
    [row] = await rows(session)
    assert (row.status, row.charged_credits, row.confirmed_credits, row.outcome) == ("failed", 0, 0, "reconciled")
    await age(session, timedelta(days=2))  # outside the failed-call cooldown
    assert (await _demand(client, did))["items"][0]["status"] == "estimated"
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)


async def test_a_call_in_flight_does_not_hold_other_operations(session, fake):  # noqa: ANN001, F811
    async with get_sessionmaker()() as s:
        await credits.reserve(s, "live", trigger="destination_view", provider_venue_id="ven_1")
    session.add(BestTimeInflight(key="live:ven_1", owner="x", expires_at=datetime.now(UTC) + timedelta(minutes=1)))
    await session.commit()
    async with get_sessionmaker()() as s:
        await credits.reserve(s, "forecast_refresh", trigger="typical_week", provider_venue_id="ven_1")
        with pytest.raises(credits.Unresolved):
            await credits.reserve(s, "live", trigger="destination_view", provider_venue_id="ven_1")


async def _past_cooldowns(session) -> None:  # noqa: ANN001
    await age(session, timedelta(days=2))
    past = datetime.now(UTC) - timedelta(seconds=1)
    await session.execute(update(BestTimeMapping).values(retry_after=past))
    await session.execute(update(BestTimeVenue).values(live_valid_until=past))
    await session.commit()
    service.reset_state()  # circuit and single-flight state of a fresh process


@pytest.mark.parametrize("op", ["forecast_new", "live"])
@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (BestTimeError("timeout", "slow", charged=None), "timeout"),
        (BestTimeError("network", "reset", charged=None), "network"),
        (RuntimeError("unexpected"), "internal"),
        (asyncio.CancelledError(), "internal"),
    ],
    ids=["timeout", "network", "exception", "cancelled"],
)
async def test_undetermined_charge_is_held_until_reconciled(client, session, fake, monkeypatch, op, error, reason):  # noqa: ANN001, F811
    did = await _dest(session)  # the name the fake provider matches
    if op == "live":
        await _demand(client, did)
        await _past_cooldowns(session)
    sent = []

    async def fail(*_args, **_kw):  # noqa: ANN002, ANN003, ANN202
        sent.append(op)
        raise error

    monkeypatch.setattr(fake, op, fail)
    if isinstance(error, BestTimeError):
        await _demand(client, did)
    else:
        with pytest.raises(BaseException):  # noqa: B017, PT011 - the server may wrap it
            await _demand(client, did)
    await _past_cooldowns(session)
    for _ in range(3):
        item = (await _demand(client, did))["items"][0]
    await client.get(QN, params={"destination_id": str(did), "fetch": "demand"})
    assert sent == [op]
    if op == "forecast_new":
        assert item["reason"] == "provider_outage"
    [row] = await credits.unresolved(session)
    assert (row.operation, row.status, row.failure_reason) == (op, "unknown", reason)
    assert row.charged_credits == row.reserved_credits

    assert await credits.resolve(session, row.id, 0)  # the provider balance shows no charge
    await _past_cooldowns(session)
    monkeypatch.setattr(fake, op, getattr(type(fake), op).__get__(fake))
    await _demand(client, did)
    assert fake.count(op) == (2 if op == "live" else 1)  # the failed call was recorded in `sent`, not by the fake


async def test_a_free_failure_is_retried_after_its_cooldown(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    fake.forecast = BestTimeError("server", "boom", http_status=503, charged=False)
    await _demand(client, did)
    await _past_cooldowns(session)
    await _demand(client, did)
    assert fake.count("forecast_new") == 2 and await credits.unresolved(session) == []


async def test_unknown_charge_holds_other_operations_even_beside_a_live_marker(session, fake):  # noqa: ANN001, F811
    async with get_sessionmaker()() as s:
        usage = await credits.reserve(s, "live", trigger="destination_view", provider_venue_id="ven_1")
        await credits.complete(
            s, usage, op="live", outcome="error_timeout", charged=None, http_status=None, duration_ms=1
        )
    session.add(BestTimeInflight(key="live:ven_1", owner="x", expires_at=datetime.now(UTC) + timedelta(minutes=1)))
    await session.commit()
    async with get_sessionmaker()() as s:
        with pytest.raises(credits.Unresolved):
            await credits.reserve(s, "forecast_refresh", trigger="typical_week", provider_venue_id="ven_1")


async def _marker(session, key: str, taken_ago: timedelta) -> None:  # noqa: ANN001
    """A live single-flight marker that a request took `taken_ago` (markers expire one flight TTL after taking)."""
    ttl = timedelta(seconds=credits.flight_ttl_seconds())
    session.add(BestTimeInflight(key=key, owner="other", expires_at=datetime.now(UTC) - taken_ago + ttl))
    await session.commit()


async def test_stale_reservation_holds_other_operations_under_a_later_marker(session, fake):  # noqa: ANN001, F811
    """DEF-01 race: a stale `reserved` live row must not look "in flight" because a later request took the venue's
    live marker. Before the fix, `held()` skipped it and a forecast refresh could be paid for."""
    await credits.reserve(session, "live", trigger="destination_view", provider_venue_id="ven_RACE")
    await age(session, timedelta(minutes=10))
    await _marker(session, "live:ven_RACE", timedelta(seconds=1))
    assert await credits.held(session, "forecast_refresh", destination_id=None, provider_venue_id="ven_RACE")


async def test_reservation_of_the_call_in_flight_does_not_hold_other_operations(session, fake):  # noqa: ANN001, F811
    await _marker(session, "live:ven_LIVE", timedelta(seconds=1))
    await credits.reserve(session, "live", trigger="destination_view", provider_venue_id="ven_LIVE")
    assert not await credits.held(session, "forecast_refresh", destination_id=None, provider_venue_id="ven_LIVE")
    assert await credits.held(session, "live", destination_id=None, provider_venue_id="ven_LIVE")


async def test_housekeeping_reports_unreconciled_holds(session, fake):  # noqa: ANN001, F811
    await credits.reserve(session, "live", trigger="destination_view", provider_venue_id="ven_OLD")
    await age(session, timedelta(minutes=10))
    await credits.reserve(session, "live", trigger="destination_view", provider_venue_id="ven_NOW")  # in flight
    out = await service.purge(session)
    assert out["held_unreconciled"] == 1  # the old row, whether still `reserved` or expired to `unknown`


async def test_admin_hold_view_and_manual_resolution(client, session, fake):  # noqa: ANN001, F811
    from tests import factories as f
    from tests.conftest import sign_in

    admin = await sign_in(client, "hold-admin")
    await f.make_role(session, admin["user"]["id"])
    h = admin["headers"]
    usage_id = await credits.reserve(session, "live", trigger="destination_view", provider_venue_id="ven_HOLD")
    await age(session, timedelta(minutes=20))
    view = (await client.get("/api/v1/internal/admin/besttime/holds", headers=h)).json()
    assert view["held"] == 1 and view["credits_at_stake"] == 1 and view["oldest_age_seconds"] >= 1200
    assert view["rows"][0]["provider_venue_id"] == "ven_HOLD" and view["by_operation"] == {"live": 1}
    assert await credits.held(session, "live", destination_id=None, provider_venue_id="ven_HOLD")
    bad = await client.post(f"/api/v1/internal/admin/besttime/holds/{usage_id}/resolve", json={"credits": 5}, headers=h)
    assert bad.status_code == 409  # more than reserved
    ok = await client.post(f"/api/v1/internal/admin/besttime/holds/{usage_id}/resolve", json={"credits": 1}, headers=h)
    assert ok.status_code == 200, ok.text
    assert not await credits.held(session, "live", destination_id=None, provider_venue_id="ven_HOLD")
    assert (await client.get("/api/v1/internal/admin/besttime/holds", headers=h)).json()["held"] == 0
    other = (await sign_in(client, "not-admin"))["headers"]
    assert (await client.get("/api/v1/internal/admin/besttime/holds", headers=other)).status_code == 403


async def test_hold_alert_escalates_with_count(session, fake, caplog):  # noqa: ANN001, F811
    import logging

    from app.workers import tasks

    for v in ("ven_H1", "ven_H2", "ven_H3"):
        await credits.reserve(session, "live", trigger="destination_view", provider_venue_id=v)
    await age(session, timedelta(minutes=20))
    with caplog.at_level(logging.WARNING, logger="rova.tasks"):
        await tasks.besttime_housekeeping(session, {})
    [rec] = [r for r in caplog.records if r.getMessage() == "besttime_unreconciled_holds"]
    assert rec.levelno == logging.ERROR and "held=3" in rec.error_code and "credits_at_stake=3" in rec.error_code
