"""Editorial content survives every catalogue refresh write path (T04, FINDING-1006, FINDING-1507) while unmanaged
source fields keep updating. Synthetic OSM data only (tests/osm_builder.py)."""

from __future__ import annotations

import gzip
import json
import uuid
from pathlib import Path

import httpx
import pytest

from app.domains.discovery import ingestion
from app.domains.discovery.venues import hygiene, open_data, timezones
from app.domains.discovery.venues.curation import CLEAR
from tests import factories as f
from tests.osm_builder import Osm, base_world
from tests.test_curation_import import HOURS, REVIEW, new_record, photo, run, sheet, update
from tests.test_ingestion import COMMONS, SPARQL

pytest.importorskip("osmium")
from tests.test_venue_pipeline import run as refresh  # noqa: E402

OSM_HOURS = {1: "Mo-Su 09:00-17:00", 2: "Mo-Su 10:00-18:00", 3: "Mo-Su 11:00-19:00"}


def world(v: int, *, removed: bool = False) -> Osm:
    o = base_world()
    if not removed:
        o.node(
            201,
            70.3,
            10.3,
            version=v,
            tourism="viewpoint",
            name="TEST Lookout" if v == 1 else f"TEST Lookout v{v}",
            opening_hours=OSM_HOURS[v],
            website=f"https://example.test/lookout/{v}",
        )
    o.node(
        202,
        70.31,
        10.31,
        version=v,
        tourism="museum",
        name="TEST Gallery Museum" if v == 1 else f"TEST Gallery Museum v{v}",
        opening_hours=OSM_HOURS[v],
        website=f"https://example.test/museum/{v}",
    )
    o.node(203, 70.32, 10.32, version=v, tourism="viewpoint", name=f"TEST Plain Spot v{v}", opening_hours=OSM_HOURS[v])
    return o


@pytest.fixture(autouse=True)
def no_blockers(monkeypatch: pytest.MonkeyPatch) -> None:
    async def none(*_: object) -> list[hygiene.Blocker]:
        return []

    monkeypatch.setattr(hygiene, "publication_blockers", none)


async def row(session, osm_id: int | None = None, ident: uuid.UUID | None = None) -> dict:  # noqa: ANN001
    await session.rollback()
    sql = (
        "SELECT to_jsonb(d) || jsonb_build_object('lat', ST_Y(location::geometry), 'lon', ST_X(location::geometry), "
        "'source', (SELECT key FROM data_sources WHERE id = d.source_id), "
        "'hours_source', (SELECT key FROM data_sources WHERE id = d.hours_source_id), "
        "'photos', (SELECT count(*) FROM destination_photos p WHERE p.destination_id = d.id)) FROM destinations d "
    )
    [(out,)] = await f.raw(session, sql + ("WHERE d.osm_id = :v" if osm_id else "WHERE d.id = :v"), v=osm_id or ident)
    await session.rollback()
    return out


EDITORIAL = ("name", "category", "description", "description_source_id", "locality", "alt_names", "admin_region",
             "lat", "lon", "opening_hours", "hours_source_id", "hours_verified_at", "editorial_fields",
             "photos")  # fmt: skip


async def curate(session, tmp_path: Path) -> None:  # noqa: ANN001
    lookout, museum = (await row(session, 201)), (await row(session, 202))
    data = sheet(
        update(
            uuid.UUID(lookout["id"]),
            "TEST Lookout",
            "SYN-LOOKOUT",
            display_name="Reviewed Lookout",
            category_override="tourist_attraction",
            locality_display="Reviewed Locality",
            alt_names_add="Old Lookout",
            lat="10.301000",
            lon="70.300000",
            description="A synthetic lookout.",
            description_source_key="rova-editorial",
            opening_hours_json=HOURS,
            hours_source_key="rova-editorial-hours",
            hours_verified_at="2026-12-01",
            hours_evidence_ref="synthetic evidence",
            **REVIEW,
            **photo("lookout/1"),
        ),
        {
            "import_key": "SYN-MUSEUM",
            "operation": "clear",
            "destination_id": museum["id"],
            "opening_hours_json": CLEAR,
        },
    )
    result = await run(data, tmp_path / "recovery")
    assert result["status"] == "applied", result


async def test_refresh_keeps_editorial_fields_and_updates_the_rest(session, tmp_path) -> None:  # noqa: ANN001
    assert (await refresh(tmp_path, world(1), "v1"))["status"] == "succeeded"
    await curate(session, tmp_path)
    lookout, museum = await row(session, 201), await row(session, 202)

    res = await refresh(tmp_path, world(2), "v2")
    assert res["status"] == "succeeded" and res["counters"]["updated"] == 3
    after = await row(session, 201)
    assert {k: after[k] for k in EDITORIAL} == {k: lookout[k] for k in EDITORIAL}
    assert after["name"] == "Reviewed Lookout" and after["hours_source"] == "rova-editorial-hours"
    assert after["website"] == "https://example.test/lookout/2" and after["osm_version"] == 2
    assert after["opening_hours_raw"] == OSM_HOURS[2]

    after = await row(session, 202)  # cleared hours stay cleared; every other field still follows OSM
    assert (after["opening_hours"], after["hours_verified_at"], after["hours_source"]) == (
        None,
        None,
        "rova-editorial-hours",
    )
    assert after["name"] == "TEST Gallery Museum v2" != museum["name"]
    plain = await row(session, 203)  # an unmanaged record refreshes completely
    assert plain["name"] == "TEST Plain Spot v2" and plain["hours_source"] == "osm-destinations"
    assert plain["opening_hours"][0]["open"] == "10:00"


