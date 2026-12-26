"""ROVA-OpenData export (ODbL share-alike offer of the OSM-derived venue database): only OSM-derived rows and
columns, inactive venues with their reason, valid GeoJSON, a manifest whose checksums match, deterministic files
and size-limited parts. Data comes from the real venue pipeline on synthetic OSM data (names start with TEST)."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from app.domains.discovery.venues import open_data
from tests import factories as f
from tests.test_venue_pipeline import run, world

pytest.importorskip("osmium")
ODBL = "TEST ODbL licence text (the CLI fetches and verifies the official text)\n"
VENUE_PROPS = [n for n, _, _ in open_data.VENUE_FIELDS if n not in ("id", "geometry")]
PLACE_PROPS = [n for n, _, _ in open_data.PLACE_FIELDS if n not in ("id", "geometry")]


@pytest.fixture
async def catalogue(session, tmp_path):  # noqa: ANN201
    """Two imports (the second removes 'TEST Sunset Point' node/110 upstream), then ROVA-only data that must stay
    out of the export: a curated Hidden Gem flag and geofence on an OSM venue, a non-OSM destination with a photo,
    and a place from a non-OSM source."""
    await run(tmp_path, world(1), "od1")
    await run(tmp_path, world(2), "od2")
    await f.raw(
        session,
        "update destinations set is_hidden_gem = true, geofence_radius_m = 999 where name = 'TEST Sunny Beach'",
    )
    await session.commit()
    await f.destination(session, "Not From OSM Cove", 10.151, 70.151, hidden_gem=True, photo=True)
    await f.place(session, "Not From OSM District", 10.15, 70.15)


async def _export(tmp_path: Path, name: str, **kw) -> tuple[Path, dict]:  # noqa: ANN003
    out = tmp_path / name
    opts = open_data.ExportOptions(out_dir=str(out), **kw)
    manifest = await open_data.export(opts, ODBL, progress=lambda _m: None)
    return out, manifest


def _features(rel: Path, manifest: dict, kind: str) -> list[dict]:
    out: list[dict] = []
    for entry in manifest["files"]:
        if entry["kind"] == kind:
            with gzip.open(rel / entry["path"], "rt", encoding="utf-8") as fh:
                out += [json.loads(line) for line in fh]
    return out


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _data_hashes(manifest: dict) -> dict[str, str]:
    return {e["path"]: e["sha256"] for e in manifest["files"]}


def _decompressed(rel: Path, manifest: dict, kind: str) -> bytes:
    return b"".join(gzip.decompress((rel / e["path"]).read_bytes()) for e in manifest["files"] if e["kind"] == kind)


async def test_export_has_only_osm_derived_rows_and_fields(session, tmp_path, catalogue):
    rel, manifest = await _export(tmp_path, "rel")
    venues = _features(rel, manifest, "venues")
    expected = await f.raw(session, "select id::text, name from destinations where osm_type is not null")
    assert sorted(v["id"] for v in venues) == sorted(r[0] for r in expected)
    names = {v["properties"]["name"] for v in venues}
    assert "TEST Not From OSM Cove" not in names and "TEST Sunny Beach" in names
    assert manifest["totals"]["venues"] == len(venues) == len(expected)
    for v in venues:
        props = v["properties"]
        assert list(props) == VENUE_PROPS  # exactly the documented fields, in order
        assert not set(props) & set(open_data.EXCLUDED_PROPERTIES)
        assert props["record_source"] == "openstreetmap" and props["rova_id"] == v["id"]
        assert props["osm_url"] == f"https://www.openstreetmap.org/{props['osm_type']}/{props['osm_id']}"
    raw = _decompressed(rel, manifest, "venues").decode()
    for forbidden in ("is_hidden_gem", "geofence", "crowd", "photo", "example.test", "TEST author"):
        assert forbidden not in raw, forbidden
    beach = next(v["properties"] for v in venues if v["properties"]["name"] == "TEST Sunny Beach")
    assert {(r["type"], r["id"], r["role"]) for r in beach["osm_refs"]} == {
        ("way", 1, "primary"),
        ("node", 101, "merged"),
    }
    assert beach["osm_refs"][0]["role"] == "primary"
    assert (beach["admin_region"], beach["locality"], beach["timezone"]) == ("TEST State", "TEST Town", "Asia/Kolkata")
    places = _features(rel, manifest, "places")
    assert sorted(p["properties"]["name"] for p in places) == ["TEST Country", "TEST State", "TEST Town"]
    assert all(list(p["properties"]) == PLACE_PROPS for p in places)
    assert {p["properties"]["osm_ref"] for p in places} == {"relation/1000", "relation/1001", "relation/1002"}
    place_ids = {p["id"] for p in places}
    assert beach["place_id"] in place_ids
    assert all(v["properties"]["place_id"] in place_ids | {None} for v in venues)


async def test_inactive_venues_are_included_with_reason(session, tmp_path, catalogue):
    rel, manifest = await _export(tmp_path, "rel")
    venues = {
        (v["properties"]["osm_type"], v["properties"]["osm_id"]): v["properties"]
        for v in _features(rel, manifest, "venues")
    }
    gone = venues[("node", 110)]
    assert gone["status"] == "inactive" and gone["inactive_reason"] == "source_removed"
    assert venues[("node", 111)]["status"] == "active" and venues[("node", 111)]["inactive_reason"] is None
    assert venues[("node", 103)]["name"] == "TEST Point View Renamed"  # current OSM state
    t = manifest["totals"]
    assert t["venues_inactive"] == sum(1 for v in venues.values() if v["status"] == "inactive") >= 1
    assert t["venues_active"] + t["venues_inactive"] == t["venues"]


async def test_features_are_valid_geojson(session, tmp_path, catalogue):
    rel, manifest = await _export(tmp_path, "rel")
    for kind in ("venues", "places"):
        for feat in _features(rel, manifest, kind):
            assert feat["type"] == "Feature" and isinstance(feat["id"], str)
            g, props = feat["geometry"], feat["properties"]
            lon, lat = props["rep_point"]
            assert -180 <= lon <= 180 and -90 <= lat <= 90
            if g["type"] == "Point":
                assert g["coordinates"] == props["rep_point"]
                assert kind == "places" or props["boundary_type"] == "none"
                continue
            assert g["type"] == "MultiPolygon" and (kind == "places" or props["boundary_type"] != "none")
            for polygon in g["coordinates"]:
                for ring in polygon:
                    assert len(ring) >= 4 and ring[0] == ring[-1]
            valid, ccw = (
                await f.raw(
                    session,
                    "select ST_IsValid(ST_GeomFromGeoJSON(:g)), ST_IsPolygonCCW(ST_GeomFromGeoJSON(:g))",
                    g=json.dumps(g),
                )
            )[0]
            assert valid and ccw, props.get("name")  # RFC 7946 right-hand rule
    venues = {v["properties"]["name"]: v for v in _features(rel, manifest, "venues")}
    park = venues["TEST Ring Park"]["geometry"]
    assert park["type"] == "MultiPolygon" and len(park["coordinates"][0]) == 2  # outer ring + hole kept in full
    assert venues["TEST City Museum"]["geometry"]["type"] == "Point"


async def test_manifest_checksums_documents_and_sources(session, tmp_path, catalogue):
    rel, manifest = await _export(tmp_path, "rel")
    assert manifest["export_format_version"] == open_data.EXPORT_FORMAT_VERSION
    assert manifest["schema_version"] == open_data.SCHEMA_VERSION and manifest["exported_at"].endswith("Z")
    assert manifest["license"]["url"] == "https://opendatacommons.org/licenses/odbl/1-0/"
    assert manifest["countries"] == ["IN"]
    assert {e["path"] for e in manifest["files"]} == {"venues/IN.geojsonl.gz", "places/IN.geojsonl.gz"}
    for e in manifest["files"]:
        path = rel / e["path"]
        assert e["sha256"] == _sha(path) and e["bytes"] == path.stat().st_size
        assert e["features"] == gzip.decompress(path.read_bytes()).count(b"\n")
        assert e["asset_name"] == e["path"].replace("/", "-") and (e["part"], e["parts"]) == (1, 1)
    assert {d["path"] for d in manifest["documents"]} == {"LICENSE", "ATTRIBUTION.md", "README.md", "SCHEMA.md"}
    for d in manifest["documents"]:
        assert d["sha256"] == _sha(rel / d["path"])
    lic = (rel / "LICENSE").read_text()
    assert lic.endswith(ODBL) and "Open Database License (ODbL) 1.0" in lic and "© OpenStreetMap contributors" in lic
    assert "© OpenStreetMap contributors" in (rel / "ATTRIBUTION.md").read_text()
    assert "rova_id" in (rel / "SCHEMA.md").read_text()
    runs = manifest["sources"]["openstreetmap_extracts"]
    assert len(runs) == 1 and runs[0]["extract"] == "test" and runs[0]["countries"] == ["IN"]
    assert runs[0]["url"] is None  # the test imports a local file; local paths are never published
    assert "run_id" not in json.dumps(manifest) and "stats" not in manifest["sources"]
    assert manifest["sources"]["timezone_boundary_builder"] == []  # no polygons loaded in the test database
    on_disk = json.loads((rel / "manifest.json").read_text())
    assert on_disk == manifest
    sums = dict(line.split("  ")[::-1] for line in (rel / "SHA256SUMS").read_text().splitlines())
    assert sums["manifest.json"] == _sha(rel / "manifest.json")
    assert sums["venues-IN.geojsonl.gz"] == _sha(rel / "venues" / "IN.geojsonl.gz")
    assert set(sums) == {e["asset_name"] for e in manifest["files"]} | {d["path"] for d in manifest["documents"]} | {
        "manifest.json"
    }


async def test_parts_are_split_by_size_and_files_are_deterministic(session, tmp_path, catalogue):
    one, m1 = await _export(tmp_path, "one")
    again, m2 = await _export(tmp_path, "again")
    assert _data_hashes(m1) == _data_hashes(m2)  # same database -> byte-identical data files
    small, ms = await _export(tmp_path, "small", max_part_bytes=1024, batch=3)
    parts = [e for e in ms["files"] if e["kind"] == "venues"]
    assert len(parts) > 3 and all(e["path"].startswith("venues/IN/part-") for e in parts)
    assert [e["part"] for e in parts] == list(range(1, len(parts) + 1)) and {e["parts"] for e in parts} == {len(parts)}
    assert all(e["bytes"] <= 1024 or e["features"] == 1 for e in parts)
    assert parts[0]["asset_name"] == "venues-IN-part-0001.geojsonl.gz"
    assert _decompressed(small, ms, "venues") == _decompressed(one, m1, "venues")  # same features, same order
    assert sum(e["features"] for e in parts) == m1["totals"]["venues"]
    assert not (small / "venues" / "IN.geojsonl.gz").exists()


async def test_country_filter_out_dir_guard_and_dry_run(session, tmp_path, catalogue):
    rel, manifest = await _export(tmp_path, "none", countries=["GB"])
    assert manifest["files"] == [] and manifest["totals"]["venues"] == 0 and (rel / "LICENSE").exists()
    with pytest.raises(FileExistsError):
        await _export(tmp_path, "none")
    est = await open_data.estimate()
    total = (await f.raw(session, "select count(*) from destinations where osm_type is not null"))[0][0]
    v = est["countries"]["IN"]["venues"]
    assert v["features"] == total and v["active"] + v["inactive"] == total and v["estimated_parts"] == 1
    assert est["countries"]["IN"]["places"]["features"] == 3  # the non-OSM place is not counted
    assert list(tmp_path.glob("**/manifest.json")) == [rel / "manifest.json"]  # the dry run wrote nothing


async def test_synthetic_negative_relation_places_are_not_exported(session, tmp_path, catalogue):
    """Older imports stored country stand-ins built from the states (`relation/-<state id>`, kind `country`) when
    a national boundary relation could not be assembled. They are not OSM objects (the osm_url would be a broken
    link) and duplicate the state places: never exported, and a venue linked to one gets `place_id` null."""
    await f.raw(
        session,
        """insert into places (id, kind, name, country_code, location, boundary, source_id, source_ref)
           select gen_random_uuid(), 'country', name, country_code, location, boundary, source_id, 'relation/-1001'
           from places where source_ref = 'relation/1001'""",
    )
    await f.raw(
        session,
        """update destinations set place_id = (select id from places where source_ref = 'relation/-1001')
           where name = 'TEST Art Wall'""",
    )
    await session.commit()
    rel, manifest = await _export(tmp_path, "rel")
    places = _features(rel, manifest, "places")
    assert {p["properties"]["osm_ref"] for p in places} == {"relation/1000", "relation/1001", "relation/1002"}
    assert all(p["properties"]["osm_url"].startswith("https://www.openstreetmap.org/relation/") for p in places)
    assert all(not p["properties"]["osm_ref"].startswith("relation/-") for p in places)
    art = next(
        v["properties"] for v in _features(rel, manifest, "venues") if v["properties"]["name"] == "TEST Art Wall"
    )
    assert art["place_id"] is None
    assert manifest["totals"]["places"] == 3
    assert (await open_data.estimate())["countries"]["IN"]["places"]["features"] == 3


async def test_besttime_data_never_reaches_the_export(session, tmp_path, catalogue):
    """Provider data (BestTime ids, typical weeks, live readings, mappings) on an exported OSM venue stays private."""
    did = (await f.raw(session, "select id from destinations where name = 'TEST Sunny Beach'"))[0][0]
    await f.raw(
        session,
        "insert into besttime_venues (venue_id, name, forecast_status, week, live, live_available, live_level) "
        "values ('ven_SECRET_PROVIDER_ID', 'BestTimeName', 'ok', '{\"days\": []}', '{\"live_busyness\": 77}', "
        "true, 'high')",
    )
    await f.raw(
        session,
        "insert into besttime_venue_mappings (destination_id, state, besttime_venue_id, match_reasons) "
        "values (:d, 'matched', 'ven_SECRET_PROVIDER_ID', '{name_match}')",
        d=did,
    )
    await session.commit()
    rel, manifest = await _export(tmp_path, "rel")
    blobs = [_decompressed(rel, manifest, k) for k in ("venues", "places")]
    blobs += [p.read_bytes() for p in rel.rglob("*") if p.is_file() and not p.name.endswith(".gz")]
    for b in blobs:
        for needle in (b"ven_SECRET_PROVIDER_ID", b"BestTimeName", b"live_busyness", b"name_match"):
            assert needle not in b
