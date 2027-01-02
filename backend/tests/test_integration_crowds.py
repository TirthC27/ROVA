"""Batch 3 integration: crowd observations, conditions, heatmap, Quiet Nearby, presence, consent withdrawal and
expiry through the API on real PostGIS, with the publication control off and on.

Every response body is validated against contracts/openapi.yaml. Observations are synthetic. The BestTime provider is
not configured here, and any outbound network attempt fails the test."""

# ruff: noqa: F811  (imported pytest fixtures are named again as test parameters)

from __future__ import annotations

import asyncio
import uuid
from datetime import timedelta

from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds import engine, presence
from app.domains.crowds.besttime.models import BestTimeUsage
from app.domains.crowds.models import CrowdCondition, CrowdObservation, CrowdSourceReading, PresenceEvent, VenuePresence
from tests import factories as f
from tests.conftest import authorize_location, sign_in
from tests.fixtures.integration.api import check_contract, get, send
from tests.fixtures.integration.netguard import netguard  # noqa: F401  (autouse fixture)
from tests.fixtures.integration.world import BBOX, build, filter_on, filtered, publish  # noqa: F401
from tests.test_geofences import LAT, LON, venue
from tests.test_presence import adult, clock, event, version_of  # noqa: F401  (clock is a fixture)

OBSERVATIONS = "/crowds/observations"
PRESENCE = "/crowds/presence"


def _fix(lat: float = LAT, lon: float = LON, age_s: float = 0, accuracy: float = 10) -> dict:
    return {
        "lat": lat,
        "lon": lon,
        "accuracy_m": accuracy,
        "observed_at": (utcnow() - timedelta(seconds=age_s)).isoformat(),
    }


async def _observe(client, user: dict, *fixes: dict, status: int = 200) -> dict:  # noqa: ANN001
    return await send(client, "post", OBSERVATIONS, status, user["headers"], json={"observations": list(fixes)})


async def _count(session, model) -> int:  # noqa: ANN001
    await session.rollback()
    return await session.scalar(select(func.count()).select_from(model))


async def _walker(client, sub: str) -> dict:  # noqa: ANN001
    user = await sign_in(client, sub)
    await authorize_location(client, user)
    return user


async def _reading(session, destination_id: str, level: str, valid_for: timedelta) -> None:  # noqa: ANN001
    """An authorized-source reading, published by the same job step production uses."""
    source = await f.source(session, "test-operator", "crowd")
    now = utcnow()
    session.add(
        CrowdSourceReading(
            source_id=source,
            destination_id=uuid.UUID(destination_id),
            observed_at=now - timedelta(minutes=1),
            valid_until=now + valid_for,
            level=level,
        )
    )
    await session.flush()
    await engine.refresh_conditions(session, now)
    await session.commit()


async def _conditions(client, *destination_ids: str) -> list[dict]:  # noqa: ANN001
    return (await get(client, "/crowds/conditions", destination_id=list(destination_ids)))["items"]


# --- Observations ---------------------------------------------------------------------------------------------


