"""BestTime integration through the API and service, against real PostGIS with a fake provider client.

No real BestTime request is ever made: `service.set_client()` installs FakeClient, which counts every call."""

from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select, text, update

from app.core.config import get_settings
from app.domains.crowds.besttime import client as bt_client
from app.domains.crowds.besttime import credits, read, service
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeMapping, BestTimeUsage, BestTimeVenue
from app.domains.crowds.besttime.types import BestTimeError, ForecastResult, LiveReading, ProviderVenue
from app.domains.crowds.models import CrowdCondition
from app.domains.discovery.models import Destination
from tests import factories as f
from tests.conftest import sign_in

FIX = Path(__file__).parent / "fixtures"
GOA = (15.4920, 73.7740)  # the synthetic provider venue in forecast_ok.json is at this point


def _fixture(name: str) -> dict:
    return json.loads((FIX / name).read_text())


class FakeClient:
    """Stands in for BestTimeClient. `delay` makes concurrent callers overlap."""

    def __init__(self, delay: float = 0.05) -> None:
        self.calls: list[tuple[str, str]] = []
        self.delay = delay
        self.forecast: Any = "ok"  # "ok" | "unavailable" | ProviderVenue override | BestTimeError
        self.live_mode: Any = "ok"  # "ok" | "unavailable" | BestTimeError
        self.venue_override: dict[str, Any] = {}

    def _week(self) -> ForecastResult:
        body = _fixture("forecast_ok.json")
        v = bt_client.parse_venue(body["venue_info"])
        if self.venue_override:
            v = replace(v, **self.venue_override)
        week = bt_client.parse_week(body["analysis"], v.timezone)
        # Open every hour so results do not depend on the wall clock; tests that need "closed" edit the cache.
        days = tuple(replace(d, hours=tuple(50 if h is None else h for h in d.hours)) for d in week.days)
        return ForecastResult("ok", v, replace(week, days=days), 200, None, 900)

    async def forecast_new(self, q):  # noqa: ANN001, ANN201
        self.calls.append(("forecast_new", q.name))
        await asyncio.sleep(self.delay)
        if isinstance(self.forecast, BestTimeError):
            raise self.forecast
        if self.forecast == "unavailable":
            return ForecastResult(
                "forecast_unavailable",
                ProviderVenue("ven_X", q.name, None, None, None, None, None),
                None,
                404,
                "no data",
                800,
            )
        return self._week()

    async def forecast_refresh(self, venue_id):  # noqa: ANN001, ANN201
        self.calls.append(("forecast_refresh", venue_id))
        await asyncio.sleep(self.delay)
        return self._week()

    async def live(self, venue_id, now=None):  # noqa: ANN001, ANN201
        self.calls.append(("live", venue_id))
        await asyncio.sleep(self.delay)
        if isinstance(self.live_mode, BestTimeError):
            raise self.live_mode
        now = datetime.now(UTC)
        start = now.replace(minute=0, second=0, microsecond=0)
        if self.live_mode == "unavailable":
            return LiveReading(
                False,
                "live_unavailable",
                None,
                55,
                None,
                start,
                start + timedelta(hours=1),
                start + timedelta(hours=1),
                True,
                None,
                "Asia/Kolkata",
                None,
                200,
                "no live",
                300,
            )
        return LiveReading(
            True,
            None,
            30,
            70,
            -40,
            start,
            start + timedelta(hours=1),
            start + timedelta(hours=1),
            True,
            None,
            "Asia/Kolkata",
            None,
            200,
            None,
            300,
        )

    async def key_status(self):  # noqa: ANN201
        from app.domains.crowds.besttime.types import KeyStatus

        return KeyStatus(True, True, 9990, 9999)

    def count(self, op: str) -> int:
        return sum(1 for o, _ in self.calls if o == op)


@pytest.fixture
async def fake(monkeypatch, client) -> FakeClient:  # noqa: ANN001
    # Paid demand needs a signed-in caller (DEF-02); requests that pass their own headers override this one.
    client.headers.update((await sign_in(client, "demand-user"))["headers"])
    s = get_settings()
    for k, v in {
        "besttime_enabled": True,
        "besttime_api_key_private": type(s.besttime_api_key_private)("pri_" + "a" * 32),
        "besttime_api_key_public": type(s.besttime_api_key_public)("pub_" + "b" * 32),
        "besttime_singleflight_wait_seconds": 3.0,
        "besttime_forecast_daily_limit": 50,
        "besttime_forecast_monthly_limit": 100,
        "besttime_query_daily_limit": 50,
        "besttime_query_monthly_limit": 100,
        "besttime_total_monthly_limit": 200,
        # One account makes every request in most tests; test_demand_auth.py covers the default allowance.
        "besttime_user_daily_triggers": 30,
    }.items():
        monkeypatch.setattr(s, k, v)
    c = FakeClient()
    service.set_client(c)
    service.reset_state()
    yield c
    service.set_client(None)
    service.reset_state()