async def test_deactivation_and_return_keep_editorial_content(session, tmp_path) -> None:  # noqa: ANN001
    await refresh(tmp_path, world(1), "v1")
    await curate(session, tmp_path)
    before = await row(session, 201)
    res = await refresh(tmp_path, world(1, removed=True), "gone")
    assert res["counters"]["deactivated_source_removed"] == 1
    gone = await row(session, 201)
    assert (gone["status"], gone["inactive_reason"]) == ("inactive", "source_removed")
    assert {k: gone[k] for k in EDITORIAL} == {k: before[k] for k in EDITORIAL}
    await refresh(tmp_path, world(3), "back")
    back = await row(session, 201)
    assert back["status"] == "active" and {k: back[k] for k in EDITORIAL} == {k: before[k] for k in EDITORIAL}


async def test_rollback_after_a_refresh_lets_the_source_values_return(session, tmp_path) -> None:  # noqa: ANN001
    from app.core.db import get_sessionmaker
    from app.domains.discovery.venues import curation

    await refresh(tmp_path, world(1), "v1")
    lookout = await row(session, 201)
    data = sheet(update(uuid.UUID(lookout["id"]), "TEST Lookout", display_name="Reviewed Lookout"))
    batch = (await run(data, tmp_path / "r"))["batch_id"]
    await refresh(tmp_path, world(2), "v2")
    async with get_sessionmaker()() as s:
        assert (await curation.rollback(s, uuid.UUID(batch), actor="test"))["status"] == "rolled_back"
    await refresh(tmp_path, world(2), "v2-again")  # same source data: the cleared content hash forces the rewrite
    assert (await row(session, 201))["name"] == "TEST Lookout v2"


async def _wikidata_record(session, name: str, qid: str, lon: float) -> uuid.UUID:  # noqa: ANN001
    source = await f.source(session, "wikidata")
    ident = uuid.uuid4()
    await f.raw(
        session,
        "INSERT INTO destinations (id, name, category, location, country_code, source_id, source_ref) VALUES "
        "(:i, :n, 'fort', ST_SetSRID(ST_MakePoint(:lon, 10.35), 4326), 'IN', :src, :q)",
        i=ident,
        n=name,
        lon=lon,
        src=source,
        q=qid,
    )
    await session.commit()
    return ident


def forts(v: int) -> Osm:
    o = base_world()
    for nid, lon, name in ((301, 70.33, "TEST Cleared Fort"), (302, 70.36, "TEST Open Fort")):
        o.node(nid, lon, 10.35, version=v, historic="fort", name=name, opening_hours=OSM_HOURS[v], tourism="attraction")
    return o


async def test_linking_an_existing_record_keeps_editorial_and_cleared_hours(session, tmp_path) -> None:  # noqa: ANN001
    """The enrichment path (wikidata / cross-source link) and the OSM identity it creates."""
    cleared = await _wikidata_record(session, "TEST Cleared Fort", "Q910001", 70.33)
    plain = await _wikidata_record(session, "TEST Open Fort", "Q910002", 70.36)
    clear = {"import_key": "SYN-F", "operation": "clear", "destination_id": str(cleared),
             "opening_hours_json": CLEAR, "locality_display": CLEAR}  # fmt: skip
    assert (await run(sheet(clear), tmp_path / "r"))["status"] == "applied"

    for v, name in ((1, "l1"), (2, "l2"), (3, "l3")):  # link, then two ordinary updates through the OSM reference
        assert (await refresh(tmp_path, forts(v), name))["status"] == "succeeded"
        d = await row(session, ident=cleared)
        assert d["osm_id"] == 301 and (d["source"], d["source_ref"]) == ("wikidata", "Q910001")
        assert (d["opening_hours"], d["locality"], d["hours_source"]) == (None, None, "rova-editorial-hours")
        other = await row(session, ident=plain)
        assert other["hours_source"] == "osm-destinations" and other["locality"] is None  # no town at this point
        assert (other["opening_hours"] is not None) and other["source_ref"] == "Q910002"
    assert await f.raw(session, "select count(*) from destinations") == [(2,)]


