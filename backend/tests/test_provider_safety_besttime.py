"""Batch 3 paid-provider safety. BestTime is replaced by counting test doubles (or the real adapter over an in-memory
transport); a network guard refuses every non-loopback connection and fails the test that tried one.

Set ROVA_PROVIDER_SAFETY_REPORT=<path> to write the results as JSON (tests/fixtures/integration/evidence.py)."""

# ruff: noqa: F811  (imported pytest fixtures are named again as test parameters)

from __future__ import annotations

import asyncio
import uuid
from collections import Counter
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds.besttime import matching, service
from app.domains.crowds.besttime.client import BestTimeClient
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeMapping, BestTimeUsage, BestTimeVenue
from app.domains.crowds.besttime.types import BestTimeError
from app.domains.discovery.models import Destination
from app.domains.discovery.venues import hygiene
from app.workers import tasks
from tests import factories as f
from tests.besttime.test_service import GOA, PerVenueClient, _demand, _dest, fake  # noqa: F401  (fixture)
from tests.conftest import sign_in
from tests.fixtures.integration.api import get
from tests.fixtures.integration.evidence import Evidence, evidence  # noqa: F401  (fixture)
from tests.fixtures.integration.netguard import netguard  # noqa: F401  (autouse fixture)
from tests.fixtures.integration.world import filter_on, filtered, publish  # noqa: F401

NAMES = ("Reis Magos", "Aguada", "Chapora", "Corjuem")
BBOX = f"{GOA[1] - 0.05},{GOA[0] - 0.05},{GOA[1] + 0.05},{GOA[0] + 0.05}"


async def _usage(session) -> list[BestTimeUsage]:  # noqa: ANN001
    await session.rollback()
    return list(await session.scalars(select(BestTimeUsage).order_by(BestTimeUsage.id)))


async def _rows(session, model) -> int:  # noqa: ANN001
    await session.rollback()
    return await session.scalar(select(func.count()).select_from(model))


async def _expire_live(session) -> None:  # noqa: ANN001
    await f.raw(session, "UPDATE besttime_venues SET live_valid_until = now() - interval '1 minute'")
    await session.commit()


async def _age_week(session, days: int) -> None:  # noqa: ANN001
    await f.raw(session, "UPDATE besttime_venues SET week_fetched_at = now() - make_interval(days => :d)", d=days)
    await session.commit()


async def _item(client, destination: uuid.UUID, headers: dict | None = None, fetch: str = "demand") -> dict:  # noqa: ANN001
    body = await get(client, "/crowds/conditions", headers=headers, destination_id=str(destination), fetch=fetch)
    return body["items"][0]


async def _week(client, destination: uuid.UUID, headers: dict | None = None, fetch: str = "demand") -> dict:  # noqa: ANN001
    return await get(client, "/crowds/typical-week", headers=headers, destination_id=str(destination), fetch=fetch)


async def _quiet(client, origin: uuid.UUID, headers: dict | None = None, status: int = 200) -> dict:  # noqa: ANN001
    return await get(client, "/quiet-nearby", status, headers, destination_id=str(origin), fetch="demand")


async def _users(client, n: int) -> list[dict]:  # noqa: ANN001
    return [(await sign_in(client, f"safety-{i}"))["headers"] for i in range(n)]


async def _cluster(session, n: int = 3) -> list[uuid.UUID]:  # noqa: ANN001
    return [await _dest(session, name, GOA[0] + 0.004 * i, GOA[1]) for i, name in enumerate(NAMES[:n])]


# --- The guard itself -----------------------------------------------------------------------------------------


async def test_the_network_guard_refuses_a_real_client(netguard, evidence: Evidence):  # noqa: ANN001
    with evidence.check("control_guard_blocks_real_besttime_client", netguard):
        real = BestTimeClient(
            private_key="pri_" + "0" * 32,
            public_key="pub_" + "0" * 32,
            base_url="https://besttime.app/api/v1",
            timeout_s=2,
        )
        try:
            with pytest.raises(BestTimeError) as refused:
                await real.live("ven_guard")
        finally:
            await real.aclose()
        assert refused.value.kind == "network" and netguard.besttime_attempts
    netguard.attempts.clear()  # the refusal was the expected outcome of this control


