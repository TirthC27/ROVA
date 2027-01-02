"""Presence integration on real PostGIS: the shared Sprint 3 fixtures, multi-user and cross-device cases, and the
100-user workload. The Kotlin tests replay the same fixture files on the device side."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timedelta

import pytest

from app.core import ratelimit
from app.domains.crowds import presence
from tests import factories as f
from tests.conftest import authorize_location, sign_in
from tests.fixtures.geofencing.loader import load
from tests.test_geofences import LAT, cell, ids, square, venue
from tests.test_presence import URL, Clock, adult, clock, counts, event, post, rows, version_of  # noqa: F401

HEARTBEAT = load("presence_heartbeat.json")
GEOMETRY = load("venue_geometry.json")
REGIONAL = load("regional_switching.json")


async def contributors(session, venue_id: uuid.UUID, now: datetime) -> int:
    await session.rollback()
    [(n,)] = await f.raw(
        session,
        "select count(distinct contributor_hash) from sensitive.venue_presence "
        "where destination_id = :d and expires_at > :now",
        d=venue_id,
        now=now,
    )
    return n


@pytest.mark.parametrize("case", HEARTBEAT["cases"], ids=lambda c: c["id"])
async def test_fixture_timeline_server_outcomes(client, session, clock, case):  # noqa: F811
    """Replays the server calls of each timeline. Device-only steps (fixes, jobs, queueing) are skipped here."""
    origin = datetime.fromisoformat(HEARTBEAT["time_origin_utc"])
    venues: dict[str, uuid.UUID] = {}
    versions: dict[str, str] = {}
    for i, (key, spec) in enumerate(HEARTBEAT["venues"].items()):
        venues[key] = await venue(session, key, lat=LAT + 0.01 * i, eligible=spec["eligible"])
        versions[key] = await version_of(session, venues[key])
    users = {}
    for name, c in case["contributors"].items():
        users[name] = await adult(client, f"fx-{name}") if c["consent_granted"] else await sign_in(client, f"fx-{name}")

    for step in case["steps"]:
        clock.now = origin + timedelta(seconds=step["t_s"])
        expect = step.get("expect", {})
        user = users[step.get("contributor", "A")]
        sent_venue = None
        if step["action"] == "consent":
            await authorize_location(client, user, granted=step["granted"])
        elif step["action"] in ("send", "flush"):
            e = step["event"]
            sent_venue = e["venue"]
            body = {
                "venue_id": str(venues[sent_venue]),
                "event_id": e["event_id"],
                "boundary_version": versions[sent_venue] if e["boundary_version"] == "@current" else "0" * 16,
                "event_type": e["event_type"],
                "observation_window": (origin + timedelta(seconds=e["observation_window_s"])).isoformat(),
                "accuracy_band": e["accuracy_band"],
            }
            r = await client.post(URL, json=body, headers=user["headers"])
            got = r.json()["status"] if r.status_code == 200 else f"http_{r.status_code}:{r.json()['code']}"
            assert got == expect["server_status"], (step["t_s"], r.text)
        key = step.get("venue", sent_venue)
        if "distinct_contributors" in expect:
            # A consent step names no venue: the withdrawing account must count nowhere.
            for k in [key] if key else list(venues):
                assert await contributors(session, venues[k], clock.now) == expect["distinct_contributors"], step
        if "expires_at_s" in expect:
            expiries = {r_[2] for r_ in await rows(session) if r_[0] == venues[key]}
            assert expiries == {origin + timedelta(seconds=expect["expires_at_s"])}, step
        if "presence_rows" in expect:
            assert len(await rows(session)) == expect["presence_rows"], step


async def test_fixture_geometry_cases_are_eligible_exactly_as_labelled(client, session, clock):  # noqa: F811
    """Each fixture venue is delivered and accepted exactly when the fixture calls it eligible."""
    u = await adult(client, "fx-geometry")
    categories = {code for (code,) in await f.raw(session, "select code from destination_categories")}
    for case in GEOMETRY["cases"]:
        created: dict[str, tuple[uuid.UUID, bool]] = {}
        for spec in case["venues"]:
            geometry = spec["geometry"] if spec["boundary_type"] != "none" else None
            polygons = None
            if geometry:
                parts = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
                polygons = ",".join(
                    "(" + ",".join("(" + ",".join(f"{x} {y}" for x, y in ring) + ")" for ring in part) + ")"
                    for part in parts
                )
            venue_id = await venue(
                session,
                spec["name"],
                lat=GEOMETRY["projection"]["origin_lat"],
                lon=GEOMETRY["projection"]["origin_lon"],
                polygons=polygons,
                boundary_type=spec["boundary_type"],
                confidence=spec["boundary_confidence"],
                # The catalogue has no accommodation category; the eligibility flag decides that case.
                category=spec["category"] if spec["category"] in categories else "beach",
                eligible=spec["crowd_contribution_eligible"],
                status=spec["status"],
            )
            created[spec["key"]] = (venue_id, spec["expected_eligible"])

        origin = GEOMETRY["projection"]
        cell_id = f"g1:{int((origin['origin_lat'] + 90) * 10)}:{int((origin['origin_lon'] + 180) * 10)}"
        delivered = ids(await cell(client, cell_id))
        assert delivered == {str(v) for v, eligible in created.values() if eligible}, case["id"]
        for venue_id, eligible in created.values():
            version = await version_of(session, venue_id) or "0" * 16
            r = await client.post(URL, json=event(venue_id, version, clock.window()), headers=u["headers"])
            assert r.status_code == (200 if eligible else 422), (case["id"], r.text)
            clock.advance(600)
        await f.raw(session, "delete from destinations")
        await session.commit()


async def test_fixture_regional_positions_are_served_by_their_cell_id(client, session):
    """The device's cell id for each scenario position is the cell the server files a venue at that position in."""
    fixes = {(e["lat"], e["lon"], e["cell"]) for s in REGIONAL["scenarios"] for e in s["events"] if "cell" in e}
    for lat, lon, cell_id in fixes:
        d = await venue(session, "Here", lat, lon, polygons=square(lat, lon, 0.0005))
        assert str(d) in ids(await cell(client, cell_id)), cell_id
        await f.raw(session, "delete from destinations")
        await session.commit()


