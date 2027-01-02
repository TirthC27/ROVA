"""Lane C (spec 19-22) on synthetic geometry: invented names, places in open ocean or arbitrary coordinates."""

from __future__ import annotations

import math
import uuid

import pytest
from sqlalchemy import text

from app.core.db import get_engine, get_sessionmaker
from app.domains.discovery.venues.config import rules
from app.domains.discovery.venues.duplicates import names_of
from app.domains.discovery.venues.global_processing import spatial
from app.domains.discovery.venues.global_processing.spatial import grouping, readiness

SCHEMA = "lane_c_test"
LAT, LON = 10.0, 60.0  # no real place


def _pt(east_m: float = 0, north_m: float = 0) -> tuple[float, float]:
    return LON + east_m / (111_320 * math.cos(math.radians(LAT))), LAT + north_m / 110_600


def _box(west: float, south: float, east: float, north: float) -> str:
    ring = [_pt(west, south), _pt(east, south), _pt(east, north), _pt(west, north), _pt(west, south)]
    return "MULTIPOLYGON(((" + ",".join(f"{x:.7f} {y:.7f}" for x, y in ring) + ")))"


def _id(n: int) -> uuid.UUID:
    return uuid.UUID(int=n)


async def _seed(rows: list[dict]) -> None:
    async with get_sessionmaker()() as s:
        source = uuid.uuid4()
        await s.execute(
            text(
                "INSERT INTO data_sources (id, key, name, kind, license_name, attribution_text) "
                "VALUES (:id, 'synthetic', 'Synthetic', 'destinations', 'none', 'none')"
            ),
            {"id": source},
        )
        # A country polygon around the scenario and another one next to it.
        for n, (cc, box) in enumerate((("IN", _box(-20_000, -20_000, 20_000, 20_000)),
                                       ("AE", _box(20_000, -20_000, 60_000, 20_000)))):  # fmt: skip
            await s.execute(
                text(
                    "INSERT INTO places (id, kind, name, country_code, location, boundary, source_id, source_ref) "
                    "VALUES (:id, 'country', 'Synthetic', :cc, ST_Centroid(ST_GeogFromText(:b)), "
                    "ST_GeogFromText(:b), :s, :ref)"
                ),
                {"id": uuid.uuid4(), "cc": cc, "b": box, "s": source, "ref": f"relation/{n}"},
            )
        for r in rows:
            east, north = r.get("at", (0, 0))
            lon, lat = _pt(east, north)
            boundary = r.get("box")
            await s.execute(
                text(
                    "INSERT INTO destinations (id, name, category, subcategory, location, boundary, boundary_type, "
                    "boundary_confidence, boundary_area_m2, country_code, source_id, source_ref, website) VALUES "
                    "(:id, :name, :category, :sub, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), "
                    "ST_GeogFromText(CAST(:b AS text)), :bt, :bc, ST_Area(ST_GeogFromText(CAST(:b AS text))), "
                    "'IN', :s, :ref, :web)"
                ),
                {
                    "id": _id(r["n"]), "name": r["name"], "category": r["category"], "sub": r.get("sub"),
                    "lon": lon, "lat": lat, "b": _box(*boundary) if boundary else None,
                    "bt": "mapped" if boundary else "none", "bc": "high" if boundary else None,
                    "s": source, "ref": f"node/{r['n']}", "web": r.get("web"),
                },
            )  # fmt: skip
        await s.commit()