# --- Imports --------------------------------------------------------------------------------------------------


async def test_editorial_import_never_calls_the_provider(client, session, fake, netguard, evidence: Evidence,  # noqa: ANN001
                                                         tmp_path, monkeypatch):  # fmt: skip
    from tests.test_curation_import import new_record, photo, rollback, run, sheet, update, verify
    from tests.test_curation_import import venue as catalogue_venue

    async def no_blockers(*_: object) -> list:
        return []

    monkeypatch.setattr(hygiene, "publication_blockers", no_blockers)
    with evidence.check("no_provider_calls_during_editorial_import", netguard, fake):
        existing = await catalogue_venue(session, "TEST Promenade", hours=True)
        data = sheet(
            update(existing, "TEST Promenade", description="Synthetic text.", description_source_key="rova-editorial"),
            {**update(existing, "TEST Promenade", key="SYN-PHOTO"), "operation": "add_photo", **photo()},
            new_record(),
        )
        assert (await run(data))["status"] == "ok"  # dry run
        applied = await run(data, tmp_path / "recovery")
        assert applied["status"] == "applied", applied
        assert (await verify(data))["status"] == "ok"
        assert (await run(data, tmp_path / "recovery"))["status"] == "no_changes"
        assert (await rollback(applied["batch_id"]))["status"] == "rolled_back"
        assert fake.calls == []
        for model in (BestTimeUsage, BestTimeMapping, BestTimeVenue, BestTimeInflight):
            assert await _rows(session, model) == 0


async def test_catalogue_pipeline_import_never_calls_the_provider(client, session, fake, netguard,  # noqa: ANN001
                                                                  evidence: Evidence, tmp_path):  # fmt: skip
    with evidence.check("no_provider_calls_during_catalogue_import", netguard, fake):
        pipeline_tests = pytest.importorskip("tests.test_venue_pipeline")
        await pipeline_tests.run(tmp_path, pipeline_tests.world(), "first")
        await pipeline_tests.run(tmp_path, pipeline_tests.world(2), "second")  # refresh with changes
        assert await _rows(session, Destination) > 5
        assert fake.calls == []
        for model in (BestTimeUsage, BestTimeMapping, BestTimeInflight):
            assert await _rows(session, model) == 0


# --- Reads ----------------------------------------------------------------------------------------------------


async def test_reads_never_call_the_provider_even_with_an_expired_cache(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
    filtered,
):  # noqa: F811
    with evidence.check(f"no_provider_calls_from_reads[filter_{'on' if filtered else 'off'}]", netguard) as entry:
        did = await _dest(session)
        await publish(session, did)
        user = {"Authorization": client.headers.pop("Authorization")}
        await _demand(client, did, headers=user)  # match once, then let everything cached go out of date
        await _expire_live(session)
        await _age_week(session, 90)
        before = len(fake.calls)
        for headers in (None, user):
            await get(client, "/destinations", headers=headers, lat=GOA[0], lon=GOA[1])
            await get(client, "/destinations", headers=headers, bbox=BBOX)
            await get(client, "/search", headers=headers, q="Fort Test")
            await get(client, "/explore", headers=headers, lat=GOA[0], lon=GOA[1])
            await get(client, f"/destinations/{did}", headers=headers)
            await get(client, f"/destinations/{did}/boundary", headers=headers)
            await get(client, "/geofences", cell="g1:1054:2537")
            await get(client, "/crowds/conditions", headers=headers, bbox=BBOX)
            await _item(client, did, headers, fetch="cache")
            await _week(client, did, headers, fetch="cache")
            await get(client, "/crowds/heatmap", headers=headers, bbox=BBOX)
            await get(client, "/quiet-nearby", headers=headers, destination_id=str(did))
            await get(client, "/quiet-nearby", headers=headers, lat=GOA[0], lon=GOA[1], fetch="demand")  # no origin
        # Paid demand needs a signed-in caller.
        await _item(client, did)
        await _week(client, did)
        await _quiet(client, did)
        entry["setup_calls"] = before
        entry["mock_calls"] = dict(Counter(op for op, _ in fake.calls[before:]))
        assert len(fake.calls) == before and len(await _usage(session)) == before


