"""Sprint 1 corrections: offline timezone lookup (polygons, nearest, fallback, DST), timezone loader and backfill,
cross-border venues, locality from OSM place polygons, and the rule additions from the India audit.
Synthetic TEST data only."""

from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import text

from app.domains.discovery import service
from app.domains.discovery.models import Destination
from app.domains.discovery.venues import classify as k
from app.domains.discovery.venues import pipeline, timezones
from app.domains.discovery.venues.config import rules
from tests import factories as f
from tests.test_venue_pipeline import REG, run, world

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
        assert await timezones.load(conn, z, "test", progress=lambda _m: None, min_zones=1) == 2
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
    assert rules().version == 5 and pipeline.Options(extract="x").mode == "full"


@pytest.mark.parametrize(
    "tags,category,sensitive",
    [
        # heritage=2 must not pre-empt more specific rules (review of e8f7e57)
        ({"heritage": "2", "wikipedia": "en:X", "tourism": "museum", "name": "TEST"}, "museum", False),
        (
            {"heritage": "2", "wikipedia": "en:X", "historic": "memorial", "memorial": "war_memorial", "name": "TEST"},
            "monument",
            True,
        ),
        ({"heritage": "2", "wikipedia": "en:X", "leisure": "park", "name": "TEST"}, "park", False),
        ({"heritage": "2", "wikipedia": "en:X", "man_made": "lighthouse", "name": "TEST"}, "landmark", False),
        ({"heritage": "2", "wikipedia": "en:X", "building": "yes", "name": "TEST Ghat"}, "heritage_site", False),
    ],
)
def test_heritage2_keeps_specific_categories(tags, category, sensitive):
    v = k.classify(tags, rules())
    assert isinstance(v, k.Venue) and (v.category, v.sensitive) == (category, sensitive)


@pytest.mark.parametrize(
    "tags",
    [
        {"heritage": "2", "wikipedia": "en:X", "historic": "wayside_cross", "name": "TEST"},
        {"heritage": "2", "wikipedia": "en:X", "amenity": "school", "name": "TEST"},
        {"heritage": "2", "wikipedia": "en:X", "railway": "station", "name": "TEST"},
        {"heritage": "2", "wikipedia": "en:X", "building": "house", "name": "TEST"},
    ],
)
def test_heritage2_excludes_functional_buildings(tags):
    assert not isinstance(k.classify(tags, rules()), k.Venue)


NRHP = {"heritage": "2", "heritage:operator": "nrhp", "wikipedia": "en:X", "name": "TEST"}
MH = {"heritage": "2", "heritage:operator": "mhs", "wikipedia": "fr:X", "name": "TEST"}  # French monument historique


@pytest.mark.parametrize(
    "tags",
    [
        # v4, US and France audit (docs/backend/venues/HERITAGE2_AUDIT.md)
        {**NRHP, "building": "yes"},  # plain National Register building (mostly private houses and offices)
        {**NRHP, "building": "yes", "boundary": "protected_area", "protection_title": "protected_site"},
        {**NRHP, "place": "town"},  # settlements and districts are places, not venues
        {**NRHP, "boundary": "protected_area", "protected_area": "historic_district"},
        {**NRHP, "landuse": "residential"},
        {"heritage": "2", "wikipedia": "fr:X", "landuse": "farmyard", "name": "TEST Ferme"},
        {**NRHP, "highway": "residential", "bridge": "yes", "tiger:name_base": "Mill"},  # "Mill Street" segment
        {"heritage": "2", "wikipedia": "fr:X", "highway": "unclassified", "name": "TEST Rue Voie Romaine"},
        {**NRHP, "demolished": "yes"},
        {**NRHP, "building": "yes", "demolished:building": "yes"},
        {"heritage": "2", "wikipedia": "fr:X", "destroyed:building": "church", "name": "TEST"},
        {"heritage": "2", "wikipedia": "en:X", "building": "yes", "club": "social", "name": "TEST Club"},
        {"heritage": "2", "wikipedia": "fr:X", "building": "yes", "healthcare": "yes", "name": "TEST Hôpital"},
        {**NRHP, "building": "yes", "amenity": "social_facility", "social_facility": "nursing_home"},
        {"heritage": "2", "wikipedia": "fr:X", "tourism": "information", "information": "office", "name": "TEST"},
    ],
)
def test_heritage2_v4_exclusions(tags):
    assert not isinstance(k.classify(tags, rules()), k.Venue)


