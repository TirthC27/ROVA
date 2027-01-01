"""Quiet Nearby: comparable evidence only (FINDING-1004), one entry per real place (FINDING-3501) and distances
that say what they are measured from (FINDING-3500). Cache only: no provider is configured."""

from __future__ import annotations

import uuid
from datetime import timedelta

from app.core.db import utcnow
from app.domains.crowds.models import CrowdCondition
from app.domains.discovery.models import DestinationDuplicateReview
from tests import factories as f

QN = "/api/v1/quiet-nearby"
HERE = (15.0469, 73.9750)


def _at(metres_north: float) -> tuple[float, float]:
    return HERE[0] + metres_north / 111_000, HERE[1]


async def _place(session, name: str, metres: float, category: str = "beach") -> uuid.UUID:  # noqa: ANN001
    did = await f.destination(session, name, *_at(metres), category=category)
    await session.commit()
    return did


async def _level(session, did: uuid.UUID, level: str, basis: str = "rova_contributor_sample") -> None:  # noqa: ANN001
    session.add(
        CrowdCondition(
            destination_id=did,
            status="observed" if basis == "authorized_source" else "estimated",
            level=level,
            basis=basis,
            confidence="medium",
            as_of=utcnow(),
            valid_until=utcnow() + timedelta(minutes=30),
        )
    )
    await session.commit()


async def _review(session, a: uuid.UUID, b: uuid.UUID, state: str) -> None:  # noqa: ANN001
    first, second = sorted((a, b))
    session.add(DestinationDuplicateReview(destination_a=first, destination_b=second, state=state, evidence={}))
    await session.commit()


async def _quiet(client, origin: uuid.UUID, **params) -> dict:  # noqa: ANN001, ANN003
    r = await client.get(QN, params={"destination_id": str(origin), **params})
    assert r.status_code == 200, r.text
    return r.json()


def _ids(body: dict) -> list[str]:
    return [a["destination_id"] for a in body["alternatives"]]


async def test_only_authorized_source_readings_are_compared(client, session):
    origin = await _place(session, "Origin", 0)
    counted = await _place(session, "Counted", 1000)
    sampled = await _place(session, "Sampled", 2000)
    demo = await _place(session, "Demo", 3000)
    moderate = await _place(session, "Moderate Sample", 4000)
    await _level(session, origin, "high", "authorized_source")
    await _level(session, counted, "moderate", "authorized_source")
    await _level(session, sampled, "low")
    await _level(session, demo, "low", "simulated")
    await _level(session, moderate, "moderate")
    alts = {a["destination_id"]: a for a in (await _quiet(client, origin))["alternatives"]}
    assert alts[str(counted)]["verification"] == "verified_quieter"
    assert "vs high" in alts[str(counted)]["reasons"][0]["text"]
    for did, words in ((sampled, "own usual level"), (demo, "simulated demo data")):
        assert alts[str(did)]["verification"] == "verified_low"
        assert words in alts[str(did)]["reasons"][0]["text"]
    assert str(moderate) not in alts  # a venue-relative "moderate" is not shown to be quieter than anything


async def test_one_real_place_is_offered_once(client, session):
    origin = await _place(session, "Origin", 0)
    twin = await _place(session, "Twin Beach", 2000)
    copy = await _place(session, "twin  beach!", 2025)
    village = await _place(session, "Twin Beach", 2050, category="village")  # another kind of place
    far = await _place(session, "Twin Beach", 6000)  # same name, somewhere else
    ids = _ids(await _quiet(client, origin))
    assert set(ids) == {str(twin), str(village), str(far)} and str(copy) not in ids
    # Duplicates do not use up the limit.
    assert len(_ids(await _quiet(client, origin, limit=3))) == 3


async def test_review_decisions_override_the_name_rule(client, session):
    origin = await _place(session, "Origin", 0)
    a = await _place(session, "Palm Cove", 2000)
    b = await _place(session, "Palm Cove", 2030)
    old = await _place(session, "Sunset Point", 4000, category="viewpoint")
    new = await _place(session, "Sundowner Deck", 4900, category="viewpoint")
    await _review(session, a, b, "distinct")
    await _review(session, old, new, "duplicate")
    assert set(_ids(await _quiet(client, origin))) == {str(a), str(b), str(old)}


async def test_the_selected_place_is_never_its_own_alternative(client, session):
    origin = await _place(session, "Agonda", 0)
    copy = await _place(session, "Agonda", 40)
    renamed = await _place(session, "Agonda Main Sands", 900)
    await _review(session, origin, renamed, "duplicate")
    other = await _place(session, "Cola", 1500)
    assert _ids(await _quiet(client, origin)) == [str(other)] and copy != origin


async def test_a_busy_copy_excludes_the_place(client, session):
    origin = await _place(session, "Origin", 0)
    busy = await _place(session, "Crowded Bay", 2000)
    await _place(session, "Crowded Bay", 2020)  # no data of its own
    await _level(session, busy, "high")
    body = await _quiet(client, origin)
    assert body["alternatives"] == [] and body["availability"] == "no_candidates"


async def test_distance_from_the_user_and_from_the_origin(client, session):
    origin = await _place(session, "Origin", 0)
    alt = await _place(session, "Alternative", 2000)
    only = (await _quiet(client, origin))["alternatives"][0]
    assert abs(only["distance_m"] - 2000) < 20 and only["distance_m"] == only["distance_from_origin_m"]
    (near,) = [r for r in only["reasons"] if r["code"] == "nearby"]
    assert near["text"] == "2.0 km from TEST Origin in a straight line"

    user = _at(-3000)
    only = (await _quiet(client, origin, lat=user[0], lon=user[1]))["alternatives"][0]
    assert only["destination_id"] == str(alt)  # the search stays around the origin
    assert abs(only["distance_m"] - 5000) < 40 and abs(only["distance_from_origin_m"] - 2000) < 20
    # One coordinate is not a position.
    only = (await _quiet(client, origin, lat=user[0]))["alternatives"][0]
    assert only["distance_m"] == only["distance_from_origin_m"]


async def test_point_search_measures_from_the_point(client, session):
    await _place(session, "Alternative", 2000)
    body = (await client.get(QN, params={"lat": HERE[0], "lon": HERE[1]})).json()
    only = body["alternatives"][0]
    assert abs(only["distance_m"] - 2000) < 20 and only["distance_from_origin_m"] is None
    assert "2.0 km away in a straight line" in [r["text"] for r in only["reasons"]]