async def _dest(
    session,
    name: str = "Fort Test",
    lat: float = GOA[0],
    lon: float = GOA[1],
    category: str = "fort",
    locality: str | None = "Testville",
    region: str | None = "Goa",
) -> uuid.UUID:  # noqa: ANN001
    did = await f.destination(session, name, lat, lon, category)
    await f.raw(
        session,
        "update destinations set name = :n, locality = :l, admin_region = :r where id = :i",
        n=name,
        l=locality,
        r=region,
        i=did,
    )
    await session.commit()
    return did


async def _demand(client, did, **kw):  # noqa: ANN001, ANN003, ANN201
    r = await client.get("/api/v1/crowds/conditions", params={"destination_id": str(did), "fetch": "demand"}, **kw)
    assert r.status_code == 200, r.text
    return r.json()


async def test_default_and_viewport_reads_never_call_provider(client, session, fake):  # noqa: ANN001
    did = await _dest(session)
    r = await client.get("/api/v1/crowds/conditions", params={"destination_id": str(did)})
    assert r.status_code == 200 and r.json()["items"][0]["status"] == "unavailable"
    r = await client.get("/api/v1/crowds/conditions", params={"bbox": "73.7,15.4,73.8,15.6"})
    assert r.status_code == 200
    r = await client.get("/api/v1/crowds/heatmap", params={"bbox": "73.7,15.4,73.8,15.6"})
    assert r.status_code == 200 and r.json()["provider_cells"] == []
    r = await client.get("/api/v1/crowds/typical-week", params={"destination_id": str(did)})
    assert r.json()["status"] == "unavailable" and r.json()["reason"] == "not_requested"
    assert fake.calls == []


async def test_demand_requires_single_destination(client, session, fake):  # noqa: ANN001
    a, b = await _dest(session, "A Fort"), await _dest(session, "B Fort", 15.6, 73.9)
    r = await client.get(
        "/api/v1/crowds/conditions",
        params=[("destination_id", str(a)), ("destination_id", str(b)), ("fetch", "demand")],
    )
    assert r.status_code == 422 and r.json()["code"] == "demand_requires_single_destination"
    r = await client.get("/api/v1/crowds/conditions", params={"bbox": "73.7,15.4,73.8,15.6", "fetch": "demand"})
    assert r.status_code == 422
    assert fake.calls == []


async def test_match_then_live_then_shared_cache(client, session, fake):  # noqa: ANN001
    did = await _dest(session)
    body = await _demand(client, did)
    item = body["items"][0]
    assert item["status"] == "estimated" and item["basis"] == "provider_live" and item["source"] == "besttime"
    assert item["relative_busyness"] == 30 and item["level"] == "low" and item["estimated_visitors"] is None
    assert body["attributions"][0]["source_name"] == "BestTime.app"
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)
    # Another user, same hour: served from the shared cache, no provider call.
    await sign_in(client, "other-user")
    body2 = await _demand(client, did)
    assert body2["items"][0]["relative_busyness"] == 30
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)
    m = await session.get(BestTimeMapping, did, populate_existing=True)
    assert m.state == "matched" and m.besttime_venue_id == "ven_TEST_FORT_0001"
    # The typical week came with the match: no extra request.
    r = await client.get("/api/v1/crowds/typical-week", params={"destination_id": str(did), "fetch": "demand"})
    tw = r.json()
    assert tw["status"] == "available" and tw["data_type"] == "typical_week" and len(tw["days"]) == 7
    assert all(len(d["hours"]) == 24 for d in tw["days"]) and tw["days"][0]["quietest_open_hours"]
    assert fake.count("forecast_refresh") == 0
    usage = (await session.scalars(select(BestTimeUsage).order_by(BestTimeUsage.id))).all()
    assert [(u.operation, u.bucket, u.charged_credits, u.status) for u in usage] == [
        ("forecast_new", "forecast", 2, "completed"),
        ("live", "forecast", 1, "completed"),
    ]


async def test_hundred_concurrent_requests_one_upstream_call(client, session, fake):  # noqa: ANN001
    fake.delay = 0.3
    did = await _dest(session)
    results = await asyncio.gather(*[_demand(client, did) for _ in range(100)])
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)
    assert all(r["items"][0]["status"] == "estimated" for r in results)
    n = await session.scalar(select(func.count()).select_from(BestTimeUsage))
    assert n == 2


async def test_cross_process_single_flight_waits_for_marker(session, fake):  # noqa: ANN001
    """A live marker owned by another process: this process must not call the provider for that key."""
    key = "live:ven_OTHER"
    await session.execute(
        BestTimeInflight.__table__.insert().values(
            key=key, owner="other-process", expires_at=datetime.now(UTC) + timedelta(seconds=30)
        )
    )
    await session.commit()
    ran = []

    async def run() -> str:
        ran.append(1)
        return "ok"

    async def finish_other() -> None:
        await asyncio.sleep(0.5)
        async with __import__("app.core.db", fromlist=["x"]).get_sessionmaker()() as s2:
            await s2.execute(text("delete from besttime_inflight where key = :k"), {"k": key})
            await s2.commit()

    t = asyncio.create_task(finish_other())
    result, dedup = await service.single_flight(session, key, run, "live")
    await t
    assert (result, dedup, ran) == ("deduplicated", True, [])
    # An expired marker (crashed owner) is taken over.
    await session.execute(
        BestTimeInflight.__table__.insert().values(key=key, owner="dead", expires_at=datetime.now(UTC) - timedelta(1))
    )
    await session.commit()
    result, dedup = await service.single_flight(session, key, run, "live")
    assert (result, dedup, ran) == ("ok", False, [1])