@pytest.mark.parametrize(
    "tags,category",
    [
        ({**NRHP, "building": "yes", "amenity": "theatre"}, "heritage_site"),  # e.g. Ryman Auditorium
        ({**NRHP, "building": "yes", "man_made": "observatory"}, "heritage_site"),
        ({**NRHP, "building": "yes", "attraction": "carousel"}, "heritage_site"),
        ({**NRHP, "building": "yes", "opening_hours": "Tu-Su 10:00-16:00"}, "heritage_site"),
        ({**NRHP, "building": "yes", "tourism": "attraction"}, "heritage_site"),
        ({**NRHP, "landuse": "cemetery"}, "heritage_site"),
        ({**NRHP, "man_made": "bridge"}, "heritage_site"),
        ({**NRHP, "highway": "residential", "bridge": "covered", "name": "TEST Covered Bridge"}, "heritage_site"),
        ({**MH, "building": "yes"}, "heritage_site"),  # hôtel particulier, half-timbered house
        ({**MH, "highway": "secondary", "bridge": "yes"}, "heritage_site"),  # "Pont Vieux"
        ({**MH, "highway": "pedestrian", "area": "yes"}, "heritage_site"),  # public square
        ({**NRHP, "landuse": "farmland", "tourism": "attraction"}, "tourist_attraction"),  # falls through
    ],
)
def test_heritage2_v4_keeps_visitor_destinations(tags, category):
    v = k.classify(tags, rules())
    assert isinstance(v, k.Venue) and v.category == category


@pytest.mark.parametrize(
    "extra",
    [
        {"wikidata": "Q3185521"},  # Joseph Priestley House (official visitor page, v5 curated review)
        {"wikidata": "Q679366"},  # Muscle Shoals Sound Studio
        {"wikipedia": "en:Arvada Flour Mill"},  # no wikidata tag in OSM
    ],
)
def test_heritage2_v5_restores_only_verified_public_sites(extra):
    v = k.classify({**NRHP, "building": "yes", **extra}, rules())
    assert isinstance(v, k.Venue) and v.category == "heritage_site"


def test_heritage2_v5_keeps_the_general_nrhp_exclusion():
    # An unreviewed plain NRHP building (private house) stays excluded; the curated list is not a wildcard.
    assert not isinstance(k.classify({**NRHP, "building": "yes", "wikidata": "Q99999999"}, rules()), k.Venue)
    # Verified ids only apply to heritage=2 objects.
    assert not isinstance(k.classify({"building": "house", "name": "TEST", "wikidata": "Q3185521"}, rules()), k.Venue)


@pytest.mark.parametrize(
    "tags",
    [
        {**NRHP, "highway": "trunk", "bridge": "yes", "bridge:name": "Adams Avenue Bridge", "wikidata": "Q4680294"},
        {**MH, "building": "yes", "wikidata": "Q15953427"},  # "Tribunal de commerce"
    ],
)
def test_heritage2_v5_curated_unsuitable_are_rejected(tags):
    r = k.classify(tags, rules())
    assert isinstance(r, k.Rejected) and r.reason == "curated_unsuitable"


def test_curated_exclusion_does_not_touch_other_objects_with_the_id():
    museum = {"tourism": "museum", "name": "TEST", "wikidata": "Q15953427"}  # no heritage=2: not covered
    assert isinstance(k.classify(museum, rules()), k.Venue)


def test_absent_value_semantics_and_validation():
    from app.domains.discovery.venues.config import _norm_match, _norm_unless, matches

    entry = _norm_unless([{"building": "yes", "amenity": "!*"}], "t")[0]
    assert matches({"building": "yes"}, entry)
    assert not matches({"building": "yes", "amenity": "theatre"}, entry)
    assert not matches({"amenity": "theatre"}, entry)
    with pytest.raises(ValueError, match="only allowed"):
        _norm_match({"amenity": "!*"}, "rule 1")  # not in `match`: the C++ pre-filter needs present keys
    with pytest.raises(ValueError, match="only allowed"):
        _norm_unless([{"building": "yes", "amenity": ["!*", "bar"]}], "t")
    with pytest.raises(ValueError, match="at least one key"):
        _norm_unless([{"amenity": "!*"}], "t")


