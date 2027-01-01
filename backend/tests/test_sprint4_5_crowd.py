"""Sprint 4.5 Stage C and E gaps: Quiet Nearby guards, cache-only actions, source selection and the credit ledger.

Every provider call goes through the FakeClient test double; `no_network` fails the test if anything tries to open
a real HTTP connection. Mock billing says nothing about BestTime's real billing. Behaviour already covered by
tests/besttime/, test_sprint4_regressions.py and test_presence.py is not repeated here.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import func, select, text, update

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.domains.crowds.besttime import credits, service
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeMapping, BestTimeUsage, BestTimeVenue
from app.domains.crowds.besttime.types import BestTimeError
from app.domains.discovery.models import Destination
from tests.besttime.test_service import GOA, PerVenueClient, _demand, _dest
from tests.besttime.test_service import fake as provider_settings  # noqa: F401  (fixture)
from tests.conftest import sign_in
from tests.test_geofences import cell
from tests.test_geofences import venue as geo_venue
from tests.test_presence import adult, clock, counts, event, post, version_of  # noqa: F401

QN = "/api/v1/quiet-nearby"
CONDITIONS = "/api/v1/crowds/conditions"
BBOX = "73.7,15.4,73.8,15.6"
NAMES = ("Aguada", "Chapora", "Corjuem", "Cabo Rama", "Reis Magos", "Terekhol", "Nanus", "Alorna")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):  # noqa: ANN001, ANN201
    attempts: list[str] = []

    async def refuse(self, request):  # noqa: ANN001, ANN202
        attempts.append(request.url.host)
        raise AssertionError("external HTTP request attempted")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refuse)
    yield
    assert attempts == []


@pytest.fixture
def fake(provider_settings) -> PerVenueClient:  # noqa: ANN001, F811
    client = PerVenueClient(delay=0)
    service.set_client(client)
    return client


async def ledger(session) -> list[BestTimeUsage]:
    await session.rollback()
    return list((await session.scalars(select(BestTimeUsage).order_by(BestTimeUsage.id))).all())


async def reserved(session) -> int:
    await session.rollback()
    return int(await session.scalar(select(func.coalesce(func.sum(BestTimeUsage.reserved_credits), 0))))


async def charged(session) -> int:
    await session.rollback()
    return int(
        await session.scalar(
            select(
                func.coalesce(func.sum(func.coalesce(BestTimeUsage.charged_credits, BestTimeUsage.reserved_credits)), 0)
            )
        )
    )


async def cluster(session, n: int = 5, prefix: str = "") -> list:
    return [await _dest(session, prefix + NAMES[i], GOA[0] + 0.0003 * i, GOA[1]) for i in range(n)]


# --- Quiet Nearby guard: paid work needs a selected origin --------------------------------------------------------


async def test_explicit_demand_without_a_selected_origin_spends_nothing(client, session, fake):
    """Restores the direct test of the `origin is not None` guard: since contract 0.11.0 the earlier assertion sends
    no `fetch`, so it only exercises the cache default."""
    await cluster(session)
    r = await client.get(QN, params={"lat": GOA[0], "lon": GOA[1], "fetch": "demand"})
    assert r.status_code == 200 and r.json()["origin_destination_id"] is None
    assert all(a["verification"] == "unverified" for a in r.json()["alternatives"])
    assert fake.calls == [] and await ledger(session) == []
    for table in ("besttime_inflight", "besttime_demand_daily", "besttime_venue_mappings"):
        assert await session.scalar(text(f"select count(*) from {table}")) == 0  # noqa: S608


async def test_demand_is_bounded_by_provider_switch_and_per_ip_limit(client, session, fake, monkeypatch):
    origin, second = (await cluster(session, 2))[:2]
    monkeypatch.setattr(get_settings(), "besttime_enabled", False)
    assert (await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})).status_code == 200
    assert fake.calls == []
    monkeypatch.setattr(get_settings(), "besttime_enabled", True)
    monkeypatch.setattr(get_settings(), "besttime_ip_hourly_triggers", 1)
    await _demand(client, origin)
    calls = len(fake.calls)
    item = (await _demand(client, second))["items"][0]
    assert len(fake.calls) == calls and item["reason"] == "request_limited"


# --- Cache-only browsing ------------------------------------------------------------------------------------------


async def test_every_browsing_action_is_free(client, session, fake, clock):  # noqa: F811
    favourites = await cluster(session, 4)
    fence = await geo_venue(session, "Free Beach")
    user = await adult(client, "s45-free")
    for did in favourites:
        r = await client.put(f"/api/v1/wishlist/{did}", headers=user["headers"])
        assert r.status_code < 500
    near = {"lat": GOA[0], "lon": GOA[1]}
    actions: list[tuple[str, str, dict]] = [
        ("application launch", "/api/v1/environment", {}),
        ("explore", "/api/v1/explore", near),
        ("destination cards", "/api/v1/destinations", near),
        ("destination detail", f"/api/v1/destinations/{favourites[0]}", {}),
        ("nearby favourites", "/api/v1/wishlist", {}),
        ("map loading", "/api/v1/destinations", {"bbox": BBOX}),
        ("map movement", "/api/v1/destinations", {"bbox": "73.75,15.45,73.85,15.55"}),
        ("map crowd layer", CONDITIONS, {"bbox": BBOX}),
        ("map heatmap", "/api/v1/crowds/heatmap", {"bbox": BBOX}),
        ("city search", "/api/v1/search", {"q": "Aguada"}),
        ("typical week (cache)", "/api/v1/crowds/typical-week", {"destination_id": str(favourites[0])}),
        *(("carousel prefetch without fetch", QN, {"destination_id": str(d)}) for d in favourites),
        ("quiet nearby cache", QN, {"destination_id": str(favourites[0]), "fetch": "cache"}),
    ]
    for name, url, params in actions:
        r = await client.get(url, params=params, headers=user["headers"])
        assert r.status_code == 200, (name, r.status_code, r.text[:200])
    await cell(client)
    version = await version_of(session, fence)
    for _ in range(2):  # confirmation, then heartbeat
        await post(client, user, event(fence, version, clock.window()))
        clock.advance(1800)
    assert (await counts(session))[0] == 1
    assert fake.calls == [] and await ledger(session) == []
    assert await session.scalar(select(func.count()).select_from(BestTimeInflight)) == 0


# --- Source selection matrix --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("live", "typical", "status", "basis", "has_typical"),
    [
        ("fresh", "valid", "estimated", "provider_live", False),
        ("fresh", "missing", "estimated", "provider_live", False),
        ("expired", "valid", "unavailable", None, True),
        ("expired", "missing", "unavailable", None, False),
        ("expired", "stale", "unavailable", None, False),
    ],
)
async def test_source_selection_matrix(client, session, fake, live, typical, status, basis, has_typical):
    did = await _dest(session, "Matrix Fort")
    await _demand(client, did)
    venue = await session.get(BestTimeVenue, "ven_Matrix Fort")
    values: dict = {}
    if live == "expired":
        values["live_valid_until"] = datetime.now(UTC) - timedelta(seconds=1)
    if typical == "missing":
        values["week"] = None
    if typical == "stale":
        values["week_fetched_at"] = venue.week_fetched_at - timedelta(days=36)
    if values:
        await session.execute(update(BestTimeVenue).values(**values))
        await session.commit()
    spent = await charged(session)
    item = (await client.get(CONDITIONS, params={"destination_id": str(did)})).json()["items"][0]
    assert item["status"] == status, item
    if basis:
        assert item["basis"] == basis and item["level"] is not None
    else:
        assert item["level"] is None  # missing data is never reported as quiet
    assert (item.get("typical") is not None) is has_typical, item
    assert await charged(session) == spent


async def test_unsupported_alternatives_stay_within_three_slots_and_twelve_credits(client, session, fake):
    fake.forecast = "unavailable"
    origin, *_ = await cluster(session, 8)
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    body = r.json()
    assert body["availability"] == "unverified_only" and body["origin_crowd"]["level"] is None
    assert fake.count("forecast_new") == 4  # origin and three alternatives
    assert await reserved(session) <= 12 and await charged(session) == 4  # mock: one credit per unavailable forecast


async def test_alternative_beyond_the_radius_is_not_offered(client, session, fake):
    origin = await _dest(session, "Radius Origin")
    far = await _dest(session, "Radius Far", GOA[0] + 0.3, GOA[1])  # about 33 km
    r = await client.get(QN, params={"destination_id": str(origin), "radius_m": 5000, "fetch": "demand"})
    assert r.json()["availability"] == "no_candidates"
    assert str(far) not in r.text


@pytest.mark.parametrize("kind", ["timeout", "server", "rate_limited", "malformed"])
async def test_retrying_quiet_nearby_during_provider_failure_cannot_exceed_the_cap(client, session, fake, kind):
    charged_flag = None if kind in ("timeout", "malformed") else False
    error = BestTimeError(kind, "synthetic", charged=charged_flag)
    fake.forecast = error
    origin, *_ = await cluster(session, 8)
    for _ in range(6):
        service.circuit.reset()  # a second process or a restarted one has a closed circuit
        r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
        assert r.status_code == 200 and r.json()["alternatives"]
    assert await reserved(session) <= 12
    assert await charged(session) == (0 if charged_flag is False else await reserved(session))


async def test_concurrent_origins_cannot_exceed_the_global_budget(client, session, fake, monkeypatch):
    monkeypatch.setattr(get_settings(), "besttime_forecast_daily_limit", 20)
    origins = [await _dest(session, n, GOA[0] + 0.1 * i, GOA[1]) for i, n in enumerate(NAMES[:6])]
    for i, _ in enumerate(origins):
        for j in range(3):
            await _dest(session, f"{NAMES[i]} Alt {NAMES[j + 1]}", GOA[0] + 0.1 * i + 0.0003 * (j + 1), GOA[1])
    fake.live_mode = "unavailable"
    fake.delay = 0.05
    responses = await asyncio.gather(
        *(client.get(QN, params={"destination_id": str(o), "radius_m": 2000, "fetch": "demand"}) for o in origins)
    )
    assert all(r.status_code == 200 for r in responses)
    assert 0 < await reserved(session) <= 20


# --- Credit ledger: exhaustion, cancellation, restart, recovery ----------------------------------------------------


@pytest.mark.parametrize(
    ("setting", "scope"),
    [
        ("besttime_forecast_daily_limit", "day.forecast"),
        ("besttime_forecast_monthly_limit", "month.forecast"),
        ("besttime_total_monthly_limit", "month.total"),
    ],
)
async def test_each_limit_holds_under_concurrent_reservations(session, fake, monkeypatch, setting, scope):
    monkeypatch.setattr(get_settings(), setting, 5)

    async def one() -> str:
        async with get_sessionmaker()() as s:
            try:
                await credits.reserve(s, "live", trigger="destination_view")
                return "ok"
            except credits.BudgetExceeded as exc:
                return exc.scope

    results = await asyncio.gather(*(one() for _ in range(25)))
    assert results.count("ok") == 5 and set(results) == {"ok", scope}
    assert await reserved(session) == 5


async def _run_demand(dest_id) -> None:  # noqa: ANN001
    async with get_sessionmaker()() as s:
        dest = await s.get(Destination, dest_id)
        await service.ensure_fresh(s, dest, service.Demand(trigger="destination_view"))


async def test_cancellation_during_retrieval_keeps_the_charge_and_frees_the_marker(client, session, fake):
    did = await _dest(session, "Cancel Fort")
    fake.delay = 5
    task = asyncio.create_task(_run_demand(did))
    while not fake.calls:  # noqa: ASYNC110
        await asyncio.sleep(0.02)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    [row] = await ledger(session)
    assert (row.status, row.reserved_credits, row.charged_credits) == ("unknown", 2, 2)
    assert await session.scalar(select(func.count()).select_from(BestTimeInflight)) == 0


async def test_restart_keeps_open_reservations_counted_and_recovers(client, session, fake, monkeypatch):
    monkeypatch.setattr(get_settings(), "besttime_forecast_daily_limit", 2)
    async with get_sessionmaker()() as s:  # a process that died between reserving and completing
        await credits.reserve(s, "forecast_new", trigger="destination_view")
    service.reset_state()
    did = await _dest(session, "Restart Fort")
    item = (await _demand(client, did))["items"][0]
    assert item["reason"] == "budget_limited" and fake.calls == []
    assert await credits.expire_stale(session, datetime.now(UTC) + timedelta(minutes=11)) == 1
    [row] = await ledger(session)
    assert (row.status, row.charged_credits) == ("unknown", 2) and await charged(session) == 2


async def test_timeout_is_charged_and_the_venue_is_held_until_reconciled(client, session, fake):
    fake.forecast = BestTimeError("timeout", "synthetic", charged=None)
    did = await _dest(session, "Recover Fort")
    await _demand(client, did)
    await _demand(client, did)  # inside the cooldown
    assert fake.count("forecast_new") == 1 and await charged(session) == 2
    fake.forecast = "ok"
    await session.execute(update(BestTimeMapping).values(retry_after=datetime.now(UTC) - timedelta(seconds=1)))
    await session.commit()
    item = (await _demand(client, did))["items"][0]  # the charge is undetermined, so the cooldown is not enough
    assert item["status"] == "unavailable" and fake.count("forecast_new") == 1 and await charged(session) == 2
    [row] = await ledger(session)
    assert await credits.resolve(session, row.id, 2, datetime.now(UTC) + timedelta(minutes=11))
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "estimated" and fake.count("forecast_new") == 2
    assert [r.status for r in await ledger(session)] == ["completed", "completed", "completed"]


async def test_cached_reading_is_shared_by_two_accounts_and_attributed(client, session, fake):
    did = await _dest(session, "Shared Fort")
    first, second = await sign_in(client, "s45-a"), await sign_in(client, "s45-b")
    a = await _demand(client, did, headers=first["headers"])
    calls = len(fake.calls)
    b = await _demand(client, did, headers=second["headers"])
    assert len(fake.calls) == calls and a["items"] == b["items"]
    assert [x["source_name"] for x in b["attributions"]] == ["BestTime.app"]