async def test_budget_cannot_be_bypassed_concurrently(client, session, fake, monkeypatch):  # noqa: ANN001
    monkeypatch.setattr(get_settings(), "besttime_forecast_monthly_limit", 6)
    fake.delay = 0.2
    fake.live_mode = "unavailable"
    ids = [await _dest(session, f"Fort {i}", 15.0 + i * 0.05, 73.0) for i in range(12)]
    fake.venue_override = {}
    results = await asyncio.gather(*[_demand(client, d) for d in ids])
    used = await session.scalar(
        select(func.sum(func.coalesce(BestTimeUsage.charged_credits, BestTimeUsage.reserved_credits))).where(
            BestTimeUsage.bucket == "forecast"
        )
    )
    assert used <= 6
    assert fake.count("forecast_new") + fake.count("live") <= 6
    reasons = [r["items"][0]["reason"] for r in results]
    assert "budget_limited" in reasons
    assert all(r["items"][0]["status"] != "estimated" or r["items"][0]["level"] for r in results)


async def test_budget_alerts_at_thresholds(session, fake, monkeypatch):  # noqa: ANN001
    monkeypatch.setattr(get_settings(), "besttime_forecast_monthly_limit", 4)
    for _ in range(2):
        uid = await credits.reserve(session, "forecast_new", trigger="test")
        await credits.complete(
            session, uid, op="forecast_new", outcome="ok", charged=True, http_status=200, duration_ms=1
        )
    with pytest.raises(credits.BudgetExceeded):
        await credits.reserve(session, "forecast_new", trigger="test")
    rows = (
        (
            await session.execute(
                text(
                    "select threshold from besttime_budget_alerts "
                    "where bucket='forecast' and period like 'month:%' order by 1"
                )
            )
        )
        .scalars()
        .all()
    )
    assert rows == [50, 75, 90, 100]


async def test_unsupported_venue_cooldown(client, session, fake):  # noqa: ANN001
    fake.forecast = "unavailable"
    did = await _dest(session)
    body = await _demand(client, did)
    assert body["items"][0]["status"] == "unavailable" and body["items"][0]["reason"] == "unsupported_venue"
    body = await _demand(client, did)
    assert body["items"][0]["reason"] == "unsupported_venue"
    assert fake.count("forecast_new") == 1
    u = await session.scalar(select(BestTimeUsage))
    assert u.charged_credits == 1  # unsuccessful forecasts are billed 1 credit


async def test_commercial_namesake_is_not_matched(client, session, fake):  # noqa: ANN001
    fake.venue_override = {
        "name": "Baga Beach Resort",
        "venue_type": "HOTEL",
        "venue_types": ("resort_hotel",),
        "venue_id": "ven_RESORT",
    }
    did = await _dest(session, "Baga Beach", category="beach", locality="Baga")
    body = await _demand(client, did)
    assert body["items"][0]["status"] == "unavailable"
    assert body["items"][0]["reason"] in ("no_reliable_match", "unsupported_venue")
    m = await session.get(BestTimeMapping, did, populate_existing=True)
    assert m.state in ("unsupported", "ambiguous") and m.besttime_venue_id is None
    assert m.candidate_venue_id == "ven_RESORT" and fake.count("live") == 0
    assert await session.get(BestTimeVenue, "ven_RESORT") is None  # nothing stored for the wrong venue


async def test_insufficient_address_makes_no_request(client, session, fake):  # noqa: ANN001
    did = await _dest(session, locality=None, region=None)
    body = await _demand(client, did)
    assert body["items"][0]["reason"] == "insufficient_information" and fake.calls == []


async def test_ineligible_category_makes_no_request(client, session, fake):  # noqa: ANN001
    did = await _dest(session, "Some Valley", category="valley")
    body = await _demand(client, did)
    assert body["items"][0]["reason"] == "unsupported_venue" and fake.calls == []


async def test_live_unavailable_is_not_replaced_by_typical(client, session, fake):  # noqa: ANN001
    fake.live_mode = "unavailable"
    did = await _dest(session)
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "unavailable" and item["level"] is None and item["reason"] == "live_unavailable"
    assert item["relative_busyness"] is None
    tw = (await client.get("/api/v1/crowds/typical-week", params={"destination_id": str(did)})).json()
    assert tw["status"] == "available"  # the typical week stays separately available and labelled typical
    assert fake.count("live") == 1
    await _demand(client, did)
    assert fake.count("live") == 1  # the unavailable result is cached for the hour too