SCENARIO = [
    # Juhu geometry: two pieces of one beach, points about 2.2 km apart, edges about 9 m apart.
    {"n": 1, "name": "Synthetic Sands Beach", "category": "beach", "at": (0, 0), "box": (-100, -50, 1000, 50)},
    {"n": 2, "name": "Synthetic Sands Beach", "category": "beach", "at": (2200, 0), "box": (1009, -50, 2300, 50)},
    # Two branches of one chain, 2 km apart, and a second chain with branches 600 m apart.
    {"n": 3, "name": "Zentro Coffee", "category": "market", "at": (0, 3000)},
    {"n": 4, "name": "Zentro Coffee", "category": "market", "at": (2000, 3000)},
    {"n": 5, "name": "Bluepeak Books", "category": "market", "at": (0, 4000)},
    {"n": 6, "name": "Bluepeak Books", "category": "market", "at": (600, 4000)},
    # A restaurant inside a mall.
    {"n": 7, "name": "Orchid Galleria", "category": "shopping_mall", "at": (0, 6000), "box": (-100, 5900, 100, 6100)},
    {"n": 8, "name": "Saffron Table", "category": "cultural_attraction", "at": (20, 6010)},
    # A fort and its entrance gate.
    {"n": 9, "name": "Quillon Fort", "category": "fort", "at": (0, 8000), "box": (-150, 7850, 150, 8150)},
    {"n": 10, "name": "Quillon Fort Main Gate", "category": "monument", "at": (160, 8000)},
    # A large park overlapping unrelated venues, a religious site among them.
    {"n": 11, "name": "Meridian Park", "category": "park", "at": (8000, 0), "box": (6000, -2000, 10000, 2000)},
    {"n": 12, "name": "Lantern Shrine", "category": "religious_site", "at": (7000, 500)},
    {"n": 13, "name": "Harbour Museum", "category": "museum", "at": (9000, -500)},
    # A~B~C: A-B and B-C within the cross-source radius, A-C not.
    {"n": 14, "name": "Cobalt Viewing Steps", "category": "viewpoint", "at": (0, -3000)},
    {"n": 15, "name": "Cobalt Viewing Steps", "category": "viewpoint", "at": (250, -3000)},
    {"n": 16, "name": "Cobalt Viewing Steps", "category": "viewpoint", "at": (500, -3000)},
    # Adjacent areas with similar but different names: edges 10 m apart, points 800 m apart.
    {"n": 18, "name": "Zellmar Eastfork Wetland", "category": "lake", "at": (0, -6000),
     "box": (-100, -6050, 395, -5950)},
    {"n": 19, "name": "Zellmar Westfork Wetland", "category": "lake", "at": (800, -6000),
     "box": (405, -6050, 900, -5950)},
    # Geography: inside the neighbouring country.
    {"n": 17, "name": "Farside Obelisk", "category": "monument", "at": (40_000, 0)},
]  # fmt: skip


@pytest.fixture
async def built():  # noqa: ANN201
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE"))
    await _seed(SCENARIO)
    stats = await spatial.build(engine, SCHEMA, progress=lambda _: None)
    async with engine.connect() as conn:
        results = await spatial.load(conn, SCHEMA, [_id(r["n"]) for r in SCENARIO])
        exported = {
            name: [row async for row in spatial.export_rows(conn, SCHEMA, name)]
            for name in ("duplicate_candidates", "duplicate_groups", "parent_child")
        }
    yield stats, {i.int: r for i, r in results.items()}, exported, engine
    async with engine.begin() as conn:
        await conn.execute(text(f"DROP SCHEMA {SCHEMA} CASCADE"))


