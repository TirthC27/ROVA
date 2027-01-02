"""Sensitive exclusions, fix attribution (overlap, accuracy, passing on) and the internal presence signal.

Every destination, position and contributor here is synthetic. Real PostGIS."""

# ruff: noqa: F811  (pytest fixtures imported from test_presence)

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import insert

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds import attribution, engine, presence
from app.domains.crowds.models import CrowdAggregate, CrowdCondition, CrowdObservation
from app.domains.discovery.models import DestinationPublication
from tests import factories as f
from tests.conftest import authorize_location, sign_in
from tests.test_geofences import LAT, LON, cell, ids, square, venue
from tests.test_presence import URL, _contributors, adult, clock, counts, event, post, version_of  # noqa: F401

OBSERVATIONS = "/api/v1/crowds/observations"


async def suitability(session, destination_id: uuid.UUID, value: str, status: str = "draft") -> None:
    session.add(DestinationPublication(destination_id=destination_id, status=status, visitor_suitability=value))
    await session.commit()


async def memorial(session, destination_id: uuid.UUID) -> None:
    await f.raw(session, "update destinations set subcategory = 'statue' where id = :id", id=destination_id)
    await session.commit()


async def fix_at(session, lat: float, lon: float, accuracy_m: float = 10) -> uuid.UUID | None:
    return await attribution.destination_for_fix(session, lat, lon, accuracy_m)


# --- Sensitive destination exclusions ------------------------------------------------------------------------


async def test_sensitive_and_non_visitor_places_take_no_presence(client, session, clock):
    # All are flagged crowd_contribution_eligible: the exclusion does not depend on that flag or on publication.
    open_venue = await venue(session, "Open park", category="park")
    plain = await venue(session, "Plain monument", lat=LAT + 0.005, category="monument")
    worship = await venue(session, "Synthetic worship place", lat=LAT + 0.01, category="religious_site")
    statue = await venue(session, "Synthetic memorial", lat=LAT + 0.015, category="monument")
    await memorial(session, statue)
    home = await venue(session, "Synthetic residence", lat=LAT + 0.02, category="historic_site")
    closed = await venue(session, "Synthetic staff area", lat=LAT + 0.025, category="park")
    everything = [open_venue, plain, worship, statue, home, closed]
    u = await adult(client, "li-sensitive")

    before = await client.get("/api/v1/geofences", params={"cell": "g1:1055:2537"})
    assert ids(before.json()) == {str(d) for d in (open_venue, plain, home, closed)}

    await suitability(session, home, "private_residence")
    await suitability(session, closed, "not_visitor", status="unpublished")
    after = await cell(client)  # the cached body is rebuilt when only the review record changes
    assert ids(after) == {str(open_venue), str(plain)}

    for excluded in (worship, statue, home, closed):
        r = await client.post(
            URL, json=event(excluded, await version_of(session, excluded), clock.window()), headers=u["headers"]
        )
        assert (r.status_code, r.json()["code"]) == (422, "venue_not_eligible")
    assert await counts(session) == (0, 0)
    assert await attribution.contribution_ids(session, everything) == {open_venue, plain}


async def test_sensitive_and_non_visitor_places_take_no_coordinate_fixes(session):
    park = await venue(session, "Park", category="park", polygons=square(LAT, LON, 0.004))
    worship = await venue(session, "Synthetic worship place", category="religious_site")
    assert await fix_at(session, LAT, LON) == park  # the visit is in the park; the excluded place is never credited
    alone = await f.destination(session, "Synthetic residence", LAT + 0.05, LON, "historic_site")
    assert await fix_at(session, LAT + 0.05, LON) == alone
    await suitability(session, alone, "private_residence")
    assert await fix_at(session, LAT + 0.05, LON) is None
    assert worship not in await attribution.contribution_ids(session, [park, worship, alone])


async def test_exclusion_after_the_fact_is_not_aggregated_kept_or_shown(client, session, clock, monkeypatch):
    d = await venue(session)
    window = engine.window_floor(utcnow(), 15) - timedelta(minutes=15)
    for _ in range(12):
        await session.execute(
            insert(CrowdObservation).values(
                destination_id=d, window_start=window, contributor_hash=uuid.uuid4().bytes * 2, accuracy_m=10
            )
        )
    await _contributors(session, d, 12, clock.now)
    monkeypatch.setattr(get_settings(), "presence_public_enabled", True)
    assert (await presence.community(session, d)).status == "available"

    await suitability(session, d, "not_visitor")
    out = await presence.community(session, d)
    assert (out.status, out.reason, out.contributor_band) == ("insufficient_data", "below_threshold", None)
    assert await engine.aggregate_window(session, window) == 0
    assert await f.raw(session, "select count(*) from crowd_aggregates") == [(0,)]
    assert await engine.purge_observations(session) == 12
    assert await f.raw(session, "select count(*) from sensitive.crowd_observations") == [(0,)]


# --- The internal presence signal ----------------------------------------------------------------------------


async def test_signal_is_computed_while_public_display_stays_off(client, session, clock):
    d = await venue(session)
    assert get_settings().presence_public_enabled is False
    await _contributors(session, d, 9, clock.now)
    assert (await presence.signal(session, d)).reason == "below_threshold"
    await _contributors(session, d, 1, clock.now)
    out = await presence.signal(session, d)
    assert (out.status, out.contributor_band, out.freshness) == ("available", "10-24", "fresh")
    assert not {"count", "visitors", "contributors", "level"} & set(out.model_dump())

    public = await client.get(URL, params={"destination_id": str(d)})
    assert public.json()["reason"] == "display_disabled" and public.json()["contributor_band"] is None
    assert await f.raw(
        session, "select (select count(*) from crowd_aggregates), (select count(*) from crowd_conditions)"
    ) == [(0, 0)]

    clock.advance(2700)  # every record has expired
    assert (await presence.signal(session, d)).reason == "below_threshold"