async def test_categories_the_provider_cannot_cover_are_never_paid_for(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
):
    with evidence.check("no_provider_calls_for_unsupported_categories", netguard, fake):
        for i, category in enumerate(sorted(matching.UNSUPPORTED_CATEGORIES)):
            did = await _dest(session, f"Unsupported {i}", 16.0 + i * 0.05, 73.9, category=category)
            item = await _item(client, did)
            assert (item["status"], item["level"], item["reason"]) == ("unavailable", None, "unsupported_venue")
            assert (await _week(client, did))["status"] == "unavailable"
        assert fake.calls == [] and await _usage(session) == []


# --- Unpublished destinations ---------------------------------------------------------------------------------


@pytest.mark.parametrize("status", ["draft", "unpublished", "rejected", "in_review", None])
async def test_unpublished_destinations_are_never_paid_for(
    client,
    session,
    fake,
    netguard,
    evidence: Evidence,  # noqa: ANN001
    filter_on,
    status,
):  # noqa: F811
    with evidence.check(f"no_provider_calls_for_unpublished[{status or 'no_record'}]", netguard, fake):
        did = await _dest(session)
        if status:
            await publish(session, did, status)
        await get(client, "/crowds/conditions", 404, destination_id=str(did), fetch="demand")
        await get(client, "/crowds/typical-week", 404, destination_id=str(did), fetch="demand")
        await _quiet(client, did, status=404)
        dest = await session.get(Destination, did)
        outcome = await service.ensure_fresh(  # the last gate, as the coverage script or a job would reach it
            session, dest, service.Demand(trigger="coverage_test", want_live=True, want_week=True)
        )
        assert outcome.calls == [] and outcome.live_reason == "unsupported_venue"
        assert fake.calls == [] and await _usage(session) == []
        assert await _rows(session, BestTimeMapping) == 0


async def test_quiet_nearby_enrichment_pays_only_for_published_places(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
    filter_on,
):  # noqa: F811
    per_venue = PerVenueClient(delay=0)
    service.set_client(per_venue)
    with evidence.check("no_provider_calls_for_unpublished_quiet_candidates", netguard, per_venue):
        origin, draft, published = await _cluster(session)
        await publish(session, origin)
        await publish(session, draft, "draft")
        await publish(session, published)
        body = await _quiet(client, origin)
        assert {a["destination_id"] for a in body["alternatives"]} == {str(published)}
        paid_for = {u.destination_id for u in await _usage(session)}
        assert paid_for <= {origin, published} and published in paid_for and per_venue.calls
        assert not any("Aguada" in arg for _, arg in per_venue.calls)  # the draft's name


async def test_publication_control_off_keeps_todays_demand_behaviour(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
):
    """Backwards compatibility: with the control off a draft is an ordinary public destination."""
    with evidence.check("filter_off_draft_demand_is_unchanged", netguard, fake):
        did = await _dest(session)
        await publish(session, did, "draft")
        assert (await _item(client, did))["status"] == "estimated"
        assert (fake.count("forecast_new"), fake.count("live")) == (1, 1)


@pytest.mark.parametrize("filter_value", [False, True], ids=["filter_off", "filter_on"])
async def test_the_proactive_job_never_pays_for_a_deactivated_destination(client, session, fake, netguard,  # noqa: ANN001
                                                                          evidence: Evidence, monkeypatch,
                                                                          filter_value):  # fmt: skip
    """A destination that the catalogue refresh deactivated is served by no public path, so no money is spent on it."""
    s = get_settings()
    monkeypatch.setattr(s, "publication_filter_enabled", filter_value)
    for key, value in (
        ("besttime_proactive_live_enabled", True),
        ("besttime_proactive_hours_per_day", 24),
        ("besttime_hot_venue_requests_7d", 1),
    ):
        monkeypatch.setattr(s, key, value)
    name = f"no_provider_calls_for_deactivated_in_proactive_job[filter_{'on' if filter_value else 'off'}]"
    with evidence.check(name, netguard, fake):
        did = await _dest(session)
        await publish(session, did)
        await _demand(client, did)
        await _expire_live(session)
        await f.raw(session, "UPDATE destinations SET status = 'inactive' WHERE id = :d", d=did)
        await session.commit()
        before = fake.count("live")
        await tasks.besttime_proactive_live(session, {})
        assert fake.count("live") == before, "the proactive job paid for a deactivated destination"


