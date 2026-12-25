"""Sprint 1 corrections: offline timezone lookup (polygons, nearest, fallback, DST), timezone loader and backfill,
cross-border venues, locality from OSM place polygons, and the rule additions from the India audit.
Synthetic TEST data only."""

from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from app.domains.discovery import service
from app.domains.discovery.models import Destination
from app.domains.discovery.venues import classify as k
from app.domains.discovery.venues import pipeline, timezones
from app.domains.discovery.venues.config import rules
from tests import factories as f
from tests.test_venue_pipeline import run, world

pytest.importorskip("osmium")


async def tz_areas(session, zones: dict[str, tuple[float, float, float, float]]) -> None:  # noqa: ANN001
    for tzid, (x0, y0, x1, y1) in zones.items():
        await session.execute(
            text(
                "INSERT INTO timezone_areas (tzid, release, geom) "
                "VALUES (:z, 'test', ST_MakeEnvelope(:a, :b, :c, :d, 4326))"
            ),
            {"z": tzid, "a": x0, "b": y0, "c": x1, "d": y1},
        )
    await session.commit()


async def test_pipeline_timezone_from_polygons_nearest_and_fallback(session, tmp_path):
    # West half of the synthetic country in one zone, east half in another; the eastern box stops short of the
    # 'TEST Huge Beach' area so that one resolves through the nearest polygon (< 25 km).
    await tz_areas(session, {"America/Chicago": (69.9, 9.9, 70.3, 11.1), "America/New_York": (70.3, 9.9, 70.75, 11.1)})
    res = await run(tmp_path, world(), "tz1")
    assert res["counters"]["timezone_from_polygon"] > 10 and res["counters"]["timezone_from_nearest_polygon"] >= 1
    rows = dict(await f.raw(session, "select name, timezone from destinations where status = 'active'"))
    assert rows["TEST Sunny Beach"] == "America/Chicago"  # lon 70.15
    assert rows["TEST Shiva Temple"] == "America/New_York"  # lon 70.40
    assert rows["TEST Huge Beach"] == "America/New_York"  # lon 70.80: nearest polygon within 25 km


async def test_pipeline_falls_back_to_country_timezone_without_polygons(session, tmp_path):
    res = await run(tmp_path, world(), "tz2")
    assert res["counters"]["timezone_polygons_not_loaded"] == 1
    assert await f.raw(session, "select distinct timezone from destinations") == [("Asia/Kolkata",)]


def test_open_now_follows_daylight_saving_time():
    d = Destination(
        timezone="America/New_York",
        opening_hours=[{"day": 3, "open": "09:00", "close": "17:00"}],
        hours_verified_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    # Thursday 2026-01-15 is EST (UTC-5); Thursday 2026-07-16 is EDT (UTC-4).
    assert service.opening_hours(d, "x", datetime(2026, 1, 15, 14, 30, tzinfo=UTC)).open_now is True  # 09:30 EST
    assert service.opening_hours(d, "x", datetime(2026, 1, 15, 13, 30, tzinfo=UTC)).open_now is False  # 08:30 EST
    assert service.opening_hours(d, "x", datetime(2026, 7, 16, 13, 30, tzinfo=UTC)).open_now is True  # 09:30 EDT
    assert service.opening_hours(d, "x", datetime(2026, 7, 16, 21, 30, tzinfo=UTC)).open_now is False  # 17:30 EDT


async def test_timezone_loader_and_backfill(session, tmp_path):
    fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"tzid": "Australia/Perth"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[113, -35], [129, -35], [129, -13], [113, -13], [113, -35]]],
                },
            },
            {
                "type": "Feature",
                "properties": {"tzid": "Australia/Sydney"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[141, -38], [154, -38], [154, -28], [141, -28], [141, -38]]],
                },
            },
        ],
    }
    z = tmp_path / "tz.zip"
    with zipfile.ZipFile(z, "w") as zz:
        zz.writestr("combined.json", json.dumps(fc))
    a = await f.destination(session, "Perth Venue", -31.95, 115.86, tz=None)
    b = await f.destination(session, "Sydney Offshore", -33.86, 154.1, tz=None)  # ~10 km east of the polygon
    c = await f.destination(session, "Nowhere", -20.0, 135.0, tz=None)
    from app.core.db import get_engine

    async with get_engine().connect() as conn:
        assert await timezones.load(conn, z, "test", progress=lambda _m: None) == 2
        out = await timezones.backfill(conn, progress=lambda _m: None)
    assert out["timezone_from_polygon"] == 1 and out["timezone_from_nearest_polygon"] == 1 and out["unresolved"] == 1
    tz = dict(await f.raw(session, "select id, timezone from destinations"))
    assert (tz[a], tz[b], tz[c]) == ("Australia/Perth", "Australia/Sydney", None)


