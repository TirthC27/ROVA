"""OSM venue pipeline against real PostGIS: extraction, boundaries (Types A/B/C), geometry validation,
deduplication, attribution, idempotency, incremental updates and interrupted-run recovery.

Synthetic data (tests/osm_builder.py, names start with TEST) covers each rule precisely; the real Goa fixture
(tests/fixtures/osm/goa_sample.osm.pbf, ODbL, © OpenStreetMap contributors) checks real-world mapping."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text

from app.domains.discovery.venues import pipeline, staging
from app.domains.discovery.venues.config import Country, Extract, Region, Registry
from tests import factories as f
from tests.osm_builder import Osm, base_world

pytest.importorskip("osmium")
FIXTURE = Path(__file__).parent / "fixtures" / "osm" / "goa_sample.osm.pbf"

IN = Country(
    code="IN",
    name="India",
    extract="test",
    timezone="Asia/Kolkata",
    timezone_by_region={},
    languages=["hi"],
    region_levels=[4],
    district_levels=[5],
    locality_levels=[8],
    refresh_days=7,
)
REG = Registry(
    extracts={"test": Extract("test", "https://example.test/test.osm.pbf", None, ["IN"])},
    countries={"IN": IN},
    regions={"goa": Region("goa", "IN", "test", "Goa")},
)


def world(v: int = 1) -> Osm:
    o = base_world()
    # Type A beach polygon with a duplicate named node inside (merged) and a distinct attraction (kept).
    o.box(1, 70.15, 10.15, 0.002, natural="beach", name="TEST Sunny Beach")
    o.node(101, 70.1505, 10.1505, natural="beach", name="TEST Sunny Beach")
    o.node(102, 70.1495, 10.1495, tourism="attraction", name="TEST Art Wall")
    o.node(114, 70.1502, 10.1498, amenity="restaurant", name="TEST Sunny Beach Restaurant")  # never imported
    # Type C point-only viewpoint; renamed in v2.
    o.node(
        103, 70.3, 10.3, version=v, tourism="viewpoint", name="TEST Point View" if v == 1 else "TEST Point View Renamed"
    )
    # Type B by name: notable temple node inside a named temple building.
    o.box(2, 70.4, 10.4, 0.0003, building="temple", name="TEST Shiva Temple")
    o.node(104, 70.4, 10.4, amenity="place_of_worship", religion="hindu", wikidata="Q123", name="TEST Shiva Temple")
    # Type B by building type: historic church node inside an unnamed church building.
    o.box(3, 70.45, 10.45, 0.0003, building="church")
    o.node(105, 70.45, 10.45, amenity="place_of_worship", religion="christian", historic="yes", name="TEST Old Church")
    # No association with a nearby building that does not contain the point.
    o.box(4, 70.5, 10.5, 0.0003, building="museum")
    o.node(106, 70.502, 10.5, tourism="museum", name="TEST City Museum")
    # Multipolygon with a hole; the outer ring grows in v2 (boundary change).
    d = 0.01 if v == 1 else 0.012
    o.box(5, 70.25, 10.25, d)
    o.box(6, 70.25, 10.25, 0.003)
    o.relation(
        2000,
        [("way", 5, "outer"), ("way", 6, "inner")],
        type="multipolygon",
        leisure="park",
        name="TEST Ring Park",
        version=v,
    )
    # Self-intersecting ("bow-tie") garden.
    o.ring(
        7, [(70.35, 10.35), (70.36, 10.36), (70.36, 10.35), (70.35, 10.36)], leisure="garden", name="TEST Bowtie Garden"
    )
    # Two nodes of the same waterfall 30 m apart (merged) and two distinct viewpoints with one name 2 km apart.
    o.node(108, 70.55, 10.55, waterway="waterfall", name="TEST Twin Falls")
    o.node(109, 70.5503, 10.5501, waterway="waterfall", name="TEST Twin Falls")
    if v != 2:
        o.node(110, 70.12, 10.12, tourism="viewpoint", name="TEST Sunset Point")
    o.node(111, 70.12, 10.138, tourism="viewpoint", name="TEST Sunset Point")
    # Oversized beach polygon (> 30 km²): boundary rejected, venue kept as point-only.
    o.box(8, 70.8, 10.8, 0.05, natural="beach", name="TEST Huge Beach")
    o.node(112, 75.0, 15.0, natural="beach", name="TEST Outside Beach")  # outside the country
    o.node(113, 70.21, 10.21, leisure="park", access="private", name="TEST Private Park")
    return o


async def run(tmp_path: Path, o: Osm, name: str, **kw) -> dict:  # noqa: ANN003
    pbf = o.write(tmp_path / f"{name}.osm")
    opts = pipeline.Options(extract="test", pbf=str(pbf), work_dir=str(tmp_path / "work"), **kw)
    return await pipeline.run(opts, progress=lambda _m: None, reg=REG)


async def venues(session) -> dict[str, tuple]:  # noqa: ANN001
    rows = await f.raw(
        session,
        """select name, category, subcategory, boundary_type, boundary_confidence, status, inactive_reason,
                  osm_type || '/' || osm_id, admin_region, locality, country_code, timezone, id::text,
                  crowd_contribution_eligible, boundary_source_ref, boundary_flags, round(boundary_area_m2)
           from destinations order by name, osm_id""",
    )
    return {f"{r[0]}|{r[7]}": r for r in rows}


async def test_country_area_from_subdivisions_creates_no_synthetic_places(session, tmp_path):
    """Without an assemblable national relation the states (ISO 3166-2 prefix) stand in for the country area
    under negative ids (staging.assign_admin). Those stand-ins are not OSM objects and must not become places
    (they used to be stored as kind `country` named after each state, with `relation/-<id>`)."""
    o = world()
    del o.relations[1000]
    res = await run(tmp_path, o, "nocountry")
    assert res["status"] == "succeeded"
    places = await f.raw(session, "select kind, name, source_ref from places order by source_ref")
    assert ("state", "TEST State", "relation/1001") in places
    assert not [p for p in places if p[2].startswith("relation/-") or p[0] == "country"]
    v = await venues(session)
    assert v["TEST Sunny Beach|way/1"][8:11] == ("TEST State", "TEST Town", "IN")


async def test_pipeline_end_to_end_boundaries_dedup_attribution(client, session, tmp_path):
    res = await run(tmp_path, world(), "w1")
    assert res["status"] == "succeeded"
    v = await venues(session)
    names = sorted({k.split("|")[0] for k in v})
    assert "TEST Sunny Beach Restaurant" not in names and "TEST Outside Beach" not in names
    assert "TEST Private Park" not in names
    beach = v["TEST Sunny Beach|way/1"]
    assert beach[3:5] == ("mapped", "high") and beach[8:12] == ("TEST State", "TEST Town", "IN", "Asia/Kolkata")
    assert "TEST Sunny Beach|node/101" not in v  # merged into the polygon
    assert v["TEST Art Wall|node/102"][3] == "none"  # distinct venue inside the beach is kept
    assert v["TEST Point View|node/103"][3:5] == ("none", None)
    temple = v["TEST Shiva Temple|node/104"]
    assert temple[2:5] == ("temple", "associated", "medium") and temple[14] == "way/2"
    assert temple[13] is False  # religious sites are not eligible for automatic crowd contribution
    church = v["TEST Old Church|node/105"]
    assert church[3:5] == ("associated", "low") and church[14] == "way/3"
    assert v["TEST City Museum|node/106"][3] == "none"  # nearest building is not enough evidence
    park = v["TEST Ring Park|relation/2000"]
    assert park[3] == "mapped"
    # outer 0.02° square minus 0.006° hole ≈ (2.19 km)² - (0.66 km)²
    assert 4.3e6 < park[16] < 4.5e6
    bowtie = v["TEST Bowtie Garden|way/7"]
    assert bowtie[3] == "none" and bowtie[5] == "active"  # unusable geometry rejected, venue kept
    assert len([k for k in v if k.startswith("TEST Twin Falls")]) == 1
    assert len([k for k in v if k.startswith("TEST Sunset Point")]) == 2  # same name, 2 km apart: distinct
    huge = v["TEST Huge Beach|way/8"]
    assert huge[3] == "none" and huge[15] == ["oversized"]  # no boundary stored; the rejection is recorded
    refs = await f.raw(session, "select osm_type || '/' || osm_id, role from destination_osm_refs order by 1")
    assert ("node/101", "merged") in refs and ("way/1", "primary") in refs
    places = await f.raw(session, "select kind, name from places order by kind, name")
    assert places == [("city", "TEST Town"), ("country", "TEST Country"), ("state", "TEST State")]
    st = res["staging"]
    assert st["merged"] == {"point_in_polygon": 1, "point_duplicate": 1}
    assert res["counters"]["boundary_oversized_rejected"] == 1
    assert res["counters"]["associated_by_name"] == 1 and res["counters"]["associated_by_building_type"] == 1

    # Constraint: geometry is stored only with a boundary type, and vice versa.
    bad = await f.raw(
        session,
        "select count(*) from destinations where (boundary is null) <> (boundary_type = 'none')",
    )
    assert bad == [(0,)]


async def test_reimport_is_idempotent(session, tmp_path):
    first = await run(tmp_path, world(), "w1")
    before = await venues(session)
    second = await run(tmp_path, world(), "w1b")
    after = await venues(session)
    assert before == after
    assert second["counters"].get("inserted", 0) == 0 and second["counters"].get("updated", 0) == 0
    assert second["counters"]["unchanged"] == first["counters"]["inserted"]
    assert (await f.raw(session, "select count(*) from destinations"))[0][0] == len(before)


async def test_small_write_batches_with_pause_give_the_same_result(session, tmp_path, monkeypatch):
    """ROVA_VENUE_WRITE_BATCH / _PAUSE_MS / _ASYNC_COMMIT only change transaction sizes, not the result."""
    from app.core.config import get_settings
    from app.domains.discovery.venues import upsert

    small = get_settings().model_copy(
        update={"venue_write_batch": 1, "venue_write_pause_ms": 1, "venue_write_async_commit": True}
    )
    monkeypatch.setattr(upsert, "get_settings", lambda: small)
    monkeypatch.setattr(pipeline, "get_settings", lambda: small)
    first = await run(tmp_path, world(), "b1")
    assert first["write_settings"] == {"batch": 1, "pause_ms": 1, "async_commit": True}
    assert first["counters"]["write_batches"] > 1
    batched = await venues(session)
    refs = await f.raw(session, "select osm_type, osm_id, destination_id, role from destination_osm_refs order by 1, 2")
    monkeypatch.undo()
    second = await run(tmp_path, world(), "b2")  # default settings: one write batch
    assert second["counters"]["write_batches"] == 1
    assert second["counters"].get("inserted", 0) == 0 and second["counters"].get("updated", 0) == 0
    assert second["counters"]["osm_refs_upserted"] == first["counters"]["osm_refs_upserted"] == len(refs)
    assert await venues(session) == batched
    assert (
        await f.raw(session, "select osm_type, osm_id, destination_id, role from destination_osm_refs order by 1, 2")
    ) == refs


async def test_incremental_update_keeps_ids_and_detects_changes(session, tmp_path):
    await run(tmp_path, world(1), "v1")
    v1 = await venues(session)
    res = await run(tmp_path, world(2), "v2")
    v2 = await venues(session)
    c = res["counters"]
    renamed = v2["TEST Point View Renamed|node/103"]
    assert renamed[12] == v1["TEST Point View|node/103"][12]  # stable ROVA id across a rename
    assert v2["TEST Ring Park|relation/2000"][12] == v1["TEST Ring Park|relation/2000"][12]
    assert c["boundary_changed"] == 1 and c["updated"] == 2
    gone = [r for k, r in v2.items() if k.startswith("TEST Sunset Point") and r[5] == "inactive"]
    assert len(gone) == 1 and gone[0][6] == "source_removed" and c["deactivated_source_removed"] == 1
    # An administrator deactivates a venue; a later import must not reactivate it. A removed venue that
    # comes back is reactivated with its old id.
    await f.raw(session, "update destinations set status = 'inactive' where osm_id = 111")
    await session.commit()
    await run(tmp_path, world(3), "v3")
    v3 = await venues(session)
    assert v3["TEST Sunset Point|node/110"][5:7] == ("active", None)
    assert v3["TEST Sunset Point|node/110"][12] == gone[0][12]
    assert v3["TEST Sunset Point|node/111"][5] == "inactive"


async def test_merged_object_keeps_destination_when_polygon_disappears(session, tmp_path):
    await run(tmp_path, world(), "m1")
    beach_id = (await venues(session))["TEST Sunny Beach|way/1"][12]
    o = world()
    del o.ways[1]  # the beach polygon is deleted upstream; its merged node remains
    await run(tmp_path, o, "m2")
    v = await venues(session)
    assert v["TEST Sunny Beach|node/101"][12] == beach_id and v["TEST Sunny Beach|node/101"][3] == "none"


async def test_update_mode_skips_unchanged_source(session, tmp_path, monkeypatch):
    seq = {"n": 100}

    async def fake_remote(_ex, _client):  # noqa: ANN001, ANN202
        return {"sequence": seq["n"]}

    monkeypatch.setattr(pipeline, "remote_state", fake_remote)
    monkeypatch.setattr(pipeline, "pbf_header", lambda _p: {"sequence": seq["n"], "timestamp": None})
    o = world()
    pbf = o.write(tmp_path / "u.osm")
    reg = Registry(
        extracts={"test": Extract("test", "https://example.test/x.osm.pbf", "https://example.test/u", ["IN"])},
        countries=REG.countries,
        regions={},
    )
    opts = pipeline.Options(extract="test", mode="update", work_dir=str(tmp_path / "w"))
    # Local file stands in for the download (same code path after the version check).
    import osmium

    work = tmp_path / "w"
    work.mkdir()
    base = tmp_path / "base.osm.pbf"
    with osmium.SimpleWriter(str(base)) as w:
        for obj in osmium.FileProcessor(str(pbf)):
            w.add(obj)
    (work / "test-100.osm.pbf").write_bytes(base.read_bytes())
    first = await pipeline.run(opts, progress=lambda _m: None, reg=reg)
    assert first["status"] == "succeeded"
    second = await pipeline.run(opts, progress=lambda _m: None, reg=reg)
    assert second["status"] == "skipped"
    runs = await f.raw(session, "select mode, status, source_sequence from venue_ingestion_runs order by id")
    assert runs == [("update", "succeeded", 100), ("update", "skipped", 100)]
    seq["n"] = 101
    (work / "test-101.osm.pbf").write_bytes(base.read_bytes())
    third = await pipeline.run(opts, progress=lambda _m: None, reg=reg)
    assert third["status"] == "succeeded" and third["counters"]["unchanged"] == first["counters"]["inserted"]
    # Same source sequence but a newer rule set: the extract is processed again.
    import dataclasses

    from app.domains.discovery.venues.config import rules as current_rules

    (work / "test-101.osm.pbf").write_bytes(base.read_bytes())
    newer = dataclasses.replace(current_rules(), version=current_rules().version + 1)
    fourth = await pipeline.run(opts, progress=lambda _m: None, reg=reg, rs=newer)
    assert fourth["status"] == "succeeded"
    assert list(work.glob("test-*.osm.pbf")) == []  # importer-created extracts are removed after success


async def test_links_to_existing_wikidata_and_cross_source_destinations(session, tmp_path):
    """OSM venues enrich existing destinations instead of duplicating them: by wikidata= tag, or by name key
    within 300 m with a compatible category. The existing ids, names and sources are kept."""
    from app.core.models import DataSource
    from app.domains.discovery.ingestion import SOURCES

    session.add(DataSource(key="wikidata", **SOURCES["wikidata"]))
    await session.commit()
    wd = (await f.raw(session, "select id from data_sources where key = 'wikidata'"))[0][0]
    await f.raw(
        session,
        """insert into destinations (id, name, category, location, country_code, source_id, source_ref) values
           ('00000000-0000-0000-0000-00000000a001', 'TEST Shiva Temple (Wikidata)', 'religious_site',
            'SRID=4326;POINT(70.41 10.41)', 'IN', :wd, 'Q123'),
           ('00000000-0000-0000-0000-00000000a002', 'TEST City Museum', 'museum',
            'SRID=4326;POINT(70.5025 10.5005)', 'IN', :wd, 'Q999')""",
        wd=wd,
    )
    await session.commit()
    res = await run(tmp_path, world(), "x1")
    rows = {
        r[0]: r[1:]
        for r in await f.raw(
            session,
            "select id::text, name, osm_type || '/' || osm_id, boundary_type, source_ref from destinations "
            "where id::text like '00000000-%'",
        )
    }
    assert rows["00000000-0000-0000-0000-00000000a001"] == (
        "TEST Shiva Temple (Wikidata)",
        "node/104",
        "associated",
        "Q123",
    )
    assert rows["00000000-0000-0000-0000-00000000a002"] == ("TEST City Museum", "node/106", "none", "Q999")
    assert res["counters"]["linked_wikidata"] == 1 and res["counters"]["linked_cross_source"] == 1
    assert (await f.raw(session, "select count(*) from destinations where name like 'TEST Shiva Temple%'")) == [(1,)]


async def test_dry_run_writes_nothing(session, tmp_path):
    res = await run(tmp_path, world(), "d1", mode="dry_run")
    assert res["staging"]["link_kinds"]["new"] > 10
    assert (await f.raw(session, "select count(*) from destinations"))[0][0] == 0
    assert (await f.raw(session, "select status from venue_ingestion_runs"))[0][0] == "dry_run"


async def test_interrupted_run_recovery_and_failure_handling(session, tmp_path, monkeypatch):
    # A previous process died: its run row is still 'running' and its staging table still exists.
    await f.raw(
        session,
        "insert into venue_ingestion_runs (id, extract_key, countries, mode, status) "
        "overriding system value values (999999, 'test', '{IN}', 'full', 'running')",
    )
    await f.raw(session, "create table venue_staging.v_999999 (x int)")
    await session.commit()

    async def boom(*_a, **_k):  # noqa: ANN002, ANN003
        raise RuntimeError("TEST failure in association")

    monkeypatch.setattr(staging, "associate", boom)
    with pytest.raises(RuntimeError, match="TEST failure"):
        await run(tmp_path, world(), "f1")
    runs = dict(await f.raw(session, "select id, status from venue_ingestion_runs"))
    assert runs[999999] == "failed"
    assert sorted(runs.values()) == ["failed", "failed"]
    assert (await f.raw(session, "select count(*) from destinations"))[0][0] == 0  # nothing half-written
    left = await f.raw(session, "select tablename from pg_tables where schemaname = 'venue_staging'")
    assert left == []
    # Filter checkpoints of the failed run are kept and reused by the retry; *.tmp partials are not.
    work = tmp_path / "work"
    assert list(work.glob("*.tmp.osm.pbf")) == [] and len(list(work.glob("*.filtered.*.osm.pbf"))) == 4
    monkeypatch.undo()
    opts = pipeline.Options(extract="test", pbf=str(tmp_path / "f1.osm"), work_dir=str(work))  # same source file
    res = await pipeline.run(opts, progress=lambda _m: None, reg=REG)
    assert res["status"] == "succeeded" and res["extract_passes"]["reused_checkpoints"] == 4
    assert list(work.glob("*.osm.pbf")) == []  # files created by the importer are removed after success


async def test_concurrent_run_of_same_extract_is_refused(session, tmp_path):
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.core.config import get_settings

    eng = create_async_engine(get_settings().database_url)
    async with eng.connect() as c:
        await c.execute(text("SELECT pg_advisory_lock(:ns, hashtext('test'))"), {"ns": pipeline.LOCK_NS})
        with pytest.raises(pipeline.AlreadyRunning):
            await run(tmp_path, world(), "c1")
        await c.execute(text("SELECT pg_advisory_unlock_all()"))
    await eng.dispose()


async def test_real_goa_fixture(session, tmp_path):
    """Real OSM objects from Old Goa and the Aguada-Calangute coast."""
    opts = pipeline.Options(extract="test", region="goa", pbf=str(FIXTURE), work_dir=str(tmp_path / "w"))
    res = await pipeline.run(opts, progress=lambda _m: None, reg=REG)
    assert res["status"] == "succeeded"
    rows = {
        r[0]: r[1:]
        for r in await f.raw(
            session,
            "select name, category, boundary_type, admin_region, country_code, osm_type || '/' || osm_id "
            "from destinations where status = 'active'",
        )
    }
    assert rows["Basilica of Bom Jesus"][:4] == ("religious_site", "mapped", "Goa", "IN")
    assert rows["Se Cathedral"][:2] == ("religious_site", "mapped")
    assert rows["Fort Aguada"][:2] == ("fort", "mapped")
    assert rows["Candolim Beach"][:2] == ("beach", "mapped")
    assert all(r[2] == "Goa" for r in rows.values())
    # Fort Aguada is mapped twice in OSM (two relations); one venue, both objects kept as aliases.
    refs = await f.raw(
        session,
        "select r.osm_type || '/' || r.osm_id, r.role from destination_osm_refs r join destinations d "
        "on d.id = r.destination_id where d.name = 'Fort Aguada' order by 2 desc",
    )
    assert len(refs) == 2 and {x[1] for x in refs} == {"primary", "merged"}
    total = (await f.raw(session, "select count(*) from destinations"))[0][0]
    again = await pipeline.run(opts, progress=lambda _m: None, reg=REG)
    assert again["counters"].get("inserted", 0) == 0 and again["counters"]["unchanged"] == total