# --- Duplicate paid calls -------------------------------------------------------------------------------------


async def test_concurrent_users_and_routes_share_one_paid_lookup(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
    filtered,
):  # noqa: F811
    with evidence.check(f"no_duplicate_calls_concurrent_first_demand[filter_{'on' if filtered else 'off'}]",
                        netguard, fake):  # fmt: skip
        fake.delay = 0.3
        did = await _dest(session)
        await publish(session, did)
        users = await _users(client, 8)
        reads = [fn(client, did, u) for u in users for fn in (_item, _week, _quiet)]
        await asyncio.gather(*reads)
        assert (fake.count("forecast_new"), fake.count("live"), fake.count("forecast_refresh")) == (1, 1, 0)
        # Within the reuse window (the live hour, the typical week's refresh age) nothing is asked again.
        for u in users:
            assert (await _item(client, did, u))["status"] == "estimated"
            assert (await _week(client, did, u))["status"] == "available"
            await _quiet(client, did, u)
        assert len(fake.calls) == 2 and len(await _usage(session)) == 2


async def test_concurrent_refresh_of_an_expired_cache_pays_once_per_kind(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
):
    with evidence.check("no_duplicate_calls_concurrent_refresh", netguard) as entry:
        did = await _dest(session)
        users = await _users(client, 8)
        await _item(client, did, users[0])
        await _expire_live(session)
        await _age_week(session, 30)
        before = len(fake.calls)
        fake.delay = 0.3
        await asyncio.gather(*[fn(client, did, u) for u in users for fn in (_item, _week)])
        after = Counter(op for op, _ in fake.calls[before:])
        entry["mock_calls"] = dict(after)
        assert after == {"live": 1, "forecast_refresh": 1}


async def test_concurrent_quiet_nearby_from_different_origins_pays_once_per_venue(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
):
    per_venue = PerVenueClient(delay=0.2)
    service.set_client(per_venue)
    with evidence.check("no_duplicate_calls_concurrent_quiet_nearby", netguard, per_venue):
        ids = await _cluster(session, 4)
        users = await _users(client, 8)
        await asyncio.gather(*[_quiet(client, ids[i % 4], u) for i, u in enumerate(users)])
        assert per_venue.calls and max(Counter(per_venue.calls).values()) == 1
        assert len(await _usage(session)) == len(per_venue.calls)


async def test_another_process_holding_the_lookup_means_no_second_call(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
    monkeypatch,
):
    monkeypatch.setattr(get_settings(), "besttime_singleflight_wait_seconds", 1.0)
    with evidence.check("no_duplicate_calls_across_processes", netguard, fake):
        did = await _dest(session)
        session.add(
            BestTimeInflight(key=f"match:{did}", owner="other-process", expires_at=utcnow() + timedelta(seconds=30))
        )
        await session.commit()
        item = await _item(client, did)
        assert (item["status"], item["level"], item["reason"]) == ("unavailable", None, "pending")
        assert fake.calls == []