async def test_scenario(built):
    stats, result, exported, engine = built
    pairs = {
        (uuid.UUID(r["first_destination_id"]).int, uuid.UUID(r["second_destination_id"]).int): r
        for r in exported["duplicate_candidates"]
    }

    juhu = pairs[(1, 2)]
    assert juhu["point_m"] == pytest.approx(2200, rel=0.02)
    assert juhu["edge_m"] == pytest.approx(9, abs=2)
    assert juhu["tier"] == "likely" and juhu["review_required"]
    assert result[1].duplicate_group_id == result[2].duplicate_group_id == juhu["group_id"]

    assert pairs[(18, 19)]["tier"] == "review" and pairs[(18, 19)]["confidence"] == "LOW"
    assert result[18].duplicate_group_id is None and result[19].duplicate_group_id is None

    assert (3, 4) not in pairs  # branches far apart
    assert pairs[(5, 6)]["tier"] == "review"
    assert result[5].duplicate_group_id is None
    assert (7, 8) not in pairs and (9, 10) not in pairs

    # Chaining: A~B and B~C are likely, A~C only needs review, so the three never form one group.
    assert pairs[(14, 15)]["tier"] == pairs[(15, 16)]["tier"] == "likely"
    assert pairs[(14, 16)]["tier"] == "review" and pairs[(14, 16)]["group_id"] is None
    for group in exported["duplicate_groups"]:
        members = sorted(uuid.UUID(m).int for m in group["member_ids"])
        assert all((a, b) in pairs for i, a in enumerate(members) for b in members[i + 1 :])
        assert not {14, 16} <= set(members)

    parent = {uuid.UUID(r["child_destination_id"]).int: uuid.UUID(r["parent_destination_id"]).int
              for r in exported["parent_child"]}  # fmt: skip
    assert parent[8] == 7 and parent[10] == 9
    assert 12 not in parent and 13 not in parent  # containment in a park alone is not a relationship
    assert not any(parent.get(p) == c for c, p in parent.items())
    assert result[8].parent_candidate_id == _id(7)

    assert {i.issue_code for i in result[17].issues} >= {"country_mismatch"}
    assert result[12].geofence_uses["crowd_aggregation"] == "restricted"
    assert result[12].geofence_uses["nearby_discovery"] == "suitable"
    assert result[12].geofence_state == "review_required" and result[12].suggested_radius_m is None
    assert result[13].geofence_estimated and result[13].suggested_radius_m == 90
    assert result[11].boundary_class == "mapped" and result[11].geofence_state == "boundary_candidate"
    for r in result.values():
        assert {a.dimension.value for a in r.assessments} == {
            "geographic_quality", "boundary_quality", "duplicate_risk", "parent_child_risk"
        }  # fmt: skip
    assert stats["candidates"] == len(pairs) and stats["assessed"] == len(SCENARIO)

    # A second run reuses every completed step and changes nothing.
    again = await spatial.build(engine, SCHEMA, progress=lambda _: None)
    assert again["candidates"] == stats["candidates"] and again["groups"] == stats["groups"]
    async with engine.connect() as conn:
        # The catalogue was only read.
        assert (await conn.execute(text("SELECT count(*) FROM destinations"))).scalar_one() == len(SCENARIO)


def _facts(**over):
    base = {
        "lat": 10.1234567, "lon": 60.1234567, "category": "park", "subcategory": None,
        "crowd_contribution_eligible": True, "boundary_type": "mapped", "boundary_flags": [], "claimed_mapped": True,
        "claimed_country_polygon": True, "near_claimed": True, "swapped_in_claimed": False, "other_country": None,
        "region_mapped": False, "in_region": False, "place_state": "ok", "geometry_type": "Polygon", "empty": False,
        "valid": True, "invalid_reason": None, "offset_m": 0.0, "x_span": 0.01, "area_m2": 5000.0,
        "dup_geometry_n": 1, "dup_point_n": 1,
    }  # fmt: skip
    return base | over


def _codes(**over):
    issues, correction = readiness.geography_issues(_facts(**over))
    return {i.issue_code: i for i in issues}, correction


def test_geography_rules():
    assert _codes()[0] == {}
    assert _codes(lat=0.0, lon=0.0)[0]["coordinates_null_island"].action == "invalidate"
    codes, correction = _codes(lat=120.0, lon=19.5)
    assert "coordinates_swapped" in codes and correction == "swap_lat_lon"
    codes, correction = _codes(near_claimed=False, swapped_in_claimed=True)
    assert "coordinates_swapped" in codes and correction == "swap_lat_lon"
    # Without a country polygon, being outside the state polygons is not a finding worth a review.
    assert _codes(near_claimed=False, claimed_country_polygon=False)[0]["outside_mapped_regions"].action == "none"
    assert "point_outside_boundary" not in _codes(offset_m=250.0)[0]  # concave notch or shoreline
    assert "point_outside_boundary" in _codes(offset_m=900.0)[0]
    assert "boundary_invalid" in _codes(valid=False, offset_m=None)[0]
    assert "geometry_spans_antimeridian" in _codes(x_span=359.0)[0]
    assert "boundary_suspiciously_large" in _codes(area_m2=6e8)[0]