async def test_closed_hour_skips_live_request(client, session, fake):  # noqa: ANN001
    did = await _dest(session)
    await _demand(client, did)
    venue = await session.get(BestTimeVenue, "ven_TEST_FORT_0001", populate_existing=True)
    tz_now = datetime.now(UTC).astimezone(__import__("zoneinfo").ZoneInfo("Asia/Kolkata"))
    week = venue.week
    week["days"][tz_now.weekday()]["hours"][tz_now.hour] = None  # closed now according to the typical week
    await session.execute(update(BestTimeVenue).values(week=week, live_valid_until=None))
    await session.commit()
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "unavailable" and item["reason"] == "typically_closed" and item["typical"] is None
    assert fake.count("live") == 1


async def test_provider_outage_keeps_discovery_working(client, session, fake):  # noqa: ANN001
    fake.forecast = BestTimeError("server", "boom", http_status=503, charged=False)
    did = await _dest(session)
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "unavailable" and item["reason"] == "provider_outage"
    m = await session.get(BestTimeMapping, did, populate_existing=True)
    assert m.state == "temporarily_unavailable" and m.retry_after is not None
    u = await session.scalar(select(BestTimeUsage))
    assert (u.status, u.charged_credits) == ("failed", 0)
    # Cooldown: no retry storm.
    await _demand(client, did)
    assert fake.count("forecast_new") == 1
    r = await client.get(f"/api/v1/destinations/{did}")
    assert r.status_code == 200
    r = await client.get("/api/v1/quiet-nearby", params={"lat": GOA[0], "lon": GOA[1]})
    assert r.status_code == 200


async def test_circuit_opens_after_repeated_failures(client, session, fake, monkeypatch):  # noqa: ANN001
    monkeypatch.setattr(get_settings(), "besttime_circuit_failure_threshold", 2)
    fake.forecast = BestTimeError("timeout", "slow", charged=None)
    ids = [await _dest(session, f"Fort {i}", 15.0 + i * 0.05, 73.0) for i in range(4)]
    for d in ids:
        await _demand(client, d)
    assert fake.count("forecast_new") == 2  # then the breaker stops further calls
    # Timeouts after sending count conservatively as charged (reserved credits).
    rows = (await session.scalars(select(BestTimeUsage).where(BestTimeUsage.status == "unknown"))).all()
    assert len(rows) == 2 and all(r.charged_credits == 2 for r in rows)


async def test_rate_limited_and_auth_failures_are_free(client, session, fake):  # noqa: ANN001
    fake.forecast = BestTimeError("rate_limited", "429", http_status=429, retry_after_s=60, charged=False)
    did = await _dest(session)
    await _demand(client, did)
    u = await session.scalar(select(BestTimeUsage))
    assert u.charged_credits == 0 and u.status == "failed"


async def test_alias_reuses_provider_venue_without_request(client, session, fake):  # noqa: ANN001
    a = await _dest(session, "Fort Test")
    await _demand(client, a)
    b = await _dest(session, "Fort Test", GOA[0] + 0.0005, GOA[1])  # same place, second catalogue record
    await _demand(client, b)
    assert fake.count("forecast_new") == 1
    m = await session.get(BestTimeMapping, b, populate_existing=True)
    assert m.state == "matched" and m.besttime_venue_id == "ven_TEST_FORT_0001"


async def test_unrelated_destination_cannot_share_provider_venue(client, session, fake):  # noqa: ANN001
    a = await _dest(session, "Fort Test")
    await _demand(client, a)
    b = await _dest(session, "Fort Test Museum", GOA[0] + 0.001, GOA[1], category="museum")
    await _demand(client, b)
    m = await session.get(BestTimeMapping, b, populate_existing=True)
    assert (
        m.state != "matched"
        or m.besttime_venue_id != "ven_TEST_FORT_0001"
        or ("provider_venue_shared" not in (m.match_reasons or []))
    )


async def test_abuse_limit_per_ip(client, session, fake, monkeypatch):  # noqa: ANN001
    monkeypatch.setattr(get_settings(), "besttime_ip_hourly_triggers", 2)
    fake.forecast = "unavailable"
    ids = [await _dest(session, f"Fort {i}", 15.0 + i * 0.05, 73.0) for i in range(4)]
    reasons = [(await _demand(client, d))["items"][0]["reason"] for d in ids]
    assert reasons.count("request_limited") == 2 and fake.count("forecast_new") == 2


async def test_week_refresh_only_on_demand_when_due(client, session, fake):  # noqa: ANN001
    did = await _dest(session)
    await _demand(client, did)
    await session.execute(update(BestTimeVenue).values(week_fetched_at=datetime.now(UTC) - timedelta(days=20)))
    await session.commit()
    await _demand(client, did)  # live demand alone never refreshes the week
    assert fake.count("forecast_refresh") == 0
    tw = (
        await client.get("/api/v1/crowds/typical-week", params={"destination_id": str(did), "fetch": "demand"})
    ).json()
    assert tw["status"] == "available" and fake.count("forecast_refresh") == 1
    u = (await session.scalars(select(BestTimeUsage).where(BestTimeUsage.operation == "forecast_refresh"))).one()
    assert u.reserved_credits == 2  # founder rule: reserve 2 until billing confirms 1


