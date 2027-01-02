"""Paid-lookup deduplication, concurrent refresh coordination and budget protection. The provider is a fake that
counts every call; `conftest.py` fails the test on any real network attempt."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select, update

from app.core.db import utcnow
from app.domains.crowds.besttime import service
from app.domains.crowds.besttime.client import BestTimeClient
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeMapping, BestTimeUsage, BestTimeVenue
from app.domains.crowds.besttime.types import BestTimeError, ForecastResult
from app.domains.crowds.models import CrowdCondition
from tests.besttime.test_service import BBOX, GOA, FakeClient, _demand, _dest, fake  # noqa: F401

QN = "/api/v1/quiet-nearby"
NEAR = (GOA[0] + 0.0003, GOA[1])  # about 33 m from GOA


async def _twins(session) -> tuple[uuid.UUID, uuid.UUID]:  # noqa: ANN001
    """Two catalogue rows for one real place."""
    return await _dest(session), await _dest(session, "Fort Test", *NEAR)


async def _charged(session) -> int:  # noqa: ANN001
    return int(await session.scalar(select(func.coalesce(func.sum(BestTimeUsage.charged_credits), 0))))


async def test_the_guard_blocks_and_records_a_real_client(besttime_network):  # noqa: ANN001
    real = BestTimeClient(
        private_key="pri_" + "a" * 32, public_key="pub_" + "b" * 32, base_url="https://besttime.app/api/v1", timeout_s=2
    )
    try:
        try:
            await real.live("ven_guard")
        except BestTimeError as err:
            assert err.kind == "network"
        else:
            raise AssertionError("the call was not blocked")
    finally:
        await real.aclose()
    assert set(besttime_network) == {"besttime.app"}  # the client retries a failed connection once
    besttime_network.clear()


async def test_concurrent_requests_for_duplicate_records_pay_for_one_lookup(client, session, fake):  # noqa: ANN001, F811
    fake.delay = 0.3
    a, b = await _twins(session)
    results = await asyncio.gather(*[_demand(client, d) for d in (a, b) * 10])
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)
    assert await _charged(session) == 3
    assert all(r["items"][0]["status"] == "estimated" for r in results)
    mappings = (await session.scalars(select(BestTimeMapping))).all()
    assert len(mappings) == 2 and {m.besttime_venue_id for m in mappings} == {"ven_TEST_FORT_0001"}


async def test_duplicate_record_takes_over_the_negative_answer(client, session, fake):  # noqa: ANN001, F811
    fake.forecast = "unavailable"
    a, b = await _twins(session)
    await _demand(client, a)
    item = (await _demand(client, b))["items"][0]
    assert item["status"] == "unavailable" and item["reason"] == "unsupported_venue"
    assert fake.count("forecast_new") == 1 and await _charged(session) == 1
    first = await session.get(BestTimeMapping, a, populate_existing=True)
    second = await session.get(BestTimeMapping, b, populate_existing=True)
    assert second.state == "unsupported" and second.retry_after == first.retry_after and second.attempts == 0


async def test_concurrent_duplicates_without_coverage_pay_once(client, session, fake):  # noqa: ANN001, F811
    fake.delay = 0.3
    fake.forecast = "unavailable"
    a, b = await _twins(session)
    results = await asyncio.gather(*[_demand(client, d) for d in (a, b) * 5])
    assert fake.count("forecast_new") == 1 and await _charged(session) == 1
    assert all(r["items"][0]["status"] == "unavailable" for r in results)


async def test_different_places_are_each_looked_up(client, session, fake):  # noqa: ANN001, F811
    fake.forecast = "unavailable"
    a = await _dest(session)
    neighbour = await _dest(session, "Lighthouse Museum", *NEAR, category="museum")
    namesake = await _dest(session, "Fort Test", GOA[0] + 0.1, GOA[1])  # same name, 11 km away
    for d in (a, neighbour, namesake):
        await _demand(client, d)
    assert fake.count("forecast_new") == 3


async def test_duplicate_waits_for_another_process_matching_the_place(session, fake, client):  # noqa: ANN001, F811
    a, b = await _twins(session)
    session.add(
        BestTimeInflight(key=f"match:{min(a, b)}", owner="other-process", expires_at=utcnow() + timedelta(seconds=30))
    )
    await session.commit()
    item = (await _demand(client, max(a, b)))["items"][0]
    assert item["status"] == "unavailable" and fake.calls == []


class NoNewWeek(FakeClient):
    async def forecast_refresh(self, venue_id):  # noqa: ANN001, ANN201
        self.calls.append(("forecast_refresh", venue_id))
        return ForecastResult("forecast_unavailable", None, None, 404, "no data", 10)


async def test_week_refresh_without_a_forecast_is_not_paid_for_again(client, session, fake):  # noqa: ANN001, F811
    provider = NoNewWeek()
    service.set_client(provider)
    did = await _dest(session)
    await _demand(client, did)
    await session.execute(update(BestTimeVenue).values(week_fetched_at=utcnow() - timedelta(days=20)))
    await session.commit()
    params = {"destination_id": str(did), "fetch": "demand"}
    for _ in range(3):
        week = (await client.get("/api/v1/crowds/typical-week", params=params)).json()
        assert week["status"] == "available" and len(week["days"]) == 7
    assert provider.count("forecast_refresh") == 1
    # Asked again once the cooldown has passed.
    await session.execute(update(BestTimeUsage).values(created_at=utcnow() - timedelta(days=31)))
    await session.commit()
    await client.get("/api/v1/crowds/typical-week", params=params)
    assert provider.count("forecast_refresh") == 2


async def test_current_source_reading_is_not_paid_over(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    await session.execute(
        CrowdCondition.__table__.insert().values(
            destination_id=did,
            status="observed",
            level="high",
            basis="authorized_source",
            confidence="high",
            as_of=utcnow(),
            valid_until=utcnow() + timedelta(minutes=30),
        )
    )
    await session.commit()
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "observed" and fake.calls == []
    await session.execute(update(CrowdCondition).values(valid_until=utcnow() - timedelta(seconds=1)))
    await session.commit()
    item = (await _demand(client, did))["items"][0]
    assert item["basis"] == "provider_live" and (fake.count("forecast_new"), fake.count("live")) == (1, 1)


async def test_expired_live_reading_is_never_served_as_live(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    alt = await _dest(session, "Other Fort", GOA[0] + 0.01, GOA[1])
    await _demand(client, did)
    await session.execute(update(BestTimeVenue).values(live_valid_until=datetime.now(UTC) - timedelta(seconds=1)))
    await session.commit()
    item = (await client.get("/api/v1/crowds/conditions", params={"destination_id": str(did)})).json()["items"][0]
    assert item["status"] == "unavailable" and item["level"] is None and item["basis"] is None
    heat = (await client.get("/api/v1/crowds/heatmap", params=BBOX)).json()
    assert heat["provider_cells"] == []
    quiet = (await client.get(QN, params={"destination_id": str(alt)})).json()
    assert [a["verification"] for a in quiet["alternatives"]] == ["unverified"]


async def test_browsing_imported_places_never_calls_the_provider(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    other = await _dest(session, "Other Fort", GOA[0] + 0.01, GOA[1])
    point = {"lat": GOA[0], "lon": GOA[1]}
    for path, params in (
        ("/api/v1/explore", point),
        ("/api/v1/destinations", point),
        ("/api/v1/search", {"q": "Fort"}),
        (f"/api/v1/destinations/{did}", {}),
        (f"/api/v1/destinations/{other}", {}),
        ("/api/v1/crowds/conditions", {"destination_id": str(did)}),
        ("/api/v1/crowds/typical-week", {"destination_id": str(did)}),
        ("/api/v1/crowds/heatmap", BBOX),
        (QN, {"destination_id": str(did)}),
        (QN, point),
    ):
        r = await client.get(path, params=params)
        assert r.status_code == 200, f"{path}: {r.status_code}"
    # A demand without a destination, or without a signed-in user, is answered from the cache as well.
    await client.get(QN, params={**point, "fetch": "demand"})
    del client.headers["Authorization"]
    await client.get(QN, params={"destination_id": str(did), "fetch": "demand"})
    assert fake.calls == []
    assert await session.scalar(select(func.count()).select_from(BestTimeUsage)) == 0


def test_only_the_crowd_routes_and_worker_can_start_paid_lookups():
    app = Path(__file__).resolve().parents[2] / "app"
    callers = {
        str(p.relative_to(app))
        for p in app.rglob("*.py")
        if any(call in p.read_text() for call in (".ensure_fresh(", ".enrich("))
    }
    assert callers == {"domains/crowds/router.py", "workers/tasks.py"}


async def test_quiet_nearby_answers_from_the_cache_when_enrichment_breaks(client, session, fake, monkeypatch):  # noqa: ANN001, F811
    origin = await _dest(session)
    alt = await _dest(session, "Other Fort", GOA[0] + 0.01, GOA[1])

    async def boom(*_a, **_k):  # noqa: ANN002, ANN003, ANN202
        raise RuntimeError("unexpected")

    monkeypatch.setattr(service, "ensure_fresh", boom)
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200, r.text
    assert [a["destination_id"] for a in r.json()["alternatives"]] == [str(alt)]
    assert fake.calls == []
    assert await session.scalar(select(func.count()).select_from(BestTimeInflight)) == 0  # the hour is free again