# --- Attribution: overlap and accuracy -----------------------------------------------------------------------


async def test_nested_boundaries_credit_the_smallest_and_similar_ones_nothing(session):
    outer = await venue(session, "Outer", polygons=square(LAT, LON, 0.004))
    inner = await venue(session, "Inner", polygons=square(LAT, LON, 0.001))
    assert await fix_at(session, LAT, LON) == inner
    assert await fix_at(session, LAT, LON + 0.003) == outer
    await venue(session, "Near copy", polygons=square(LAT, LON, 0.0011))  # 1.21 times the inner area
    assert await fix_at(session, LAT, LON) is None


async def test_accuracy_circle_must_lie_inside_the_boundary(session):
    d = await venue(session)  # about 222 m north-south by 214 m east-west; radius 200 m
    assert await fix_at(session, LAT, LON + 0.00095, accuracy_m=4) == d  # about 5 m from the edge
    assert await fix_at(session, LAT, LON + 0.00095, accuracy_m=10) is None
    assert await fix_at(session, LAT, LON + 0.0015, accuracy_m=1) is None  # inside the radius, outside the boundary


async def test_point_only_places_use_the_radius_and_overlaps_are_ambiguous(session):
    first = await f.destination(session, "Point A", LAT, LON)
    await f.destination(session, "Point B", LAT + 0.001, LON)  # 111 m north; both radii are 200 m
    assert await fix_at(session, LAT + 0.0005, LON) is None
    assert await fix_at(session, LAT - 0.0015, LON, accuracy_m=10) == first  # 166 m from A only
    assert await fix_at(session, LAT - 0.0015, LON, accuracy_m=50) is None  # may be outside A

    grounds = await venue(session, "Grounds", polygons=square(LAT, LON, 0.004))
    assert await fix_at(session, LAT + 0.0005, LON) == grounds  # a boundary match wins over radius circles


# --- Moving between places -----------------------------------------------------------------------------------


async def test_one_place_per_contributor_and_window(client, session, monkeypatch):
    now = engine.window_floor(datetime.now(UTC), get_settings().crowd_window_minutes) + timedelta(minutes=5)
    monkeypatch.setattr(engine, "utcnow", lambda: now)  # both fix times fall in one window, whenever this runs
    earlier, later = now - timedelta(minutes=4), now - timedelta(minutes=1)
    a = await f.destination(session, "Stop A", LAT, LON)
    b = await f.destination(session, "Stop B", LAT + 0.01, LON)
    u = await sign_in(client, "li-moving")
    await authorize_location(client, u)

    def obs(lat: float, at: datetime) -> dict:
        return {"lat": lat, "lon": LON, "accuracy_m": 10, "observed_at": at.isoformat()}

    async def send(*fixes: dict) -> dict:
        r = await client.post(OBSERVATIONS, json={"observations": list(fixes)}, headers=u["headers"])
        assert r.status_code == 200, r.text
        return r.json()

    async def held() -> list:
        await session.rollback()
        return await f.raw(session, "select destination_id from sensitive.crowd_observations")

    # Delivered newest first: the observation time decides, not the order in the batch.
    assert await send(obs(LAT + 0.01, later), obs(LAT, earlier)) == {"accepted": 1, "discarded": 1}
    assert await held() == [(b,)]
    assert await send(obs(LAT + 0.01, later)) == {"accepted": 0, "discarded": 1}  # a repeat counts once
    newest = later + timedelta(seconds=30)  # only a newer fix moves the contributor (FIX C)
    assert await send(obs(LAT, newest)) == {"accepted": 1, "discarded": 0}  # a later batch moves the contributor
    assert await held() == [(a,)]


async def test_withdrawal_drops_the_contributor_from_the_signal_and_a_new_grant_counts_once(client, session, clock):
    d = await venue(session)
    version = await version_of(session, d)
    await _contributors(session, d, 9, clock.now)
    u = await adult(client, "li-regrant")
    await post(client, u, event(d, version, clock.window()))
    assert (await presence.signal(session, d)).status == "available"

    await authorize_location(client, u, granted=False)
    assert (await presence.signal(session, d)).reason == "below_threshold"

    r = await client.put(
        "/api/v1/me/location-authorization",
        json={"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True},
        headers=u["headers"],
    )
    generation = r.json()["consent_generation"]
    assert (await post(client, u, event(d, version, clock.window())))["status"] == "stale"  # FINDING-7004, unchanged
    current = event(d, version, clock.window(), consent_generation=generation)
    assert (await post(client, u, current))["status"] == "accepted"
    assert await counts(session) == (10, 1)


async def test_earlier_aggregate_of_an_excluded_place_is_not_published(session):
    d = await venue(session)
    window = engine.window_floor(utcnow(), 15) - timedelta(minutes=15)
    await session.execute(
        insert(CrowdAggregate).values(
            destination_id=d,
            window_start=window,
            window_minutes=15,
            contributor_count=12,
            level="low",
            suppressed=False,
        )
    )
    await suitability(session, d, "private_residence")
    await engine.refresh_conditions(session)
    await session.commit()
    row = await session.get(CrowdCondition, d)
    assert (row.status, row.level, row.basis) == ("unavailable", None, None)