async def test_cleared_hours_without_editorial_fields_are_not_refilled_on_link(session, tmp_path) -> None:  # noqa: ANN001
    """Hours emptied with a non-OSM source set (the audit's manual procedure) survive the enrichment step too."""
    ident = await _wikidata_record(session, "TEST Cleared Fort", "Q910001", 70.33)
    source = await f.source(session, "rova-editorial-hours", "hours")
    await f.raw(session, "UPDATE destinations SET hours_source_id = :src WHERE id = :i", src=source, i=ident)
    await session.commit()
    await refresh(tmp_path, forts(1), "l1")
    d = await row(session, ident=ident)
    assert d["osm_id"] == 301 and d["opening_hours"] is None and d["hours_source"] == "rova-editorial-hours"


@pytest.mark.parametrize("publication_status", ["published", "draft"])
async def test_created_record_is_linked_not_duplicated_and_keeps_its_import_identity(
    session, tmp_path, publication_status
) -> None:  # noqa: ANN001
    await refresh(tmp_path, base_world(), "empty")  # places: TEST State
    data = sheet(
        new_record(
            name="TEST Editorial Walk",
            lat="10.340000",
            lon="70.340000",
            admin_region="TEST State",
            publication_status=publication_status,
            description="A synthetic walk.",
            description_source_key="rova-editorial",
        )
    )
    created = await run(data, tmp_path / "r")
    assert created["status"] == "applied", created
    ident = uuid.UUID(created["rows"][0]["destination_id"])
    for v in (1, 2, 3):
        o = base_world()
        o.node(
            401, 70.3401, 10.34, version=v, tourism="attraction", name="TEST Editorial Walk", website="https://x.test"
        )
        assert (await refresh(tmp_path, o, f"w{v}"))["status"] == "succeeded"
        d = await row(session, ident=ident)
        assert (d["source"], d["source_ref"], d["osm_id"]) == ("rova-editorial", "SYN-NEW-1", 401)
        assert d["status"] == ("active" if publication_status == "published" else "inactive")
        assert d["category"] == "tourist_attraction" and d["description"] == "A synthetic walk."
    assert await f.raw(session, "select count(*) from destinations") == [(1,)]
    await session.rollback()
    assert (await run(data, tmp_path / "r"))["status"] == "no_changes"


async def test_wikidata_rerun_keeps_editorial_content(session, tmp_path) -> None:  # noqa: ANN001
    """The legacy Wikidata upsert stays disabled; its write path must still keep editorial values."""

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=SPARQL if "sparql" in str(req.url) else COMMONS)

    async def ingest() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            await ingestion.ingest_bbox(session, (73.9, 14.9, 74.1, 15.1), c)
            await session.commit()

    await ingest()
    [(ident,)] = await f.raw(session, "select id from destinations where source_ref = 'Q900001'")
    await f.raw(session, "delete from destination_photos")
    await session.commit()
    data = sheet(
        update(
            ident,
            "TEST Beach One",
            display_name="Reviewed Beach",
            description="Reviewed text.",
            description_source_key="rova-editorial",
            **photo("beach/1"),
        )
    )
    assert (await run(data, tmp_path / "r"))["status"] == "applied"
    before = await row(session, ident=ident)
    await ingest()
    after = await row(session, ident=ident)
    assert {k: after[k] for k in EDITORIAL} == {k: before[k] for k in EDITORIAL}
    assert after["photos"] == 1 and after["name"] == "Reviewed Beach"


async def test_timezone_backfill_keeps_an_editorial_timezone(session, tmp_path) -> None:  # noqa: ANN001
    kept = await _wikidata_record(session, "TEST Cleared Fort", "Q910001", 70.33)
    other = await _wikidata_record(session, "TEST Open Fort", "Q910002", 70.36)
    data = sheet(update(kept, "TEST Cleared Fort", timezone="Asia/Kolkata"))
    assert (await run(data, tmp_path / "r"))["status"] == "applied"
    await f.raw(
        session,
        "INSERT INTO timezone_areas (tzid, release, geom) VALUES "
        "('Asia/Colombo', 'synthetic', ST_MakeEnvelope(70, 10, 71, 11, 4326))",
    )
    await session.commit()
    conn = await session.connection()
    await timezones.backfill(conn, progress=lambda _m: None)
    assert (await row(session, ident=kept))["timezone"] == "Asia/Kolkata"
    assert (await row(session, ident=other))["timezone"] == "Asia/Colombo"


async def test_open_data_export_has_no_editorial_description_or_hours(session, tmp_path) -> None:  # noqa: ANN001
    await refresh(tmp_path, world(1), "v1")
    await curate(session, tmp_path)
    out = tmp_path / "export"
    odbl = tmp_path / "ODbL.txt"
    odbl.write_text("test licence text")
    opts = open_data.ExportOptions(out_dir=str(out))
    manifest = await open_data.export(opts, odbl.read_text(), progress=lambda _m: None)
    blob = b"".join(gzip.decompress((out / e["path"]).read_bytes()) for e in manifest["files"]).decode()
    assert "A synthetic lookout." not in blob
    assert "media.example.test" not in blob
    lookout = next(
        json.loads(line) for line in blob.splitlines() if '"Reviewed Lookout"' in line and line.startswith("{")
    )
    assert lookout["properties"]["opening_hours"] is None