async def test_five_users_heartbeating_stay_five_and_expired_records_drop_out(
    client,
    session,
    clock,  # noqa: F811
    monkeypatch,
):
    d = await venue(session)
    version = await version_of(session, d)
    users = [await adult(client, f"five-{i}") for i in range(5)]
    for u in users:
        await post(client, u, event(d, version, clock.window()))
    for _ in range(3):
        clock.advance(1800)
        for u in users:
            beat = event(d, version, clock.window(), event_type="presence_heartbeat")
            assert (await post(client, u, beat))["status"] == "accepted"
        assert await contributors(session, d, clock.now) == 5
        assert len(await rows(session)) == 5
    # Three of the five stop confirming: after the 45 minute expiry only the other two count.
    clock.advance(1800)
    for u in users[:2]:
        await post(client, u, event(d, version, clock.window(), event_type="presence_heartbeat"))
    clock.advance(1200)
    assert await contributors(session, d, clock.now) == 2
    await presence.purge_expired(session, clock.now)
    await session.commit()
    assert len(await rows(session)) == 2


async def test_cross_device_concurrent_submissions_leave_one_record(client, session, clock):  # noqa: F811
    a = await venue(session, "A")
    b = await venue(session, "B", lat=LAT + 0.01)
    va, vb = await version_of(session, a), await version_of(session, b)
    phone, tablet = await adult(client, "two-devices"), await sign_in(client, "two-devices")
    window = clock.window()
    bodies = [(phone, event(a, va, window)), (tablet, event(b, vb, window))] * 2
    out = await asyncio.gather(*[post(client, u, body) for u, body in bodies])
    # Same window: whichever venue is processed first stays, the other is superseded, and both replays are duplicates.
    assert sorted(r["status"] for r in out) == ["accepted", "duplicate", "duplicate", "superseded"]
    [(destination, _, _)] = await rows(session)
    assert destination in (a, b)
    assert await contributors(session, a, clock.now) + await contributors(session, b, clock.now) == 1


async def test_hundred_user_workload_counts_each_account_once(client, session, clock, monkeypatch):  # noqa: F811
    """SPEC_V2 §23 baseline visit (4 submissions) for 100 accounts across the fixture workload's variants."""
    workload = load("workload.json")
    per_visit = workload["variants"]["baseline"]["submissions_per_visit"]
    heartbeat = workload["variants"]["baseline"]["heartbeat_seconds"]
    venues = [await venue(session, f"W{i}", lat=LAT + 0.005 * i) for i in range(5)]
    versions = [await version_of(session, v) for v in venues]
    users = []
    for i in range(100):
        ratelimit.reset_memory_store()  # sign-in is rate limited per address
        users.append(await adult(client, f"load-{i}"))

    for n in range(per_visit):
        if n:
            clock.advance(heartbeat)
        kind = "presence_heartbeat" if n else "confirmed_presence"
        bodies = [event(venues[i % 5], versions[i % 5], clock.window(), event_type=kind) for i in range(100)]
        for start in range(0, 100, 10):
            batch = range(start, start + 10)
            out = await asyncio.gather(*[post(client, users[i], bodies[i]) for i in batch])
            assert {r["status"] for r in out} == {"accepted"}
    assert await counts(session) == (100, 100 * per_visit)
    assert [await contributors(session, v, clock.now) for v in venues] == [20] * 5

    monkeypatch.setattr(presence.get_settings(), "presence_public_enabled", True)
    body = (await client.get(URL, params={"destination_id": str(venues[0])})).json()
    assert (body["status"], body["contributor_band"]) == ("available", "10-24")
    assert "contributor_hash" not in json.dumps(body)