def border_world():  # noqa: ANN201
    o = world()
    o.ring(9100, [(71.0, 10.0), (72.0, 10.0), (72.0, 11.0), (71.0, 11.0)])
    o.relation(
        1100,
        [("way", 9100, "outer")],
        type="boundary",
        boundary="administrative",
        admin_level="2",
        name="TEST Neighbour",
        **{"ISO3166-1": "ZZ"},
    )
    o.box(60, 71.05, 10.5, 0.15, natural="water", water="lake", wikidata="Q60", name="TEST Border Lake")  # 33 % IN
    o.ring(
        61,
        [(70.97, 10.7), (71.3, 10.7), (71.3, 10.8), (70.97, 10.8)],
        natural="water",
        water="lake",
        wikidata="Q61",
        name="TEST Sliver Lake",
    )  # 9 % IN
    o.node(62, 71.5, 10.5, natural="beach", name="TEST Foreign Beach")  # entirely in ZZ
    # Village polygon (place=village) outside the TEST Town boundary
    o.box(63, 70.45, 10.45, 0.02, place="village", name="TEST Village")
    return o


async def test_cross_border_venues_and_place_polygon_locality(session, tmp_path):
    res = await run(tmp_path, border_world(), "xb")
    rows = {
        r[0]: r[1:]
        for r in await f.raw(
            session,
            "select name, country_code, st_x(location::geometry), boundary_flags, locality from destinations "
            "where status = 'active'",
        )
    }
    lake = rows["TEST Border Lake"]
    assert lake[0] == "IN" and lake[1] < 71.0 and "cross_border" in lake[2]  # point moved into the IN part
    assert "TEST Sliver Lake" not in rows and "TEST Foreign Beach" not in rows
    assert res["counters"]["cross_border_relocated"] == 1
    assert rows["TEST Old Church"][3] == "TEST Village"  # lon/lat 70.45/10.45: inside the village polygon
    assert rows["TEST Sunny Beach"][3] == "TEST Town"  # admin boundary still wins
    assert rows["TEST Point View"][3] is None  # nothing contains it: no guess
    assert res["counters"]["locality_from_place_polygon"] >= 1
    places = await f.raw(session, "select name from places where name = 'TEST Village'")
    assert places == []  # place polygons are used for attribution only, not imported as admin places


@pytest.mark.parametrize(
    "tags,category,sub",
    [
        ({"natural": "saddle", "name": "TEST Pass", "wikidata": "Q1"}, "mountain_pass", None),
        ({"historic": "tomb", "name": "TEST Tomb", "wikipedia": "en:X"}, "historic_site", "tomb"),
        ({"historic": "memorial", "name": "TEST Memorial", "wikipedia": "en:X"}, "monument", "memorial"),
        ({"heritage": "2", "building": "yes", "name": "TEST Monument", "wikipedia": "hi:X"}, "heritage_site", None),
        (
            {"tourism": "artwork", "artwork_type": "statue", "name": "TEST Statue", "wikipedia": "en:X"},
            "landmark",
            "statue",
        ),
        ({"natural": "wetland", "name": "TEST Wetland", "wikidata": "Q1"}, "natural_attraction", "wetland"),
        ({"natural": "valley", "name": "TEST Valley", "wikidata": "Q1"}, "valley", None),
        (
            {"amenity": "place_of_worship", "religion": "hindu", "name": "TEST", "wikidata": "Q1"},
            "religious_site",
            "temple",
        ),
    ],
)
def test_rule_additions_from_india_audit(tags, category, sub):
    v = k.classify(tags, rules())
    assert isinstance(v, k.Venue) and (v.category, v.subcategory) == (category, sub)


@pytest.mark.parametrize(
    "tags",
    [
        {"natural": "saddle", "name": "TEST Pass"},  # no notability evidence
        {"historic": "tomb", "name": "TEST Tomb"},
        {"tourism": "artwork", "name": "TEST Artwork"},
        {"heritage": "2", "building": "yes", "name": "TEST Listed", "wikidata": "Q1"},  # GB listed buildings
        {"historic": "tomb", "name": "TEST Chest Tomb", "wikidata": "Q1"},
        {"tourism": "artwork", "artwork_type": "plate", "name": "TEST Plate", "wikipedia": "en:X"},
        {"amenity": "place_of_worship", "religion": "christian", "name": "TEST", "wikimedia_commons": "Category:X"},
        {"historic": "memorial", "memorial": "plaque", "name": "TEST Plaque", "wikidata": "Q1"},
    ],
)
def test_rule_additions_stay_conservative(tags):
    assert not isinstance(k.classify(tags, rules()), k.Venue)


def test_rules_version_bumped():
    assert rules().version == 2 and pipeline.Options(extract="x").mode == "full"