async def test_a_limited_user_does_not_block_a_concurrent_user_within_allowance(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
    monkeypatch,
):
    """The per-account allowance is the account's own: a caller who joins another caller's lookup in the same
    process must not be told `request_limited` because that other account is out of triggers."""
    monkeypatch.setattr(get_settings(), "besttime_user_daily_triggers", 1)
    per_venue = PerVenueClient(delay=0)
    service.set_client(per_venue)
    with evidence.check("request_limit_is_not_shared_between_concurrent_users", netguard, per_venue):
        first, second = await _cluster(session, 2)
        limited = await sign_in(client, "limited-user")
        other = await sign_in(client, "other-user")
        await _item(client, first, limited["headers"])  # uses the whole allowance
        inside, release = asyncio.Event(), asyncio.Event()
        real_check = service._abuse_ok

        async def slow_for_the_limited_user(s, demand):  # noqa: ANN001, ANN202
            if str(demand.user_id) == limited["user"]["id"]:
                inside.set()
                await release.wait()
            return await real_check(s, demand)

        monkeypatch.setattr(service, "_abuse_ok", slow_for_the_limited_user)
        leader = asyncio.create_task(_item(client, second, limited["headers"]))
        await asyncio.wait_for(inside.wait(), 10)
        follower = asyncio.create_task(_item(client, second, other["headers"]))
        await asyncio.sleep(1)  # the follower reaches the shared lookup
        release.set()
        assert (await leader)["reason"] == "request_limited"
        assert (await follower)["reason"] != "request_limited"


# --- Exhausted budgets ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "limit", ["besttime_forecast_daily_limit", "besttime_forecast_monthly_limit", "besttime_total_monthly_limit"]
)
async def test_an_exhausted_budget_degrades_every_demand_path(client, session, fake, netguard,  # noqa: ANN001
                                                              evidence: Evidence, monkeypatch, limit):  # fmt: skip
    monkeypatch.setattr(get_settings(), limit, 0)
    with evidence.check(f"exhausted_budget[{limit}]", netguard, fake):
        did, other = await _cluster(session, 2)
        users = await _users(client, 5)
        items = await asyncio.gather(*[_item(client, did, u) for u in users])
        assert {(i["status"], i["level"], i["reason"]) for i in items} == {("unavailable", None, "budget_limited")}
        week = await _week(client, did)
        assert (week["status"], week["reason"]) == ("unavailable", "budget_limited")
        quiet = await _quiet(client, did)
        assert [a["verification"] for a in quiet["alternatives"]] == ["unverified"]
        assert (await get(client, f"/destinations/{other}"))["crowd"]["level"] is None
        assert fake.calls == [] and await _usage(session) == []


async def test_a_budget_that_runs_out_midway_keeps_what_was_paid_for(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
    monkeypatch,
):
    monkeypatch.setattr(get_settings(), "besttime_forecast_monthly_limit", 2)  # one new forecast, no live call
    with evidence.check("exhausted_budget_after_forecast", netguard, fake):
        did = await _dest(session)
        item = await _item(client, did)
        assert (item["status"], item["level"], item["reason"]) == ("unavailable", None, "budget_limited")
        assert item["typical"] is not None  # the paid typical week is shown, labelled as usual, not current
        assert (await _week(client, did))["status"] == "available"
        for _ in range(3):
            await _item(client, did)
        assert [op for op, _ in fake.calls] == ["forecast_new"]
        assert sum(u.charged_credits or 0 for u in await _usage(session)) <= 2


# --- Stale data -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("why", ["budget", "outage", "anonymous"])
async def test_an_expired_live_reading_is_never_shown_as_current(client, session, fake, netguard,  # noqa: ANN001
                                                                 evidence: Evidence, monkeypatch, why):  # fmt: skip
    with evidence.check(f"stale_live_reading_not_served[{why}]", netguard, fake):
        did = await _dest(session)
        user = {"Authorization": client.headers.pop("Authorization")}
        assert (await _item(client, did, user))["relative_busyness"] == 30
        await _expire_live(session)
        if why == "budget":
            monkeypatch.setattr(get_settings(), "besttime_forecast_monthly_limit", 0)
        if why == "outage":
            fake.live_mode = BestTimeError("server", "synthetic outage", http_status=500, charged=False)
        item = await _item(client, did, None if why == "anonymous" else user)
        assert (item["status"], item["level"], item["relative_busyness"]) == ("unavailable", None, None), item
        assert item["reason"] in ("no_recent_data", "budget_limited", "provider_outage")
        detail = await get(client, f"/destinations/{did}")
        assert detail["crowd"]["level"] is None and detail["crowd"]["relative_busyness"] is None
        assert (await get(client, "/crowds/heatmap", bbox=BBOX))["provider_cells"] == []
        quiet = await get(client, "/quiet-nearby", lat=GOA[0], lon=GOA[1])
        assert [a["verification"] for a in quiet["alternatives"]] == ["unverified"]
        assert fake.count("live") == (2 if why == "outage" else 1)
        if why == "outage":  # a failed call is not repeated inside the cooldown
            await _item(client, did, user)
            assert fake.count("live") == 2


