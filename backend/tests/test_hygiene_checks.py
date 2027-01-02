"""Geographic, category and identity checks of catalogue hygiene (T05). Synthetic geography only."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.domains.discovery import ingestion
from app.domains.discovery.venues import duplicates, geo_validation, hygiene
from app.domains.discovery.venues.config import rules
from app.domains.discovery.venues.geo_validation import category_problems, coordinate_problems, is_sensitive
from tests import factories as f
from tests import hygiene_data as h


def codes(blockers: list[hygiene.Blocker]) -> list[str]:
    return [b.code for b in blockers]


def test_coordinate_range_and_latitude_longitude_order() -> None:
    assert coordinate_problems(19.0, 72.8) == []
    assert codes(coordinate_problems(172.8, 19.0)) == ["coordinates_swapped"]
    for lat, lon in ((200.0, 100.0), (91.0, 100.0), (float("inf"), 1.0), (1.0, float("nan"))):
        assert codes(coordinate_problems(lat, lon)) == ["coordinates_out_of_range"]
    assert codes(coordinate_problems(0.0, 0.0)) == ["coordinates_null_island"]


def test_category_and_sensitivity() -> None:
    assert category_problems("beach") == [] and category_problems("hill_station") == []
    assert codes(category_problems("residence")) == ["unknown_category"]
    assert is_sensitive("religious_site") and is_sensitive("monument", "memorial")
    assert not is_sensitive("monument") and not is_sensitive("park") and not is_sensitive("unknown")


def test_the_wikidata_job_stays_disabled() -> None:
    """CAT-06: it would create second records of existing venues."""
    assert Settings.model_fields["wikidata_ingestion_enabled"].default is False


async def test_disabled_wikidata_job_ingests_nothing(session, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    async def forbidden(*_: object, **__: object) -> None:
        raise AssertionError("the disabled job called ingestion")

    monkeypatch.setattr(ingestion, "ingest_bbox", forbidden)
    await ingestion.ingest_job(session, {"bbox": [70.0, 10.0, 70.1, 10.1]})


# --- Name evidence and pair classification (pure) ----------------------------------------------


def names(*values: str) -> duplicates.Names:
    return duplicates.names_of(values, rules())


def pair(point_m: float, edge_m: float | None = None, **kw) -> duplicates.Pair:  # noqa: ANN003
    values = {
        "compatible": True,
        "same_category": True,
        "overlap": None,
        "a_holds_b": False,
        "b_holds_a": False,
        "area_a": None,
        "area_b": None,
    }
    return duplicates.Pair(point_m=point_m, edge_m=point_m if edge_m is None else edge_m, **(values | kw))


def test_boundary_edges_count_when_points_are_far_apart() -> None:
    shore = names("TEST Long Shore Beach")
    assert duplicates.classify_pair(shore, shore, pair(2200, 9)) == ("likely", None)
    assert duplicates.classify_pair(shore, shore, pair(2200, 2000)) is None


def test_same_name_bands_and_categories() -> None:
    a, b = names("TEST Freedom Park"), names("Freedom Park TEST")
    other = {"compatible": False, "same_category": False}
    assert duplicates.classify_pair(a, b, pair(80, **other)) == ("likely", None)
    assert duplicates.classify_pair(a, b, pair(250, **other)) == ("review", None)
    assert duplicates.classify_pair(a, b, pair(250)) == ("likely", None)
    assert duplicates.classify_pair(a, b, pair(800)) == ("review", None)
    assert duplicates.classify_pair(a, b, pair(1500)) is None


def test_name_without_category_word_and_spelling_variants() -> None:
    fort, mount = names("TEST Lohagarh Fort"), names("TEST Lohagarh")
    assert duplicates.classify_pair(fort, mount, pair(50)) == ("likely", None)
    other = {"compatible": False, "same_category": False}
    assert duplicates.classify_pair(fort, mount, pair(50, **other)) == ("review", None)
    market, spelled = names("TEST Yeshwantpur Market"), names("TEST Yeshwanthpur Market")
    assert duplicates.classify_pair(market, spelled, pair(60)) == ("likely", None)
    assert duplicates.classify_pair(market, spelled, pair(200)) == ("review", None)
    assert duplicates.classify_pair(market, spelled, pair(600)) is None
    assert duplicates.classify_pair(names("TEST Gate 11 Lawn"), names("TEST Gate 12 Lawn"), pair(20)) is None
    assert duplicates.classify_pair(names("TEST Red Lake"), names("TEST Blue Hill"), pair(5)) is None


def test_names_made_of_category_words_identify_nothing() -> None:
    assert names("Park").full == frozenset() and names("The Beach", None).tokens == frozenset()


def test_localized_names_match_across_scripts() -> None:
    a = duplicates.names_of(["TEST Hill", "लोहगड"], rules())
    assert duplicates.classify_pair(a, names("लोहगड"), pair(40)) == ("likely", None)


def test_parent_and_child_are_not_duplicates() -> None:
    park, stage = names("TEST Bastion Fort"), names("TEST Bastion Amphitheatre")
    assert duplicates.classify_pair(park, stage, pair(150, 0, a_holds_b=True)) == ("parent_child", "b")
    assert duplicates.classify_pair(stage, park, pair(150, 0, b_holds_a=True)) == ("parent_child", "a")
    nested = pair(150, 0, a_holds_b=True, b_holds_a=True, area_a=10.0, area_b=500.0)
    assert duplicates.classify_pair(stage, park, nested) == ("parent_child", "a")
    # Containment without a related name is not a candidate.
    assert duplicates.classify_pair(park, names("Corner Cafe"), pair(150, 0, a_holds_b=True)) is None


# --- Region, geometry and launch area (PostGIS) ------------------------------------------------

# An L-shaped state: its bounding box covers (10.8, 70.8), its territory does not.
L_STATE = "MULTIPOLYGON(((70 10, 71 10, 71 10.4, 70.4 10.4, 70.4 11, 70 11, 70 10)))"


async def test_region_membership_uses_the_boundary_not_its_bounding_box(session) -> None:  # noqa: ANN001
    await h.state(session, "TEST L State", L_STATE)
    check = geo_validation.location_problems
    assert await check(session, 10.2, 70.8, "IN", "TEST L State") == []
    assert await check(session, 10.8, 70.2, "IN", "TEST L State") == []
    assert codes(await check(session, 10.8, 70.8, "IN", "TEST L State")) == ["outside_admin_region"]
    # Just past the border, as the importer tolerates for coasts.
    assert await check(session, 9.995, 70.8, "IN", "TEST L State") == []
    assert codes(await check(session, 70.8, 10.2, "IN", "TEST L State")) == ["coordinates_swapped"]
    # No stored boundary for the claim: nothing can be verified here.
    assert await check(session, 10.8, 70.8, "IN", "TEST Unmapped State") == []


async def test_country_boundary_membership(session) -> None:  # noqa: ANN001
    await h.state(session, "TEST Country", h.box(70.5, 10.5, 0.5), kind="country")
    assert await geo_validation.location_problems(session, 10.5, 70.5, "IN") == []
    assert codes(await geo_validation.location_problems(session, 12.0, 70.5, "IN")) == ["outside_country"]


async def test_boundary_validity_multipolygons_and_point_consistency(session) -> None:  # noqa: ANN001
    check = geo_validation.geometry_problems
    parts = "MULTIPOLYGON(((70 10,70.001 10,70.001 10.001,70 10.001,70 10)),"
    parts += "((70.01 10,70.011 10,70.011 10.001,70.01 10.001,70.01 10)))"
    split = await h.destination(session, "TEST Split Shore", 10.0005, 70.0105, boundary=parts)
    assert await check(session, split, "A") == []
    bowtie = "MULTIPOLYGON(((70 10,70.01 10.01,70.01 10,70 10.01,70 10)))"
    crossed = await h.destination(session, "TEST Crossed", 10.005, 70.005, boundary=bowtie)
    assert codes(await check(session, crossed)) == ["boundary_invalid"]
    # The other checks cope with the invalid polygon.
    assert "boundary_invalid" in codes(await hygiene.publication_blockers(session, crossed))
    assert await duplicates.find_candidates(session, country="IN") == []
    astray = await h.destination(session, "TEST Astray", 10.02, 70.0005, boundary=h.box(70.0005, 10.0005, 0.0005))
    assert codes(await check(session, astray)) == ["point_outside_boundary"]
    point = await h.destination(session, "TEST Pin", 10.0, 70.0)
    assert await check(session, point) == [] and await check(session, point, "C") == []
    assert codes(await check(session, point, "A")) == ["boundary_missing"]


async def test_launch_area_membership(session) -> None:  # noqa: ANN001
    inside = await h.destination(session, "TEST Near", 10.0, 70.005)
    outside = await h.destination(session, "TEST Far", 10.0, 70.5)
    await h.launch_area(session, "TEST-CIRCLE", center=(10.0, 70.0), radius_m=2000)
    await h.launch_area(session, "TEST-POLY", boundary=h.box(70.0, 10.0, 0.05))
    await h.launch_area(session, "TEST-LABEL")
    await h.launch_area(session, "TEST-ABROAD", country="LK")
    check = geo_validation.launch_area_problems
    for code in ("TEST-CIRCLE", "TEST-POLY"):
        assert await check(session, inside, code) == []
        assert codes(await check(session, outside, code)) == ["outside_launch_area"]
    assert await check(session, outside, "TEST-LABEL") == [] and await check(session, outside, None) == []
    assert codes(await check(session, inside, "TEST-ABROAD")) == ["launch_area_country_mismatch"]


# --- Source identity ---------------------------------------------------------------------------


async def test_source_identity_conflicts(session) -> None:  # noqa: ANN001
    first = await h.destination(session, "TEST Original", 10.0, 70.0, osm_type="way", osm_id=111)
    by_columns = await h.destination(session, "TEST Other", 11.0, 71.0, osm_type="way", osm_id=111)
    by_ref = await h.destination(session, "TEST Third", 12.0, 72.0, source_ref="way/111")
    by_link = await h.destination(session, "TEST Fourth", 13.0, 73.0)
    await h.osm_ref(session, "node", 222, by_link)
    claimed = await h.destination(session, "TEST Fifth", 14.0, 74.0, osm_type="node", osm_id=222)
    await h.destination(session, "TEST Retired", 15.0, 75.0, osm_type="way", osm_id=111, status="inactive")
    found = dict(await duplicates.identity_conflicts(session))
    assert set(found["way/111"]) == {first, by_columns, by_ref}
    assert set(found["node/222"]) == {by_link, claimed}
    assert [ref for ref, _ in await duplicates.identity_conflicts(session, by_link)] == ["node/222"]
    clean = await f.destination(session, "Clean", 16.0, 76.0)
    assert await duplicates.identity_conflicts(session, clean) == []