async def test_quiet_nearby_enrichment_is_bounded(client, session, fake, monkeypatch):  # noqa: ANN001
    fake.forecast = "unavailable"
    origin = await _dest(session, "Origin Fort")
    for i in range(8):
        await _dest(session, f"Alt Fort {i}", GOA[0] + 0.01 * (i + 1), GOA[1])
    r = await client.get("/api/v1/quiet-nearby", params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200
    assert fake.count("forecast_new") == 1 + get_settings().besttime_quiet_nearby_max_enrichments
    # Without a selected origin (plain location), nothing is fetched.
    before = len(fake.calls)
    r = await client.get("/api/v1/quiet-nearby", params={"lat": GOA[0], "lon": GOA[1]})
    assert r.status_code == 200 and len(fake.calls) == before
    assert all(a["verification"] == "unverified" for a in r.json()["alternatives"])


async def test_provider_live_never_claims_quieter_than_origin(client, session, fake):  # noqa: ANN001
    _per_venue()
    origin = await _dest(session, "Fort Test")
    await _demand(client, origin)
    copy = await _dest(session, "Fort Test", GOA[0] + 0.0004, GOA[1])  # a second record of the origin
    await _demand(client, copy)
    alt = await _dest(session, "Reis Magos", GOA[0] + 0.0008, GOA[1])  # another place with its own low reading
    await _demand(client, alt)
    r = await client.get("/api/v1/quiet-nearby", params={"destination_id": str(origin), "fetch": "demand"})
    alts = {a["destination_id"]: a for a in r.json()["alternatives"]}
    assert str(copy) not in alts  # the selected place is not its own alternative (FINDING-3501)
    assert alts[str(alt)]["verification"] == "verified_low"
    assert any(a["source_name"] == "BestTime.app" for a in r.json()["attributions"])


async def test_heatmap_serves_cached_provider_cells_only(client, session, fake):  # noqa: ANN001
    did = await _dest(session)
    await _demand(client, did)
    n = len(fake.calls)
    r = await client.get("/api/v1/crowds/heatmap", params={"bbox": "73.7,15.4,73.8,15.6"})
    cells = r.json()["provider_cells"]
    assert [c["destination_id"] for c in cells] == [str(did)] and cells[0]["relative_busyness"] == 30
    assert len(fake.calls) == n


async def test_disabled_provider_makes_no_calls(client, session, fake, monkeypatch):  # noqa: ANN001
    monkeypatch.setattr(get_settings(), "besttime_enabled", False)
    did = await _dest(session)
    item = (await _demand(client, did))["items"][0]
    assert item["reason"] == "provider_disabled" and fake.calls == []


async def test_admin_usage_and_reconcile(client, session, fake):  # noqa: ANN001
    did = await _dest(session)
    await _demand(client, did)
    admin = await sign_in(client, "admin-sub")
    await f.make_role(session, admin["user"]["id"], "admin")
    await session.commit()
    r = await client.get("/api/v1/internal/admin/besttime/usage", headers=admin["headers"])
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["budget"]["month"]["forecast"]["used"] == 3 and rep["mapping_states"] == {"matched": 1}
    r = await client.post("/api/v1/internal/admin/besttime/reconcile", headers=admin["headers"])
    assert r.status_code == 200 and r.json()["credits_forecast"] == 9990
    for body in (rep, r.json()):
        assert "pri_" not in json.dumps(body) and "pub_" not in json.dumps(body)


async def test_purge_and_stale_reservations(session, fake):  # noqa: ANN001
    uid = await credits.reserve(session, "live", trigger="test")
    await session.execute(update(BestTimeUsage).values(created_at=datetime.now(UTC) - timedelta(minutes=30)))
    await session.commit()
    res = await service.purge(session)
    assert res["reservations_expired"] == 1
    u = await session.get(BestTimeUsage, uid, populate_existing=True)
    assert (u.status, u.charged_credits) == ("unknown", 1)


async def test_repeated_missing_live_data_triggers_live_cooldown(client, session, fake, monkeypatch):  # noqa: ANN001
    monkeypatch.setattr(get_settings(), "besttime_live_unavailable_streak", 2)
    fake.live_mode = "unavailable"
    did = await _dest(session)
    for _ in range(2):
        await _demand(client, did)
        await session.execute(update(BestTimeVenue).values(live_valid_until=datetime.now(UTC) - timedelta(seconds=1)))
        await session.commit()
    # Second consecutive miss set a 24 h cooldown, but the test expired it; re-run once more without expiring.
    await _demand(client, did)
    v = await session.get(BestTimeVenue, "ven_TEST_FORT_0001", populate_existing=True)
    assert v.live["unavailable_streak"] >= 2 and v.live_valid_until > datetime.now(UTC) + timedelta(hours=23)
    n = fake.count("live")
    await _demand(client, did)
    assert fake.count("live") == n


async def test_late_leader_rechecks_cache_before_calling(client, session, fake):  # noqa: ANN001
    """A request that read the cache before another request finished must not pay again when it becomes leader."""
    did = await _dest(session)
    stale_mapping = await service._get_mapping(session, did)  # snapshot: unmapped, attempts 0
    snapshot = BestTimeMapping(destination_id=did, state="unmapped", attempts=stale_mapping.attempts)
    await _demand(client, did)  # another request completes match + live
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)
    dest = await session.get(Destination, did)
    demand = service.Demand(trigger="destination_view")
    out = service.Outcome("unmapped")
    await service._match(session, dest, snapshot, demand, out)
    venue = await session.get(BestTimeVenue, "ven_TEST_FORT_0001", populate_existing=True)
    stale_venue = BestTimeVenue(venue_id=venue.venue_id, week_fetched_at=None, live_valid_until=None)
    await service._refresh_live(session, dest, stale_venue, demand, service.Outcome("matched"))
    await service._refresh_week(session, dest, stale_venue, demand, service.Outcome("matched"))
    assert (fake.count("forecast_new"), fake.count("live"), fake.count("forecast_refresh")) == (1, 1, 0)


