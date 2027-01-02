"""Batch 3 integration: discovery reads through the API on real PostGIS, with the publication control off and on.

Every response body is validated against contracts/openapi.yaml (undeclared fields fail). Synthetic data only; any
outbound network attempt fails the test."""

# ruff: noqa: F811  (imported pytest fixtures are named again as test parameters)

from __future__ import annotations

import asyncio
import io
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from PIL import Image

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds.models import CrowdCondition
from app.domains.discovery import service as discovery
from tests import factories as f
from tests.conftest import consent, sign_in
from tests.fixtures.integration.api import get, send
from tests.fixtures.integration.netguard import netguard  # noqa: F401  (autouse fixture)
from tests.fixtures.integration.world import (
    BBOX,
    EVERY_DAY,
    add_photo,
    build,
    filter_on,  # noqa: F401
    filtered,  # noqa: F401
    publish,
    set_hours,
)
from tests.test_engagement import fix
from tests.test_geofences import CELL, LAT, LON, ids

NEAR = {"lat": LAT, "lon": LON, "radius_m": 5000}


async def _listed(client, **params) -> set[str]:  # noqa: ANN001, ANN003
    body = await get(client, "/destinations", **(params or NEAR))
    return {i["id"] for i in body["items"]}


async def _searched(client, q: str, **params) -> set[str]:  # noqa: ANN001, ANN003
    body = await get(client, "/search", q=q, type="destination", **params)
    return {i["destination"]["id"] for i in body["items"]}


async def _pages(client, path: str, **params) -> list[dict]:  # noqa: ANN001, ANN003
    """Every item of a paginated read, one per page."""
    items: list[dict] = []
    cursor = None
    for _ in range(20):
        body = await get(client, path, limit=1, **params, **({"cursor": cursor} if cursor else {}))
        items += body["items"]
        cursor = body["next_cursor"]
        if cursor is None:
            return items
    raise AssertionError("pagination did not end")


# --- Lists, search, details, related --------------------------------------------------------------------------