async def test_an_old_typical_week_is_labelled_stale_and_purged(
    client,
    session,
    fake,
    netguard,  # noqa: ANN001
    evidence: Evidence,
):
    with evidence.check("stale_typical_week_labelled_and_purged", netguard, fake):
        did = await _dest(session)
        user = {"Authorization": client.headers.pop("Authorization")}
        await _item(client, did, user)
        await _age_week(session, 40)
        week = await _week(client, did, fetch="cache")
        assert week["status"] == "available" and week["stale"] is True
        await _expire_live(session)
        item = await _item(client, did, fetch="cache")
        assert item["typical"] is None and item["level"] is None  # a stale pattern says nothing about now
        await _age_week(session, 61)
        await service.purge(session)
        assert (await _week(client, did, fetch="cache"))["status"] == "unavailable"
        assert len(fake.calls) == 2


# --- Provider failures through the real adapter (in-memory transport) -----------------------------------------


def _respond(kind: str):  # noqa: ANN202
    def handler(request: httpx.Request) -> httpx.Response:
        if kind == "timeout":
            raise httpx.ReadTimeout("synthetic", request=request)
        if kind == "connect":
            raise httpx.ConnectError("synthetic", request=request)
        if kind == "not_json":
            return httpx.Response(200, text="<html>maintenance</html>")
        if kind == "wrong_shape":
            return httpx.Response(200, json={"status": "OK", "analysis": [], "venue_info": "?"})
        if kind == "unknown_venue":
            return httpx.Response(404, json={"status": "Error"})
        status = {"server": 500, "rate_limited": 429, "auth": 401}[kind]
        return httpx.Response(status, json={"status": "Error"}, headers={"Retry-After": "120"})

    return handler


FAILURES = ["server", "rate_limited", "auth", "timeout", "connect", "not_json", "wrong_shape", "unknown_venue"]


@pytest.mark.parametrize("matched", [False, True], ids=["new_venue", "live_refresh"])
@pytest.mark.parametrize("kind", FAILURES)
async def test_provider_failures_degrade_without_repeat_calls(client, session, fake, netguard,  # noqa: ANN001
                                                              evidence: Evidence, kind, matched):  # fmt: skip
    path = "live" if matched else "new_venue"
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.path)
        return _respond(kind)(request)

    with evidence.check(f"provider_failure[{kind},{path}]", netguard, fake) as entry:
        did = await _dest(session)
        if matched:
            await _item(client, did)
            await _expire_live(session)
        real = BestTimeClient(
            private_key="pri_" + "a" * 32,
            public_key="pub_" + "b" * 32,
            base_url="https://besttime.app/api/v1",
            timeout_s=5,
            transport=httpx.MockTransport(handler),
        )
        service.set_client(real)
        try:
            users = await _users(client, 4)
            items = await asyncio.gather(*[_item(client, did, u) for u in users])
            attempts = len(sent)
            for u in users:
                items.append(await _item(client, did, u))
            detail = await get(client, f"/destinations/{did}")
        finally:
            await real.aclose()
        entry["mock_calls"] = {"forecasts_live" if matched else "forecasts": len(sent)}
        assert {(i["status"], i["level"], i["relative_busyness"]) for i in items} == {("unavailable", None, None)}
        assert detail["crowd"]["level"] is None
        # One logical call; the adapter repeats only a connection that never reached the provider.
        assert len(sent) == attempts == (2 if kind == "connect" else 1), sent