async def test_unsupported_venues_stay_in_the_catalogue(client, session, fake):  # noqa: ANN001
    """BestTime having no data never removes or hides a ROVA venue (beach, waterfall, viewpoint, ...)."""
    fake.forecast = "unavailable"
    ids = [
        await _dest(session, "Quiet Beach", 15.40, 73.70, "beach"),
        await _dest(session, "Hidden Falls", 15.41, 73.71, "waterfall"),
        await _dest(session, "Cliff Viewpoint", 15.42, 73.72, "viewpoint"),
    ]
    for d in ids:
        item = (await _demand(client, d))["items"][0]
        assert item["status"] == "unavailable" and item["reason"] == "unsupported_venue"
    rows = await f.raw(session, "select status from destinations where id = any(:i)", i=ids)
    assert [r[0] for r in rows] == ["active"] * 3
    for d in ids:
        assert (await client.get(f"/api/v1/destinations/{d}")).status_code == 200
    r = await client.get("/api/v1/quiet-nearby", params={"lat": 15.41, "lon": 73.71})
    shown = {a["destination_id"] for a in r.json()["alternatives"]}
    assert {str(d) for d in ids} <= shown
    assert all(a["verification"] == "unverified" for a in r.json()["alternatives"] if a["destination_id"] in shown)


def test_quiet_nearby_enrichment_cannot_exceed_founder_cap() -> None:
    """Origin (forecast 2 + live 1) + at most 3 alternatives x 3 = 12 credits per uncached request."""
    import pydantic

    from app.core.config import Settings

    with pytest.raises(pydantic.ValidationError):
        Settings(besttime_quiet_nearby_max_enrichments=4)
    n = Settings().besttime_quiet_nearby_max_enrichments
    worst = credits.COSTS["forecast_new"].reserve + credits.COSTS["live"].reserve
    assert worst * (1 + n) <= 12


# --- Sprint 4: source selection, typical fallback, backoff, retry rule, Quiet Nearby limits ------------------------

VENUE = "ven_TEST_FORT_0001"
BBOX = {"bbox": "73.7,15.4,73.8,15.6"}


async def _read(client, did) -> dict:  # noqa: ANN001
    r = await client.get("/api/v1/crowds/conditions", params={"destination_id": str(did)})
    assert r.status_code == 200, r.text
    return r.json()["items"][0]


async def _set_week(session, value: int | None, venue_id: str = VENUE) -> None:  # noqa: ANN001
    """Expire the live reading and set every hour to `value` (None = closed now), whatever the wall clock."""
    venue = await session.get(BestTimeVenue, venue_id, populate_existing=True)
    hours: list[int | None] = [value] * 24
    if value is None:  # a day with no hourly values at all means "unknown", so keep the other hours open
        hours = [50] * 24
        hours[datetime.now(UTC).astimezone(read.zone(venue.timezone)).hour] = None
    week = {**venue.week, "days": [{**d, "hours": hours, "open_24h": False} for d in venue.week["days"]]}
    await session.execute(
        update(BestTimeVenue).where(BestTimeVenue.venue_id == venue_id).values(week=week, live_valid_until=None)
    )
    await session.commit()


async def _rova_row(session, did, basis: str) -> None:  # noqa: ANN001
    await session.execute(
        CrowdCondition.__table__.insert().values(
            destination_id=did,
            status="estimated",
            level="high",
            basis=basis,
            confidence="medium",
            as_of=datetime.now(UTC),
            valid_until=datetime.now(UTC) + timedelta(minutes=30),
        )
    )
    await session.commit()


def test_hour_window_is_the_local_clock_hour() -> None:
    london, india = read.zone("Europe/London"), read.zone("Asia/Kolkata")
    for now, start in (
        (datetime(2026, 10, 25, 0, 30, tzinfo=UTC), datetime(2026, 10, 25, 0, 0, tzinfo=UTC)),  # 01:30 BST
        (datetime(2026, 10, 25, 1, 30, tzinfo=UTC), datetime(2026, 10, 25, 1, 0, tzinfo=UTC)),  # 01:30 GMT
        (datetime(2026, 3, 29, 1, 15, tzinfo=UTC), datetime(2026, 3, 29, 1, 0, tzinfo=UTC)),  # spring forward
    ):
        assert read.hour_window(now, london) == (start, start + timedelta(hours=1))
    start, _ = read.hour_window(datetime(2026, 6, 1, 6, 45, tzinfo=UTC), india)
    assert start == datetime(2026, 6, 1, 6, 30, tzinfo=UTC)