async def test_observations_are_credited_only_to_visible_contributing_venues(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    sensitive = await venue(session, "Harbour Private Shore", lat=LAT, lon=LON + 0.01, eligible=False)
    await publish(session, sensitive)
    user = await _walker(client, "observer")
    got = await _observe(
        client,
        user,
        _fix(),  # inside the published venue
        _fix(lat=LAT - 0.003),  # inside the draft
        _fix(lat=LAT - 0.006),  # inside the inactive record
        _fix(lon=LON + 0.01),  # inside the venue that takes no contributions
        _fix(lat=LAT + 0.04),  # nowhere
    )
    assert got == {"accepted": 1, "discarded": 4}  # one place per contributor and window: the last one stays
    credited = set(await session.scalars(select(CrowdObservation.destination_id)))
    assert credited == {uuid.UUID(world.shown if filtered else world.draft)}


async def test_old_future_duplicate_and_inaccurate_observations_are_not_counted(client, session):  # noqa: ANN001
    await build(session)
    user = await _walker(client, "observer")
    assert await _observe(client, user, _fix(age_s=11 * 60), _fix(age_s=-120)) == {"accepted": 0, "discarded": 2}
    now = _fix()
    assert await _observe(client, user, now) == {"accepted": 1, "discarded": 0}
    assert await _observe(client, user, now, now) == {"accepted": 0, "discarded": 2}
    await _observe(client, user, _fix(accuracy=101), status=422)
    await _observe(client, user, status=422)
    await _observe(client, user, *[_fix()] * 21, status=422)
    assert await _count(session, CrowdObservation) == 1

    retention = timedelta(hours=get_settings().crowd_observation_retention_hours)
    assert await engine.purge_observations(session, utcnow() + retention + timedelta(minutes=1)) == 1
    await session.commit()
    assert await _count(session, CrowdObservation) == 0


async def test_concurrent_observations_of_one_contributor_count_once(client, session):  # noqa: ANN001
    await build(session)
    user = await _walker(client, "observer")
    fix = _fix()
    results = await asyncio.gather(*[_observe(client, user, fix) for _ in range(10)])
    assert sum(r["accepted"] for r in results) == 1 and await _count(session, CrowdObservation) == 1


async def test_a_small_contributor_sample_is_never_reported_as_quiet(client, session):  # noqa: ANN001
    world = await build(session)
    fix = _fix()
    for i in range(3):
        await _observe(client, await _walker(client, f"few-{i}"), fix)
    [(window,)] = await f.raw(session, "SELECT DISTINCT window_start FROM sensitive.crowd_observations")
    await engine.aggregate_window(session, window)
    await engine.refresh_conditions(session, window + timedelta(minutes=get_settings().crowd_window_minutes))
    await session.commit()
    [item] = await _conditions(client, world.shown)
    assert (item["status"], item["level"], item["estimated_visitors"]) == ("unavailable", None, None)
    assert (await get(client, "/crowds/heatmap", bbox=BBOX))["cells"] == []


async def test_observations_need_a_signed_in_authorized_caller(client, session):  # noqa: ANN001
    await build(session)
    body = {"observations": [_fix()]}
    await send(client, "post", OBSERVATIONS, 401, json=body)
    user = await sign_in(client, "unauthorized")
    got = await send(client, "post", OBSERVATIONS, 403, user["headers"], json=body)
    assert got["code"] == "location_authorization_required"
    assert await _count(session, CrowdObservation) == 0


# --- Conditions, heatmap, expiry ------------------------------------------------------------------------------


async def test_conditions_and_heatmap_serve_current_readings_and_drop_expired_ones(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    await _reading(session, world.shown, "low", timedelta(minutes=30))
    await _reading(session, world.second, "high", timedelta(minutes=30))
    await _reading(session, world.draft, "moderate", timedelta(minutes=30))

    items = await _conditions(client, world.shown, world.second, world.draft)
    assert [(i["status"], i["level"]) for i in items[:2]] == [("observed", "low"), ("observed", "high")]
    assert (items[2]["level"] is None) is filtered
    expected = {world.shown, world.second} | (set() if filtered else {world.draft})
    assert {c["destination_id"] for c in (await get(client, "/crowds/heatmap", bbox=BBOX))["cells"]} == expected
    by_box = (await get(client, "/crowds/conditions", bbox=BBOX))["items"]
    assert {i["destination_id"] for i in by_box} == world.visible(filtered)

    await f.raw(session, "UPDATE crowd_conditions SET valid_until = now() - interval '1 second'")
    await session.commit()
    items = await _conditions(client, world.shown, world.second)
    assert [(i["status"], i["level"], i["reason"]) for i in items] == [("unavailable", None, "stale")] * 2
    assert (await get(client, "/crowds/heatmap", bbox=BBOX))["cells"] == []
    quiet = await get(client, "/quiet-nearby", destination_id=world.shown)
    assert {a["verification"] for a in quiet["alternatives"]} == {"unverified"}
    assert quiet["origin_crowd"]["status"] == "unavailable"


async def test_demand_without_a_configured_provider_is_served_from_the_cache(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    user = await sign_in(client, "viewer")
    params = {"destination_id": world.shown, "fetch": "demand"}
    body = await get(client, "/crowds/conditions", headers=user["headers"], **params)
    assert [(i["status"], i["level"], i["reason"]) for i in body["items"]] == [
        ("unavailable", None, "provider_disabled")
    ]
    week = await get(client, "/crowds/typical-week", headers=user["headers"], **params)
    assert (week["status"], week["reason"], week["days"]) == ("unavailable", "provider_disabled", [])
    quiet = await get(client, "/quiet-nearby", headers=user["headers"], **params)
    assert quiet["availability"] == "unverified_only"
    assert await _count(session, BestTimeUsage) == 0


# --- Quiet Nearby ---------------------------------------------------------------------------------------------


async def test_quiet_nearby_ranks_current_evidence_and_never_the_origin(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    quieter = await venue(session, "Harbour Calm Beach", lat=LAT + 0.009)
    busier = await venue(session, "Harbour Busy Beach", lat=LAT - 0.009)
    await publish(session, quieter)
    await publish(session, busier)
    await _reading(session, world.shown, "moderate", timedelta(minutes=30))
    await _reading(session, str(quieter), "low", timedelta(minutes=30))
    await _reading(session, str(busier), "high", timedelta(minutes=30))

    body = await get(client, "/quiet-nearby", destination_id=world.shown, lat=LAT + 0.02, lon=LON)
    offered = [a["destination_id"] for a in body["alternatives"]]
    assert offered[0] == str(quieter) and body["alternatives"][0]["verification"] == "verified_quieter"
    assert str(busier) not in offered and world.shown not in offered
    assert set(offered) == (world.visible(filtered) - {world.shown}) | {str(quieter)}
    first = body["alternatives"][0]
    assert first["distance_from_origin_m"] > 900 and first["distance_m"] > 1100  # origin and user differ
    assert body["availability"] == "available" and body["origin_destination_id"] == world.shown
    assert len(body["alternatives"]) == len(set(offered))

    limited = await get(client, "/quiet-nearby", destination_id=world.shown, limit=1, radius_m=500)
    assert len(limited["alternatives"]) == 1
    await get(client, "/quiet-nearby", 422, destination_id=world.shown, radius_m=499)
    await get(client, "/quiet-nearby", 404, destination_id=world.inactive)


# --- Presence and consent -------------------------------------------------------------------------------------


async def _regrant(client, user: dict) -> None:  # noqa: ANN001
    body = {"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True}
    got = await send(client, "put", "/me/location-authorization", 200, user["headers"], json=body)
    assert got["status"] == "granted" and got["adult_confirmed"] is True


async def _presence(client, session, user: dict, destination: str, clock, status: int = 200, **over) -> dict:  # noqa: ANN001
    body = event(uuid.UUID(destination), await version_of(session, uuid.UUID(destination)), clock.window(), **over)
    return await send(client, "post", PRESENCE, status, user["headers"], json=body)


async def test_presence_processing_statuses_and_publication(client, session, clock, filtered):  # noqa: ANN001
    world = await build(session)
    user = await adult(client, "present")
    body = event(uuid.UUID(world.shown), await version_of(session, uuid.UUID(world.shown)), clock.window())

    async def post(b: dict) -> str:
        return (await send(client, "post", PRESENCE, 200, user["headers"], json=b))["status"]

    assert await post(body) == "accepted"
    assert await post(body) == "duplicate"
    assert (await _presence(client, session, user, world.shown, clock))["status"] == "too_soon"
    assert await post({**body, "event_id": str(uuid.uuid4()), "observation_window": clock.window(3600)}) == "stale"
    clock.advance(300)  # a move between venues needs a later window (FIX C)
    draft = await _presence(client, session, user, world.draft, clock, 422 if filtered else 200)
    assert draft.get("code") == "venue_not_eligible" if filtered else draft["status"] == "accepted"
    await _presence(client, session, user, world.inactive, clock, 422)
    await send(client, "post", PRESENCE, 404, user["headers"], json={**body, "venue_id": str(uuid.uuid4())})
    await send(client, "post", PRESENCE, 409, user["headers"], json={**body, "boundary_version": "0" * 16})
    # Coordinates are not part of the event: unknown fields are refused.
    await send(client, "post", PRESENCE, 422, user["headers"], json={**body, "lat": LAT, "lon": LON})
    assert await _count(session, VenuePresence) == 1


async def test_presence_display_is_off_by_default_and_thresholded_when_on(client, session, clock, monkeypatch):  # noqa: ANN001
    world = await build(session)
    users = [await adult(client, f"crowd-{i}") for i in range(10)]
    version = await version_of(session, uuid.UUID(world.shown))
    bodies = [event(uuid.UUID(world.shown), version, clock.window()) for _ in users]
    results = await asyncio.gather(
        *[send(client, "post", PRESENCE, 200, u["headers"], json=b) for u, b in zip(users, bodies, strict=True)]
    )
    assert [r["status"] for r in results] == ["accepted"] * 10

    got = await get(client, PRESENCE, destination_id=world.shown)
    assert (got["status"], got["reason"]) == ("insufficient_data", "display_disabled")
    assert (await _conditions(client, world.shown))[0]["level"] is None  # never merged into crowd conditions

    monkeypatch.setattr(get_settings(), "presence_public_enabled", True)
    got = await get(client, PRESENCE, destination_id=world.shown)
    assert (got["status"], got["contributor_band"], got["freshness"]) == ("available", "10-24", "fresh")

    await authorize_location(client, users[0], granted=False)  # nine remain: below the threshold again
    got = await get(client, PRESENCE, destination_id=world.shown)
    assert (got["status"], got["reason"], got["contributor_band"]) == ("insufficient_data", "below_threshold", None)

    await _regrant(client, users[0])
    clock.advance(get_settings().presence_fresh_seconds + get_settings().presence_grace_seconds + 301)
    got = await get(client, PRESENCE, destination_id=world.shown)
    assert (got["status"], got["reason"]) == ("insufficient_data", "below_threshold")  # every record has expired
    assert await presence.purge_expired(session, clock.now) >= 9
    await session.commit()
    assert await _count(session, VenuePresence) == 0


async def test_withdrawal_deletes_retained_records_and_stops_collection(client, session, clock):  # noqa: ANN001
    world = await build(session)
    user = await adult(client, "leaver")
    stays = await adult(client, "stayer")
    for u in (user, stays):
        await _observe(client, u, _fix())
        await _presence(client, session, u, world.shown, clock)
    assert (await _count(session, CrowdObservation), await _count(session, VenuePresence)) == (2, 2)

    withdrawn = await authorize_location(client, user, granted=False)
    assert withdrawn["status"] == "revoked" and withdrawn["crowd_contribution_active"] is False
    check = await client.get("/api/v1/me/location-authorization", headers=user["headers"])
    check_contract("get", "/api/v1/me/location-authorization", check)
    assert (await _count(session, CrowdObservation), await _count(session, VenuePresence)) == (1, 1)
    await _observe(client, user, _fix(), status=403)
    await _presence(client, session, user, world.shown, clock, 403)
    assert await authorize_location(client, user, granted=False) == withdrawn  # repeating changes nothing

    # Re-granting does not revive an event queued under the earlier authorization.
    await _regrant(client, user)
    clock.advance(get_settings().presence_min_interval_seconds + 1)
    queued = await _presence(client, session, user, world.shown, clock)  # no generation: counts as 1
    assert queued["status"] == "stale" and queued["consent_generation"] > 1
    assert await _count(session, VenuePresence) == 1
    fresh = await _presence(client, session, user, world.shown, clock, consent_generation=queued["consent_generation"])
    assert fresh["status"] == "accepted" and await _count(session, VenuePresence) == 2


async def test_withdrawal_racing_with_uploads_leaves_nothing_behind(client, session, clock):  # noqa: ANN001
    world = await build(session)
    user = await adult(client, "racer")
    version = await version_of(session, uuid.UUID(world.shown))

    async def upload(i: int) -> int:
        if i % 2:
            r = await client.post("/api/v1" + OBSERVATIONS, json={"observations": [_fix()]}, headers=user["headers"])
        else:
            body = event(uuid.UUID(world.shown), version, clock.window())
            r = await client.post("/api/v1" + PRESENCE, json=body, headers=user["headers"])
        return r.status_code

    tasks = [upload(i) for i in range(10)]
    tasks.insert(5, authorize_location(client, user, granted=False))
    results = await asyncio.gather(*tasks)
    assert {s for s in results if isinstance(s, int)} <= {200, 403}
    assert (await _count(session, CrowdObservation), await _count(session, VenuePresence)) == (0, 0)


async def test_presence_event_ids_are_not_stored_in_clear(client, session, clock):  # noqa: ANN001
    world = await build(session)
    user = await adult(client, "private")
    event_id = str(uuid.uuid4())
    await _presence(client, session, user, world.shown, clock, event_id=event_id)
    await session.rollback()
    stored = await session.scalars(select(PresenceEvent.event_hash))
    assert all(event_id.replace("-", "") not in str(h) for h in stored)
    rows = await session.scalars(select(CrowdCondition))
    assert rows.all() == []  # presence never writes crowd conditions