async def test_lists_and_pagination_serve_exactly_the_visible_set(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    visible = world.visible(filtered)
    assert await _listed(client) == visible
    assert await _listed(client, bbox=BBOX) == visible
    assert await _listed(client, bbox=BBOX, lat=LAT, lon=LON) == visible
    pages = await _pages(client, "/destinations", **NEAR)
    assert [p["id"] for p in pages] == [world.shown] + [p["id"] for p in pages[1:]] and len(pages) == len(visible)
    assert {p["id"] for p in pages} == visible
    assert [p["distance_m"] for p in pages] == sorted(p["distance_m"] for p in pages)
    assert await _listed(client, **NEAR, category="beach") == visible
    assert await _listed(client, **NEAR, category="museum") == set()
    assert (await get(client, "/destinations", 422, **NEAR, category="nightclub"))["code"] == "validation_failed"

    explore = await get(client, "/explore", lat=LAT, lon=LON)
    assert {i["id"] for s in explore["sections"] for i in s["items"]} == visible
    assert (await get(client, "/explore"))["sections"][0]["availability"]["reason"] == "location_not_provided"


async def test_search_by_prefix_fuzzy_and_pages(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    visible = world.visible(filtered)
    for q in ("TE", "TEST", "TEST Harbour Beach"):  # prefix only, KNN index, GIN index
        assert await _searched(client, q) == visible, q
    assert await _searched(client, "TEST Harbour", lat=LAT, lon=LON) == visible
    pages = await _pages(client, "/search", q="TEST Harbour", type="destination")
    assert sorted(p["destination"]["id"] for p in pages) == sorted(visible)
    # LIKE wildcards and quotes are text, not patterns.
    for q in ("%%", "__", "TEST %", "'; drop table destinations; --", "\\\\"):
        assert await _searched(client, q) <= visible
    assert await _searched(client, "%%") == set()
    assert (await get(client, "/search", 422, q="x"))["code"] == "validation_failed"
    assert (await get(client, "/search", 422, q="ab\x00"))["code"] == "validation_failed"


async def test_details_related_and_boundary(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    visible = world.visible(filtered)
    for d in visible:
        detail = await get(client, f"/destinations/{d}")
        assert {r["id"] for r in detail["related"]} == visible - {d}
        assert detail["in_wishlist"] is None and detail["provenance"]["source_name"] == "TEST source test-fixture"
        boundary = await get(client, f"/destinations/{d}/boundary")
        assert boundary["geometry"]["type"] in ("Polygon", "MultiPolygon") and boundary["boundary"]["type"] == "mapped"
        full = await get(client, f"/destinations/{d}/boundary", detail="full")
        assert full["tolerance_m"] is None and full["vertex_count"] >= 4
    for d in [*world.hidden(filtered), str(uuid.uuid4())]:
        assert (await get(client, f"/destinations/{d}", 404))["code"] == "not_found"
        await get(client, f"/destinations/{d}/boundary", 404)
    await get(client, "/destinations/not-a-uuid", 422)
    user = await sign_in(client, "detail-user")
    assert (await get(client, f"/destinations/{world.shown}", headers=user["headers"]))["in_wishlist"] is False


async def test_geofence_cell_lists_the_visible_venues(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    body = await get(client, "/geofences", cell=CELL)
    assert ids(body) == world.visible(filtered) and body["truncated"] is False


# --- Cache behaviour ------------------------------------------------------------------------------------------


async def test_cached_reads_revalidate_and_never_keep_a_withdrawn_destination(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    api = "/api/v1"
    paths = [
        (f"{api}/destinations/{world.second}", {}),
        (f"{api}/destinations/{world.second}/boundary", {}),
        (f"{api}/geofences", {"cell": CELL}),
    ]
    tags = []
    for path, params in paths:
        first = await client.get(path, params=params)
        assert first.status_code == 200, first.text
        control = first.headers["cache-control"]
        assert ("no-cache" in control) is filtered, (path, control)
        etag = first.headers["etag"]
        again = await client.get(path, params=params, headers={"If-None-Match": etag})
        assert again.status_code == 304 and again.content == b"", path
        tags.append(etag)
    assert world.second in await _searched(client, "TEST Harbour")  # fills the shared ranking cache

    if filtered:
        await publish(session, uuid.UUID(world.second), "unpublished")
    else:  # with the control off, deactivation is what withdraws a record
        await f.raw(session, "UPDATE destinations SET status = 'inactive' WHERE id = :d", d=uuid.UUID(world.second))
        await session.commit()

    for (path, params), etag in zip(paths[:2], tags[:2], strict=True):
        assert (await client.get(path, params=params, headers={"If-None-Match": etag})).status_code == 404, path
    r = await client.get(f"{api}/geofences", params={"cell": CELL}, headers={"If-None-Match": tags[2]})
    assert r.status_code == 200 and world.second not in ids(r.json())
    assert world.second not in await _searched(client, "TEST Harbour")
    assert world.second not in await _listed(client)
    assert world.second not in {x["id"] for x in (await get(client, f"/destinations/{world.shown}"))["related"]}


async def test_detail_max_age_never_outlives_its_crowd_data(client, session):  # noqa: ANN001
    world = await build(session)
    path = f"/api/v1/destinations/{world.shown}"
    assert (await client.get(path)).headers["cache-control"] == "private, max-age=300, must-revalidate"
    now = utcnow()
    session.add(
        CrowdCondition(
            destination_id=uuid.UUID(world.shown),
            status="estimated",
            level="low",
            basis="rova_contributor_sample",
            confidence="low",
            as_of=now,
            valid_until=now + timedelta(seconds=40),
            computed_at=now,
        )
    )
    await session.commit()
    r = await client.get(path)
    age = int(r.headers["cache-control"].split("max-age=")[1].split(",")[0])
    assert 0 < age <= 40 and r.json()["crowd"]["level"] == "low"


# --- Photo retrieval ------------------------------------------------------------------------------------------


async def test_destination_photos_are_ordered_and_credited_everywhere(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    later = await add_photo(session, uuid.UUID(world.second), "second-view", 1)
    first = await add_photo(session, uuid.UUID(world.second), "main-view", 0)
    await add_photo(session, uuid.UUID(world.draft), "draft-view", 0)

    detail = await get(client, f"/destinations/{world.second}")
    assert [p["id"] for p in detail["photos"]] == [str(first), str(later)]
    primary = detail["primary_photo"]
    assert primary == detail["photos"][0] and primary["width"] == 1600
    assert primary["attribution"]["license_name"] == "CC BY 4.0" and primary["attribution"]["text"].startswith("TEST")

    listed = {i["id"]: i for i in (await get(client, "/destinations", **NEAR))["items"]}
    assert listed[world.second]["primary_photo"]["id"] == str(first)
    assert listed[world.shown]["primary_photo"] is None
    quiet = await get(client, "/quiet-nearby", destination_id=world.shown)
    alternative = next(a for a in quiet["alternatives"] if a["destination_id"] == world.second)
    assert alternative["primary_photo"]["id"] == str(first)
    assert alternative["primary_photo_url"] == primary["thumbnail_url"]
    assert (world.draft in listed) is not filtered
    assert "draft-view" not in str(listed) if filtered else "draft-view" in str(listed)


async def test_uploaded_photo_retrieval_is_private_until_approved(client, session):  # noqa: ANN001
    owner = await sign_in(client, "photographer")
    other = await sign_in(client, "stranger")
    image = io.BytesIO()
    Image.new("RGB", (128, 96), (10, 90, 160)).save(image, format="JPEG")
    r = await client.post(
        "/api/v1/media",
        files={"file": ("synthetic.jpg", image.getvalue(), "image/jpeg")},
        data={"purpose": "footprint"},
        headers=owner["headers"],
    )
    assert r.status_code == 201, r.text
    path = f"/api/v1/media/{r.json()['id']}"
    await f.raw(session, "UPDATE media_uploads SET status = 'pending_review'")
    await session.commit()
    mine = await client.get(path, headers=owner["headers"])
    assert mine.status_code == 200 and mine.headers["content-type"] == "image/jpeg"
    assert mine.headers["cache-control"] == "private, no-store"
    assert (await client.get(path, headers=other["headers"])).status_code == 404
    assert (await client.get(path)).status_code == 404
    await f.raw(session, "UPDATE media_uploads SET status = 'approved'")
    await session.commit()
    assert (await client.get(path)).status_code == 404  # approved, but no public post shows it (FINDING-1501)
    world = await build(session)
    await consent(client, owner, "community_sharing")
    r = await client.post(
        "/api/v1/footprints",
        json={"destination_id": world.shown, **fix(LAT, LON), "photo_upload_id": path.rsplit("/", 1)[1],
              "share_with_community": True},
        headers=owner["headers"],
    )  # fmt: skip
    assert r.status_code == 201, r.text
    public = await client.get(path)
    assert public.status_code == 200 and public.headers["cache-control"] == "private, no-store"
    assert Image.open(io.BytesIO(public.content)).size == (128, 96)
    await f.raw(session, "UPDATE media_uploads SET status = 'removed'")
    await session.commit()
    assert (await client.get(path, headers=owner["headers"])).status_code == 404
    await send(client, "get", f"/media/{uuid.uuid4()}", 404)


# --- Opening hours --------------------------------------------------------------------------------------------


async def test_opening_hours_are_served_only_when_verified_and_valid(client, session):  # noqa: ANN001
    world = await build(session)
    tomorrow = (datetime.now(ZoneInfo("Asia/Kolkata")) + timedelta(days=1)).weekday()
    cases = {
        world.shown: (EVERY_DAY, True, "verified", True),
        world.second: (EVERY_DAY, False, "unknown", None),  # imported, nobody reviewed it (FINDING-1006)
        world.draft: ([{"day": 0, "open": "09:00", "close": "09:00"}], True, "unknown", None),  # invalid period
        world.unrecorded: ([{"day": tomorrow, "open": "10:00", "close": "11:00"}], True, "verified", False),
    }
    for destination, (hours, verified, status, open_now) in cases.items():
        await set_hours(session, uuid.UUID(destination), hours, verified=verified)
        got = (await get(client, f"/destinations/{destination}"))["opening_hours"]
        assert (got["status"], got["open_now"], got["timezone"]) == (status, open_now, "Asia/Kolkata"), got
        assert bool(got["weekly"]) is (status == "verified") and bool(got["verified_at"]) is (status == "verified")

    # Quiet Nearby leaves out a place known to be closed now, and keeps one whose hours are unknown.
    quiet = await get(client, "/quiet-nearby", destination_id=world.shown)
    offered = {a["destination_id"] for a in quiet["alternatives"]}
    assert offered == {world.second, world.draft}


class _Place:
    def __init__(self, hours: list[dict], tz: str | None) -> None:
        self.opening_hours, self.hours_verified_at, self.timezone = hours, utcnow(), tz


def test_open_now_uses_the_destination_zone_and_crosses_midnight():
    monday_overnight = [{"day": 0, "open": "18:00", "close": "02:00"}]
    sunday_overnight = [{"day": 6, "open": "22:00", "close": "01:00"}]
    monday_1900_ist = datetime(2027, 1, 4, 13, 30, tzinfo=UTC)
    tuesday_0130_ist = datetime(2027, 1, 4, 20, 0, tzinfo=UTC)
    monday_0030_ist = datetime(2027, 1, 3, 19, 0, tzinfo=UTC)
    kolkata = "Asia/Kolkata"
    assert discovery.open_now(_Place(monday_overnight, kolkata), monday_1900_ist) is True
    assert discovery.open_now(_Place(monday_overnight, kolkata), tuesday_0130_ist) is True
    assert discovery.open_now(_Place(monday_overnight, "UTC"), monday_1900_ist) is False
    assert discovery.open_now(_Place(sunday_overnight, kolkata), monday_0030_ist) is True
    assert discovery.open_now(_Place(monday_overnight, None), monday_1900_ist) is None
    assert discovery.open_now(_Place(monday_overnight, "Not/AZone"), monday_1900_ist) is None


# --- Unsupported locations, empty database, concurrency -------------------------------------------------------


async def test_unsupported_locations_answer_empty_or_422(client, session, filtered):  # noqa: ANN001
    await build(session)
    ocean = {"lat": -40.0, "lon": -120.0}
    assert (await get(client, "/destinations", **ocean, radius_m=50_000))["items"] == []
    assert (await get(client, "/destinations", bbox="-121,-41,-120,-40"))["items"] == []
    explore = await get(client, "/explore", **ocean)
    assert [s["availability"]["reason"] for s in explore["sections"]] == [
        "insufficient_community_signal",
        "no_destinations_in_area",
    ]
    quiet = await get(client, "/quiet-nearby", **ocean)
    assert (quiet["availability"], quiet["alternatives"]) == ("no_candidates", [])
    assert (await get(client, "/crowds/heatmap", bbox="-121,-41,-120,-40"))["cells"] == []
    assert (await get(client, "/geofences", cell="g1:500:600"))["venues"] == []
    for bad in (
        {"lat": 91, "lon": 0},
        {"lat": 0, "lon": 181},
        {"lat": "nan", "lon": 0},
        {"lat": "inf", "lon": 0},
        {"lat": 0},
    ):
        await get(client, "/destinations", 422, **bad)
        await get(client, "/quiet-nearby", 422, **bad)
    for bbox in ("1,2,3", "a,b,c,d", "nan,nan,nan,nan", "179,0,-179,1", "0,0,10,10", "73.8,15.6,73.7,15.5"):
        await get(client, "/destinations", 422, bbox=bbox)
        await get(client, "/crowds/heatmap", 422, bbox=bbox)
    await get(client, "/geofences", 422, cell="g1:9999:1")
    await get(client, "/destinations", 422, **NEAR | {"radius_m": 50_001})
    await get(client, "/explore", 404, place_id=str(uuid.uuid4()))


async def test_empty_database(client, session, filtered):  # noqa: ANN001
    assert (await get(client, "/destinations", **NEAR))["items"] == []
    assert (await get(client, "/destinations", bbox=BBOX))["items"] == []
    assert (await get(client, "/search", q="Harbour"))["items"] == []
    assert (await get(client, "/search", q="Ha"))["items"] == []
    explore = await get(client, "/explore", lat=LAT, lon=LON)
    assert all(s["items"] == [] for s in explore["sections"]) and explore["attributions"] == []
    assert (await get(client, "/geofences", cell=CELL))["venues"] == []
    assert (await get(client, "/crowds/heatmap", bbox=BBOX))["cells"] == []
    assert (await get(client, "/crowds/conditions", bbox=BBOX))["items"] == []
    quiet = await get(client, "/quiet-nearby", lat=LAT, lon=LON)
    assert quiet["availability"] == "no_candidates"
    unknown = str(uuid.uuid4())
    await get(client, f"/destinations/{unknown}", 404)
    await get(client, f"/destinations/{unknown}/boundary", 404)
    await get(client, "/crowds/typical-week", 404, destination_id=unknown)
    await get(client, "/quiet-nearby", 404, destination_id=unknown)
    items = (await get(client, "/crowds/conditions", destination_id=unknown))["items"]
    assert [(i["status"], i["level"]) for i in items] == [("unavailable", None)]
    presence = await get(client, "/crowds/presence", destination_id=unknown)
    assert presence["status"] == "insufficient_data"


async def test_concurrent_readers_get_the_same_visible_set(client, session, filtered):  # noqa: ANN001
    world = await build(session)
    visible = world.visible(filtered)

    async def detail() -> set[str]:
        body = await get(client, f"/destinations/{world.shown}")
        return {body["id"], *(r["id"] for r in body["related"])}

    async def cell() -> set[str]:
        return ids(await get(client, "/geofences", cell=CELL))

    readers = [lambda: _listed(client), lambda: _searched(client, "TEST Harbour"), detail, cell]
    results = await asyncio.gather(*(readers[i % len(readers)]() for i in range(60)))
    assert all(r == visible for r in results)
    assert get_settings().publication_filter_enabled is filtered