def test_week_hour_unknown_closed_and_stale() -> None:
    now = datetime.now(UTC)

    def venue(hours, *, open_24h=False, age=1):  # noqa: ANN001, ANN202
        return BestTimeVenue(
            week={"days": [{"hours": hours, "open_24h": open_24h}] * 7},
            forecast_status="ok",
            timezone="UTC",
            week_fetched_at=now - timedelta(days=age),
        )

    closed_now: list[int | None] = [50] * 24
    closed_now[now.hour] = None
    assert read.week_hour(venue(closed_now), now).value is None
    assert read.week_hour(venue([0] * 24), now).value == 0
    assert read.week_hour(venue([None] * 24), now) is None
    assert read.week_hour(venue(closed_now, open_24h=True), now) is None
    assert read.week_hour(venue([50] * 24, age=36), now) is None


async def test_source_precedence(client, session, fake):  # noqa: ANN001
    did = await _dest(session)
    await _demand(client, did)
    await _rova_row(session, did, "rova_contributor_sample")
    assert (await _read(client, did))["basis"] == "provider_live"
    heat = (await client.get("/api/v1/crowds/heatmap", params=BBOX)).json()
    assert heat["cells"] == [] and [c["destination_id"] for c in heat["provider_cells"]] == [str(did)]
    await _set_week(session, 30)  # live expired: the contributor sample outranks the typical week
    item = await _read(client, did)
    assert item["basis"] == "rova_contributor_sample" and item["typical"] is None
    await session.execute(update(CrowdCondition).values(basis="authorized_source"))
    await session.commit()
    await _demand(client, did)
    assert (await _read(client, did))["basis"] == "authorized_source"
    heat = (await client.get("/api/v1/crowds/heatmap", params=BBOX)).json()
    assert len(heat["cells"]) == 1 and heat["provider_cells"] == []


async def test_cache_reads_serve_typical_and_typically_closed(client, session, fake):  # noqa: ANN001
    did = await _dest(session)
    await _demand(client, did)
    n = len(fake.calls)
    await _set_week(session, 30)
    item = await _read(client, did)
    assert (item["status"], item["level"], item["source"]) == ("unavailable", None, "besttime")
    assert item["typical"]["level"] == "low" and item["typical"]["relative_busyness"] == 30
    detail = (await client.get(f"/api/v1/destinations/{did}")).json()
    assert any(a["source_name"] == "BestTime.app" for a in detail["attributions"])
    await _set_week(session, None)
    item = await _read(client, did)
    assert item["reason"] == "typically_closed" and item["typical"] is None and item["valid_until"]
    assert len(fake.calls) == n
    # An unexpired provider reading wins over what the week says.
    await session.execute(update(BestTimeVenue).values(live_valid_until=datetime.now(UTC) + timedelta(minutes=10)))
    await session.commit()
    assert (await _read(client, did))["status"] == "estimated"


async def test_live_failure_backs_off_without_touching_the_cache(client, session, fake):  # noqa: ANN001
    did = await _dest(session)
    await _demand(client, did)
    await _set_week(session, 80)
    fake.live_mode = BestTimeError("timeout", "slow", charged=None)
    for _ in range(3):
        item = (await _demand(client, did))["items"][0]
        assert item["reason"] == "provider_outage" and item["typical"]["level"] == "high"
    assert fake.count("live") == 2  # the successful first one, then a single failed attempt


async def test_budget_exhaustion_serves_typical(client, session, fake, monkeypatch):  # noqa: ANN001
    did = await _dest(session)
    await _demand(client, did)
    await _set_week(session, 60)
    monkeypatch.setattr(get_settings(), "besttime_forecast_monthly_limit", 3)
    item = (await _demand(client, did))["items"][0]
    assert item["reason"] == "budget_limited" and item["typical"]["level"] == "moderate"
    assert fake.count("live") == 1


@pytest.mark.parametrize("state", ["ambiguous", "invalidated"])
async def test_rejected_match_retries_only_when_the_query_changes(client, session, fake, state):  # noqa: ANN001
    fake.forecast = "unavailable"
    did = await _dest(session)
    await _demand(client, did)
    await session.execute(update(BestTimeMapping).values(state=state, retry_after=datetime.now(UTC)))
    await session.commit()
    expected = "ambiguous_match" if state == "ambiguous" else "no_reliable_match"
    assert (await _demand(client, did))["items"][0]["reason"] == expected
    assert fake.count("forecast_new") == 1
    await f.raw(session, "update destinations set locality = 'Newtown' where id = :i", i=did)
    await session.commit()
    await _demand(client, did)
    assert fake.count("forecast_new") == 2