def test_geofence_readiness_has_no_universal_radius():
    for category in ("beach", "waterfall", "shopping_district", "religious_site", "cafe", "hill_station", "fort"):
        f = _facts(category=category, geometry_type=None)
        state, estimated, radius, uses, _ = readiness.geofence(f, [])
        assert (state, estimated, radius, uses["entry"]) == ("review_required", False, None, "review_required")
    assert readiness.geofence(_facts(category="national_park"), [])[0] == "review_required"
    assert readiness.geofence(_facts(boundary_flags=["degenerate"]), [])[0] == "review_required"
    assert readiness.geofence(_facts(crowd_contribution_eligible=False), [])[3]["presence"] == "restricted"
    assert readiness.boundary_class(_facts(geometry_type=None)) == "point_only"
    assert readiness.boundary_class(_facts(boundary_type="associated")) == "associated"


def _side(n, name, category="park", **kw):
    return grouping.Side(id=_id(n), names=names_of([name], rules()), category=category, **kw)


def _judge(a, b, distance, **kw):
    return grouping.judge(
        a, b, point_m=distance, edge_m=distance, overlap=None, a_holds_b=False, b_holds_a=False, area_a=None,
        area_b=None, **kw,
    )  # fmt: skip


def test_pair_judgement():
    a, b = _side(1, "Amber Grove"), _side(2, "Amber Grove")
    assert _judge(a, b, 50).confidence == "HIGH"
    assert _judge(a, b, 200, common_name=True).tier == "review"  # chain or generic name
    assert _judge(a, b, 500, common_name=True) is None
    # A common name identifies nothing by itself, however close; identical geometry does.
    assert _judge(a, b, 20, common_name=True).tier == "review"
    assert _judge(a, b, 20, common_name=True, identical_geometry=True).tier == "likely"
    # Sibling features told apart by a number or letter are never likely duplicates.
    for first, second in (("Stone Row (A)", "Stone Row (B)"), ("Amber Terminal 1", "Amber Terminal 2")):
        pair = _judge(_side(1, first), _side(2, second), 20)
        assert pair is None or (pair.tier == "review" and "different_designator" in pair.conflicting)
    assert _judge(a, b, 1500) is None
    different = _side(2, "Amber Grove", website="b.example"), _side(1, "Amber Grove", website="a.example")
    assert _judge(*different, 50).tier == "review"
    # Another script: only a shared website, never grouped from that alone.
    other = _side(2, "हरित वन", website="a.example")
    found = _judge(_side(1, "Amber Grove", website="a.example"), other, 50)
    assert found.tier == "review" and found.matching["shared_website"]
    assert _judge(_side(1, "Amber Grove"), other, 50) is None


def test_similar_spelling_is_likely_only_within_the_cross_source_radius():
    a = _side(1, "Zellmar Eastfork Wetland", "lake")
    b = _side(2, "Zellmar Westfork Wetland", "lake")

    def judge(point_m, overlap=None, **kw):
        return grouping.judge(
            a, b, point_m=point_m, edge_m=5, overlap=overlap, a_holds_b=False, b_holds_a=False, area_a=None,
            area_b=None, **kw,
        )  # fmt: skip

    assert judge(800).tier == "review"
    assert judge(200).tier == "likely"
    assert judge(800, overlap=0.9).tier == "likely"
    assert judge(800, identical_geometry=True).tier == "likely"
    assert judge(800, shared_source=True).tier == "likely"


def test_grouping_never_chains_and_caps_candidates():
    def c(a, b):
        return grouping.Candidate(
            first=_id(a), second=_id(b), tier="likely", confidence="HIGH", matching={}, point_m=1, edge_m=1,
            overlap=None,
        )  # fmt: skip

    assert grouping.groups([c(1, 2), c(2, 3)]) == [[_id(1), _id(2)]]
    assert grouping.groups([c(1, 2), c(2, 3), c(1, 3)]) == [[_id(1), _id(2), _id(3)]]
    kept, dropped = grouping.cap([c(1, n) for n in range(2, 40)], limit=5)
    assert (len(kept), dropped) == (5, 33)
    assert grouping.canonical([_id(1), _id(2)], {_id(1): (1,), _id(2): (1,)}) is None
