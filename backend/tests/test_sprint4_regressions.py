"""Sprint 4 regressions (task section 18 A to D) against the frozen contract 0.10.0 (CONTRACT_FREEZE.md).

Every provider call goes through PerVenueClient, a FakeClient that counts calls and gives each queried name its own
provider venue. All synthetic venues share one provider point, so destinations are placed within metres of it.
The real BestTime client is never constructed, and no test reads or writes the development database.

Existing coverage is referenced, not duplicated: the 100-way concurrent demand
(test_service.test_hundred_concurrent_requests_one_upstream_call), closed and typical Quiet Nearby ordering and the
ambiguous/invalidated retry rule (test_service), community threshold and withdrawal (test_presence.py), and geofence
cells (test_geofences.py).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import event as sa_event
from sqlalchemy import func, select, update

from app.core import refcache
from app.core.config import Settings, get_settings
from app.core.db import get_engine
from app.domains.crowds.besttime import credits, read, service
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeMapping, BestTimeUsage, BestTimeVenue
from app.domains.crowds.besttime.types import BestTimeError
from app.domains.discovery.models import Destination
from tests.besttime.test_service import GOA, PerVenueClient, _demand, _dest
from tests.besttime.test_service import fake as provider_settings  # noqa: F401  (fixture)
from tests.test_geofences import cell
from tests.test_geofences import venue as geo_venue
from tests.test_presence import URL as PRESENCE_URL  # noqa: N811
from tests.test_presence import adult, clock, counts, event, post, version_of  # noqa: F401

BBOX = "73.7,15.4,73.8,15.6"
QN = "/api/v1/quiet-nearby"
CONDITIONS = "/api/v1/crowds/conditions"
ALTS = ("Aguada", "Chapora", "Corjuem", "Cabo Rama", "Reis Magos", "Terekhol", "Nanus", "Alorna")


async def spent(session) -> int:
    """Credits on the shared ledger: charged, or reserved while still in flight."""
    total = await session.scalar(
        select(func.coalesce(func.sum(func.coalesce(BestTimeUsage.charged_credits, BestTimeUsage.reserved_credits)), 0))
    )
    return int(total)


@pytest.fixture
def fake(provider_settings) -> PerVenueClient:  # noqa: ANN001, F811
    client = PerVenueClient(delay=0)
    service.set_client(client)
    return client


# --- Section 18 A: source selection -------------------------------------------------------------------------------


async def test_fresh_live_reading_is_live_and_never_carries_typical(client, session, fake):
    did = await _dest(session, "Live Fort")
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "estimated" and item["basis"] == "provider_live" and item["source"] == "besttime"
    assert item.get("typical") is None


async def test_typical_week_is_labelled_typical_and_never_live(client, session, fake):
    fake.live_mode = "unavailable"
    did = await _dest(session, "Typical Fort")
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "unavailable" and item["level"] is None
    assert item["basis"] != "provider_live"
    typical = item["typical"]
    assert typical is not None and typical["level"] in {"low", "moderate", "high"}
    assert 1 <= typical["relative_busyness"] <= 100
    assert {"level", "relative_busyness", "hour_start", "valid_until", "retrieved_at"} <= set(typical)


async def test_expired_live_reading_is_not_shown_as_live(client, session, fake):
    did = await _dest(session, "Expired Fort")
    await _demand(client, did)
    await session.execute(update(BestTimeVenue).values(live_valid_until=datetime.now(UTC) - timedelta(minutes=5)))
    await session.commit()
    item = (await client.get(CONDITIONS, params={"destination_id": str(did)})).json()["items"][0]
    assert item["status"] != "estimated" and item["basis"] != "provider_live"
    assert fake.count("live") == 1  # reading only; the cache read does not call the provider


async def test_unknown_stays_unknown(client, session, fake):
    fake.forecast = "unavailable"
    did = await _dest(session, "Unknown Fort")
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "unavailable" and item["level"] is None and item.get("typical") is None
    assert item["reason"] in {"unsupported_venue", "no_recent_data"}


async def test_closed_hour_in_the_cached_week_is_usually_closed_and_makes_no_live_call(client, session, fake):
    did = await _dest(session, "Closed Week Fort")
    await _demand(client, did)
    venue = await session.get(BestTimeVenue, "ven_Closed Week Fort", populate_existing=True)
    now_local = datetime.now(UTC).astimezone(ZoneInfo("Asia/Kolkata"))
    week = venue.week
    week["days"][now_local.weekday()]["hours"][now_local.hour] = None  # the representation used by test_service
    await session.execute(update(BestTimeVenue).values(week=week, live_valid_until=None))
    await session.commit()
    item = (await _demand(client, did))["items"][0]
    assert item["status"] == "unavailable" and item["reason"] == "typically_closed"
    assert item.get("typical") is None
    assert fake.count("live") == 1


async def test_incorrect_match_gives_no_crowd_claim(client, session, fake):
    did = await _dest(session, "Invalid Fort")
    await _demand(client, did)
    await session.execute(
        update(BestTimeMapping)
        .where(BestTimeMapping.destination_id == did)
        .values(state="invalidated", besttime_venue_id=None)
    )
    await session.commit()
    item = (await client.get(CONDITIONS, params={"destination_id": str(did)})).json()["items"][0]
    assert item["status"] == "unavailable" and item["level"] is None and item.get("typical") is None
    assert item["basis"] != "provider_live"


async def test_failed_live_call_is_not_repeated_within_the_backoff(client, session, fake):
    fake.live_mode = BestTimeError("timeout", "slow", charged=None)
    did = await _dest(session, "Backoff Fort")
    await _demand(client, did)
    assert fake.count("live") == 1
    fake.live_mode = "ok"
    await _demand(client, did)  # inside the 30-minute backoff: no new live request
    assert fake.count("live") == 1


async def test_unsupported_venue_is_cached_and_stays_discoverable(client, session, fake):
    fake.forecast = "unavailable"
    did = await _dest(session, "Negative Fort")
    for _ in range(3):
        await _demand(client, did)
    assert fake.count("forecast_new") == 1
    r = await client.get("/api/v1/destinations", params={"lat": GOA[0], "lon": GOA[1], "radius_m": 5000})
    assert str(did) in r.text


# --- Section 18 B: credit protection (all provider requests mocked) -----------------------------------------------


async def test_launch_explore_and_map_browsing_consume_zero_credits(client, session, fake):
    did = await _dest(session, "Browse Fort")
    await _dest(session, "Browse Beach", GOA[0] + 0.0003, GOA[1], "beach")
    assert (await client.get("/api/v1/explore", params={"lat": GOA[0], "lon": GOA[1]})).status_code == 200
    r = await client.get("/api/v1/destinations", params={"lat": GOA[0], "lon": GOA[1], "radius_m": 5000})
    assert r.status_code == 200
    assert (await client.get(f"/api/v1/destinations/{did}")).status_code == 200
    assert (await client.get(CONDITIONS, params={"bbox": BBOX})).status_code == 200
    assert (await client.get("/api/v1/crowds/heatmap", params={"bbox": BBOX})).status_code == 200
    assert (await client.get(CONDITIONS, params={"destination_id": str(did)})).status_code == 200
    assert fake.calls == [] and await spent(session) == 0


async def test_geofence_registration_heartbeats_and_expiry_consume_zero_credits(client, session, fake, clock):  # noqa: F811
    v = await geo_venue(session, "Geo Beach")
    await cell(client)  # regional geofence registration
    user = await adult(client, "s4-geo-user")
    version = await version_of(session, v)
    await post(client, user, event(v, version, clock.window()))
    for _ in range(2):  # best-effort heartbeats; the second and third must not add contributors
        clock.advance(1800)
        await post(client, user, event(v, version, clock.window()))
    assert (await counts(session))[0] == 1
    clock.advance(3600)  # past the 45-minute expiry
    body = (await client.get(PRESENCE_URL, params={"destination_id": str(v)})).json()
    assert body["status"] == "insufficient_data"
    assert fake.calls == [] and await spent(session) == 0


async def test_repeated_destination_views_reuse_the_shared_cache(client, session, fake):
    did = await _dest(session, "Repeat Fort")
    for _ in range(5):
        await _demand(client, did)
    assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)


async def test_global_budget_exhaustion_blocks_retrieval_and_keeps_cached_reads(client, session, fake, monkeypatch):
    cached = await _dest(session, "Budget Cached")
    await _demand(client, cached)
    cold = await _dest(session, "Budget Cold", GOA[0] + 0.0006, GOA[1])
    monkeypatch.setattr(get_settings(), "besttime_forecast_daily_limit", 0)
    monkeypatch.setattr(get_settings(), "besttime_forecast_monthly_limit", 0)
    calls = len(fake.calls)
    item = (await _demand(client, cold))["items"][0]
    assert item["status"] == "unavailable" and item["reason"] == "budget_limited"
    assert (await client.get(CONDITIONS, params={"destination_id": str(cached)})).json()["items"][0][
        "status"
    ] == "estimated"
    assert len(fake.calls) == calls


async def test_normal_flows_never_use_query_credits(client, session, fake):
    did = await _dest(session, "Query Fort")
    await _demand(client, did)
    await client.get(CONDITIONS, params={"destination_id": str(did)})
    await client.get(QN, params={"destination_id": str(did), "fetch": "demand"})
    rows = (await session.scalars(select(BestTimeUsage))).all()
    assert rows and all(r.bucket == "forecast" for r in rows)
    assert {op for op, _ in fake.calls} <= {"forecast_new", "forecast_refresh", "live"}


# --- Section 18 C: community presence ----------------------------------------------------------------------------


async def test_community_presence_is_hidden_by_default_and_never_a_total(client, session):  # noqa: ANN001
    assert Settings().presence_public_enabled is False
    d = await geo_venue(session, "Presence Venue")
    r = await client.get(PRESENCE_URL, params={"destination_id": str(d)})
    body = r.json()
    assert r.status_code == 200
    assert body["status"] == "insufficient_data" and body["reason"] == "display_disabled"
    assert body["contributor_band"] is None
    assert not {"count", "contributors", "estimated_visitors", "total", "headcount"} & set(body)


# --- Section 18 D: Quiet Nearby ----------------------------------------------------------------------------------


async def test_cache_only_quiet_nearby_makes_no_provider_call(client, session, fake):
    origin = await _dest(session, "QN Origin")
    await _dest(session, "QN Alt", GOA[0] + 0.0003, GOA[1])
    before = len(fake.calls)
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "cache"})
    assert r.status_code == 200
    assert len(fake.calls) == before and await spent(session) == 0


async def test_cached_low_alternative_is_used_before_any_enrichment(client, session, fake):
    alt = await _dest(session, "Cached Alt", GOA[0] + 0.0003, GOA[1])
    await _demand(client, alt)
    origin = await _dest(session, "Cold Origin")
    live0, forecast0 = fake.count("live"), fake.count("forecast_new")
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200
    # Only the origin may be fetched. Each alternative enrichment would add one forecast and one live call.
    assert fake.count("forecast_new") - forecast0 <= 1 and fake.count("live") - live0 <= 1
    alts = {a["destination_id"]: a for a in r.json()["alternatives"]}
    assert alts[str(alt)]["verification"] == "verified_low"


async def test_quiet_nearby_enrichment_stops_at_three_alternatives_and_twelve_credits(client, session, fake):
    origin = await _dest(session, "Cap Origin")
    await _demand(client, origin)  # origin already cached, so this request only spends on alternatives
    for i in range(8):
        await _dest(session, ALTS[i], GOA[0] + 0.0003 * (i + 1), GOA[1])
    fake.live_mode = "unavailable"  # alternatives answer without a reading: not verified, no early stop
    forecast0, before = fake.count("forecast_new"), await spent(session)
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200
    assert fake.count("forecast_new") - forecast0 == get_settings().besttime_quiet_nearby_max_enrichments
    assert await spent(session) - before <= 12


async def test_concurrent_quiet_nearby_requests_for_one_origin_reserve_at_most_twelve(client, session, fake):
    origin = await _dest(session, "Race Origin")
    for i in range(8):
        await _dest(session, ALTS[i], GOA[0] + 0.0003 * (i + 1), GOA[1])
    fake.live_mode = "unavailable"
    fake.delay = 0.2
    before = await spent(session)
    responses = await asyncio.gather(
        *(client.get(QN, params={"destination_id": str(origin), "fetch": "demand"}) for _ in range(2))
    )
    assert all(r.status_code == 200 for r in responses)
    assert await spent(session) - before <= 12


async def test_second_quiet_nearby_request_in_the_same_hour_is_cache_only(client, session, fake):
    origin = await _dest(session, "Hour Origin")
    for i in range(4):
        await _dest(session, ALTS[i], GOA[0] + 0.0003 * (i + 1), GOA[1])
    fake.live_mode = "unavailable"
    await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    calls, credits = len(fake.calls), await spent(session)
    second = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    assert second.status_code == 200
    assert len(fake.calls) == calls and await spent(session) == credits


async def test_unknown_alternatives_are_never_ranked_as_verified(client, session, fake):
    origin = await _dest(session, "Unknown Origin")
    alt = await _dest(session, "Unknown Alt", GOA[0] + 0.0003, GOA[1])
    fake.live_mode = "unavailable"
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    alts = {a["destination_id"]: a for a in r.json()["alternatives"]}
    assert alts[str(alt)]["verification"] == "unverified"


async def test_quiet_nearby_still_lists_alternatives_when_besttime_is_down(client, session, fake):
    fake.forecast = BestTimeError("server", "boom", http_status=503, charged=False)
    for i in range(3):
        await _dest(session, ALTS[i], GOA[0] + 0.0003 * (i + 1), GOA[1])
    r = await client.get(QN, params={"lat": GOA[0], "lon": GOA[1]})
    assert r.status_code == 200
    assert len(r.json()["alternatives"]) >= 3
    assert all(a["verification"] == "unverified" for a in r.json()["alternatives"])


async def test_quiet_nearby_without_candidates_reports_no_candidates(client, session, fake):
    origin = await _dest(session, "Lonely Origin")
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "cache"})
    body = r.json()
    assert r.status_code == 200 and body["alternatives"] == []
    assert body["availability"] == "no_candidates"


async def test_quiet_nearby_query_count_does_not_grow_with_the_number_of_alternatives(client, session, fake):
    origin = await _dest(session, "Query Origin")
    await _dest(session, ALTS[0], GOA[0] + 0.0003, GOA[1])
    statements: list[str] = []

    def record(conn, cursor, statement, *args):  # noqa: ANN001, ANN002
        statements.append(statement)

    async def queries(expected: int) -> int:
        statements.clear()
        r = await client.get(QN, params={"destination_id": str(origin), "fetch": "cache"})
        assert len(r.json()["alternatives"]) == expected
        return len(statements)

    await refcache.cache.snapshot(session)  # steady state: reference data is cached per process (refcache.py)
    sa_event.listen(get_engine().sync_engine, "before_cursor_execute", record)
    try:
        one = await queries(1)
        for i in range(1, 8):
            await _dest(session, ALTS[i], GOA[0] + 0.0003 * (i + 1), GOA[1])
        assert await queries(8) == one
    finally:
        sa_event.remove(get_engine().sync_engine, "before_cursor_execute", record)


async def test_empty_cache_quiet_nearby_query_count_is_bounded(client, session, fake):
    """Worst case: nothing cached, origin plus three alternatives each matched and read live, all 12 credits. Most of
    the statements are the per-call ledger, budget and single-flight writes (QUERY_ANALYSIS in the Sprint 4 records)."""
    fake.live_mode = "unavailable"  # no early stop
    origin = await _dest(session, "Bound Origin")
    for i in range(8):
        await _dest(session, ALTS[i], GOA[0] + 0.0003 * (i + 1), GOA[1])
    statements: list[str] = []

    def record(conn, cursor, statement, *args):  # noqa: ANN001, ANN002
        statements.append(statement)

    await refcache.cache.snapshot(session)  # steady state: reference data is cached per process (refcache.py)
    sa_event.listen(get_engine().sync_engine, "before_cursor_execute", record)
    try:
        r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    finally:
        sa_event.remove(get_engine().sync_engine, "before_cursor_execute", record)
    assert r.status_code == 200
    assert len(fake.calls) == 8 and await spent(session) == 12
    # 162 before the follow-up optimisation, then 115. The 20 added since: 4 to authenticate the caller (paid demand
    # needs one) and 16 unresolved-call checks (before the abuse limit and again under the lock, for each paid call).
    # Persistent paid-trigger counting (DEF-02, PostgreSQL instead of per-process memory) adds exactly three statements
    # per paid call: SAVEPOINT, one upsert for the account and address counters together, RELEASE. Everything else is
    # still held to the previous bound of 135.
    counted = [q for q in statements if "trigger_counters" in q]
    assert len(counted) == 8
    assert sum(q.startswith(("SAVEPOINT", "RELEASE SAVEPOINT")) for q in statements) == 16
    # The shared circuit check (batch 2) adds one indexed ledger read per paid call.
    circuit_reads = [q for q in statements if q.lstrip().startswith("SELECT besttime_usage.outcome")]
    assert len(circuit_reads) == 8
    # The global in-flight check (batch 2) adds one count under the ledger lock per reservation.
    in_flight = [q for q in statements if q.lstrip().startswith("SELECT count(*) AS count_1 \nFROM besttime_usage")]
    assert len(in_flight) == 8, len(in_flight)
    assert len(statements) - 3 * len(counted) - len(circuit_reads) - len(in_flight) <= 135
    # The budget is still checked under the ledger lock, once per paid call.
    assert sum("pg_advisory_xact_lock" in q for q in statements) == 8


async def test_alias_lookup_is_one_query_however_many_mapped_neighbours_there_are(client, session, fake):
    for i in range(5):
        await _demand(client, await _dest(session, ALTS[i], GOA[0] + 0.0003 * (i + 1), GOA[1]))
    new = await session.get(Destination, await _dest(session, "Alias Probe"))
    statements: list[str] = []

    def record(conn, cursor, statement, *args):  # noqa: ANN001, ANN002
        statements.append(statement)

    sa_event.listen(get_engine().sync_engine, "before_cursor_execute", record)
    try:
        assert not await service.reuse_alias_mapping(session, new, {new.id: GOA})
    finally:
        sa_event.remove(get_engine().sync_engine, "before_cursor_execute", record)
    assert len(statements) == 1


async def test_budget_state_separates_today_from_the_rest_of_the_month(session):
    now = datetime(2026, 3, 15, 12, tzinfo=UTC)
    for age, reserved, charged in (
        (timedelta(hours=1), 2, None),
        (timedelta(days=3), 2, 1),
        (timedelta(days=20), 2, 2),
    ):
        session.add(
            BestTimeUsage(
                operation="live",
                bucket="forecast",
                trigger="test",
                status="completed",
                reserved_credits=reserved,
                charged_credits=charged,
                created_at=now - age,
            )
        )
    await session.commit()
    state = await credits.budget_state(session, now)
    assert state["day"]["forecast"]["used"] == 2 and state["day"]["query"]["used"] == 0
    assert state["month"]["forecast"]["used"] == 3 and state["month"]["total"]["used"] == 3


async def test_typical_alternative_is_never_compared_with_a_live_origin(client, session, fake):
    origin = await _dest(session, "Live Origin")
    alt = await _dest(session, ALTS[0], GOA[0] + 0.0003, GOA[1])
    await _demand(client, alt)
    await session.execute(update(BestTimeVenue).values(live_valid_until=None))
    await session.commit()
    await _demand(client, origin)
    body = (await client.get(QN, params={"destination_id": str(origin), "fetch": "cache"})).json()
    (only,) = body["alternatives"]
    assert only["destination_id"] == str(alt) and only["verification"] == "unverified"
    assert only["crowd"]["typical"] is not None and only["crowd"]["level"] is None
    assert "less_crowded" not in {r["code"] for r in only["reasons"]}


async def test_quiet_nearby_may_enrich_again_once_the_hourly_marker_expires(client, session, fake):
    origin = await _dest(session, "Window Origin")
    for i in range(8):
        await _dest(session, ALTS[i], GOA[0] + 0.0003 * (i + 1), GOA[1])
    fake.live_mode = "unavailable"
    params = {"destination_id": str(origin), "fetch": "demand"}
    before_request = datetime.now(UTC)
    await client.get(QN, params=params)
    marker = await session.scalar(select(BestTimeInflight).where(BestTimeInflight.key.like("qn:%")))
    _, hour_end = read.hour_window(before_request, ZoneInfo("Asia/Kolkata"))
    assert abs((marker.expires_at - hour_end).total_seconds()) < 5
    calls = fake.count("forecast_new")
    await session.execute(update(BestTimeInflight).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    await session.commit()
    await client.get(QN, params=params)
    assert fake.count("forecast_new") == calls + get_settings().besttime_quiet_nearby_max_enrichments


async def test_omitted_fetch_is_cache_only_on_conditions_and_typical_week(client, session, fake):
    """A client that does not know `fetch` cannot spend on these reads. Quiet Nearby is covered below."""
    did = await _dest(session, "Default Fort")
    for url in (CONDITIONS, "/api/v1/crowds/typical-week"):
        assert (await client.get(url, params={"destination_id": str(did)})).status_code == 200
    assert (await client.get(CONDITIONS, params={"bbox": BBOX})).status_code == 200
    assert fake.calls == [] and await spent(session) == 0


async def test_old_carousel_prefetch_without_fetch_consumes_no_credits(client, session, fake):
    """Android builds older than Sprint 4 call Quiet Nearby once per carousel favourite and never send `fetch`."""
    favourites = [await _dest(session, name, GOA[0] + 0.0003 * i, GOA[1]) for i, name in enumerate(ALTS[:4])]
    for did in favourites:
        assert (await client.get(QN, params={"destination_id": str(did)})).status_code == 200
    assert fake.calls == [] and await spent(session) == 0
    # No hourly claim either, so the prefetch cannot block a later explicit request.
    assert await session.scalar(select(BestTimeInflight).limit(1)) is None
    r = await client.get(QN, params={"destination_id": str(favourites[0]), "fetch": "demand"})
    assert r.status_code == 200 and fake.calls and await spent(session) > 0


async def test_unknown_fetch_value_is_rejected(client, session, fake):
    origin = await _dest(session, "Fetch Origin")
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "poll"})
    assert r.status_code == 422 and r.json()["code"] == "validation_failed"
    assert fake.calls == []


def test_unvalidated_unavailable_condition_equals_the_validated_model():
    """engine.unavailable() skips validation (batch 3); it must serialise exactly like the validated model."""
    import uuid as _uuid

    from app.domains.crowds import engine as crowd_engine
    from app.domains.crowds.schemas import CrowdCondition as ConditionOut

    d = _uuid.uuid4()
    fast = crowd_engine.unavailable(d, "stale")
    checked = ConditionOut(
        destination_id=d,
        status="unavailable",
        level=None,
        basis=None,
        estimated_visitors=None,
        confidence=None,
        reason="stale",
        as_of=None,
        valid_until=None,
    )
    assert fast.model_dump(mode="json") == checked.model_dump(mode="json")
    assert set(fast.model_dump()) == set(ConditionOut.model_fields)