class PerVenueClient(FakeClient):
    """Every query matches its own provider venue."""

    async def forecast_new(self, q):  # noqa: ANN001, ANN201
        self.venue_override = {"name": q.name, "venue_id": f"ven_{q.name}"}
        return await super().forecast_new(q)


NAMES = ("Reis Magos", "Aguada", "Chapora", "Corjuem", "Cabo Rama")


async def _cluster(session) -> list[uuid.UUID]:  # noqa: ANN001
    return [await _dest(session, n, GOA[0] + 0.0003 * i, GOA[1]) for i, n in enumerate(NAMES)]


def _per_venue() -> PerVenueClient:
    client = PerVenueClient(delay=0)
    service.set_client(client)
    return client


async def _quiet(client, origin, **params):  # noqa: ANN001, ANN003, ANN201
    r = await client.get("/api/v1/quiet-nearby", params={"destination_id": str(origin), "fetch": "demand", **params})
    assert r.status_code == 200, r.text
    return r.json()


async def _reserved(session) -> int:  # noqa: ANN001
    return int(await session.scalar(select(func.coalesce(func.sum(BestTimeUsage.reserved_credits), 0))))


async def _next_hour(session) -> None:  # noqa: ANN001
    await session.execute(text("delete from besttime_inflight where key like 'qn:%'"))
    await session.commit()


async def test_quiet_nearby_stops_at_the_first_quiet_alternative(client, session, fake):  # noqa: ANN001
    fake = _per_venue()
    origin, *_ = await _cluster(session)
    body = await _quiet(client, origin, limit=2)
    assert (fake.count("forecast_new"), fake.count("live")) == (2, 2)
    assert body["availability"] == "available" and len(body["alternatives"]) == 2
    # The cache now has a verified alternative: a later hour spends nothing more on alternatives.
    await _next_hour(session)
    await _quiet(client, origin)
    assert len(fake.calls) == 4


async def test_quiet_nearby_fetch_cache_spends_and_writes_nothing(client, session, fake):  # noqa: ANN001
    origin, *_ = await _cluster(session)
    await _quiet(client, origin, fetch="cache")
    assert fake.calls == []
    for table in ("besttime_venue_mappings", "besttime_demand_daily", "besttime_inflight"):
        assert (await f.raw(session, f"select count(*) from {table}"))[0][0] == 0  # noqa: S608


async def test_quiet_nearby_hourly_cap_per_origin(client, session, fake):  # noqa: ANN001
    fake.forecast = "unavailable"
    fake.delay = 0.2
    origin = await _dest(session, "Origin Fort")
    for i in range(8):
        await _dest(session, f"Alt Fort {i}", GOA[0] + 0.01 * (i + 1), GOA[1])
    await asyncio.gather(_quiet(client, origin), _quiet(client, origin))
    await _quiet(client, origin)
    assert fake.count("forecast_new") == 4 and await _reserved(session) <= 12
    await _next_hour(session)
    await _quiet(client, origin)
    assert fake.count("forecast_new") == 7  # the origin is in cooldown; three more alternatives


async def test_quiet_nearby_runtime_credit_cap(client, session, fake, monkeypatch):  # noqa: ANN001
    monkeypatch.setattr(service, "QUIET_NEARBY_CREDIT_CAP", 4)
    _per_venue().live_mode = "unavailable"
    origin, *_ = await _cluster(session)
    await _quiet(client, origin)
    assert await _reserved(session) == 3  # origin only; an alternative's forecast would exceed the cap


async def test_quiet_nearby_closed_typical_order_and_backoff(client, session, fake):  # noqa: ANN001
    fake = _per_venue()
    origin, closed, usually_quiet, backed_off, unknown = await _cluster(session)
    for d in (closed, usually_quiet, backed_off):
        await _demand(client, d)
    await _set_week(session, None, f"ven_{NAMES[1]}")
    await _set_week(session, 20, f"ven_{NAMES[2]}")
    await _set_week(session, 90, f"ven_{NAMES[3]}")
    body = await _quiet(client, origin, fetch="cache")
    ids = [a["destination_id"] for a in body["alternatives"]]
    assert ids == [str(usually_quiet), str(unknown), str(backed_off)]
    assert body["alternatives"][0]["verification"] == "unverified"
    assert "Typically quiet" in body["alternatives"][0]["reasons"][0]["text"]
    # A recent failed live call for one candidate neither calls again nor stops the others.
    await session.execute(
        update(BestTimeUsage)
        .where(BestTimeUsage.provider_venue_id == f"ven_{NAMES[3]}", BestTimeUsage.operation == "live")
        .values(status="unknown", outcome="error_timeout")
    )
    await session.commit()
    n = len(fake.calls)
    dests = [await session.get(Destination, d) for d in (backed_off, unknown)]
    assert [d.id for d in await service.fetchable_live(session, dests)] == [unknown]
    await service.enrich(session, dests, service.Demand(trigger="quiet_nearby"), 3)
    assert fake.calls[n:] == [("forecast_new", NAMES[4]), ("live", f"ven_{NAMES[4]}")]