async def test_cross_border_never_takes_a_venue_of_another_configured_country(session, tmp_path):
    src = await f.source(session, "osm-destinations")
    await f.raw(
        session,
        """insert into destinations (id, name, category, location, country_code, source_id, source_ref)
           values ('00000000-0000-0000-0000-0000000000cb', 'TEST Border Lake', 'lake',
                   'SRID=4326;POINT(71.1 10.5)', 'ZZ', :src, 'way/60')""",
        src=src,
    )
    await f.raw(
        session,
        "insert into destination_osm_refs (osm_type, osm_id, destination_id, role) "
        "values ('way', 60, '00000000-0000-0000-0000-0000000000cb', 'primary')",
    )
    await session.commit()
    res = await run(tmp_path, border_world(), "xb2")
    assert res["counters"]["cross_border_relocated"] == 0
    row = await f.raw(
        session, "select country_code, status from destinations where osm_id = 60 or source_ref = 'way/60'"
    )
    assert row == [("ZZ", "active")]


async def test_nearest_timezone_at_high_latitude_and_backfill_keeps_values(session):
    # Box ends at 10.0 E, 60 N; the venue is ~20 km east of it (0.3 deg of longitude = 16.7 km at 60 N).
    await tz_areas(session, {"Europe/Oslo": (9.0, 59.0, 10.0, 61.0)})
    near = await f.destination(session, "Near Fjord", 60.0, 10.36, tz=None)
    far = await f.destination(session, "Far Away", 0.0, 0.0001, tz="Europe/Paris")
    from app.core.db import get_engine

    async with get_engine().connect() as conn:
        out = await timezones.backfill(conn, progress=lambda _m: None)
    tz = dict(await f.raw(session, "select id, timezone from destinations"))
    assert tz[near] == "Europe/Oslo" and out["timezone_from_nearest_polygon"] == 1
    assert tz[far] == "Europe/Paris"  # unresolved: previous value kept


async def test_import_without_polygons_keeps_existing_timezones(session, tmp_path):
    import dataclasses

    from app.domains.discovery.venues.config import Registry

    await tz_areas(session, {"America/Chicago": (69.9, 9.9, 70.75, 11.1)})
    no_tz = Registry(
        extracts=REG.extracts,
        countries={"IN": dataclasses.replace(REG.countries["IN"], timezone=None)},
        regions=REG.regions,
    )

    async def go(name: str, o) -> None:  # noqa: ANN001
        pbf = o.write(tmp_path / f"{name}.osm")
        await pipeline.run(
            pipeline.Options(extract="test", pbf=str(pbf), work_dir=str(tmp_path / "w")),
            progress=lambda _m: None,
            reg=no_tz,
        )

    await go("p1", world(1))
    await session.execute(text("DELETE FROM timezone_areas"))
    await session.commit()
    await go("p2", world(2))  # renames a venue and changes a boundary: those rows are updated
    rows = dict(await f.raw(session, "select name, timezone from destinations where status = 'active'"))
    assert rows["TEST Point View Renamed"] == "America/Chicago" and rows["TEST Ring Park"] == "America/Chicago"


async def test_timezone_loader_refuses_bad_files(session, tmp_path):
    from app.core.db import get_engine

    def zf(name: str, tzids: list[str]) -> Path:
        z = tmp_path / name
        feats = [
            {
                "type": "Feature",
                "properties": {"tzid": t},
                "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]},
            }
            for t in tzids
        ]
        with zipfile.ZipFile(z, "w") as zz:
            zz.writestr("combined.json", json.dumps({"type": "FeatureCollection", "features": feats}))
        return z

    await tz_areas(session, {"Europe/Oslo": (9.0, 59.0, 10.0, 61.0)})
    async with get_engine().connect() as conn:
        with pytest.raises(ValueError, match="minimum"):
            await timezones.load(conn, zf("few.zip", ["Europe/Oslo"]), "x", progress=lambda _m: None)
        with pytest.raises(ValueError, match="unknown"):
            await timezones.load(conn, zf("bad.zip", ["Mars/Olympus"]), "x", progress=lambda _m: None, min_zones=1)
    assert await f.raw(session, "select tzid from timezone_areas") == [("Europe/Oslo",)]  # old release kept
