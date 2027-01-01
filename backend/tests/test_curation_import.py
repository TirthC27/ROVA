"""Editorial import (T04): validation, dry run, apply, verify, idempotency, photos, clears, publication, rollback,
concurrency and recovery, on real PostGIS with synthetic records only."""

from __future__ import annotations

import csv
import io
import json
import stat
import subprocess
import sys
import uuid
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_sessionmaker
from app.domains.discovery import publication
from app.domains.discovery.venues import curation, hygiene
from app.domains.discovery.venues.curation_contract import CURATION_LOCK_KEY, TEMPLATE_COLUMNS
from tests import factories as f
from tests.conftest import sign_in

BACKEND = Path(__file__).resolve().parents[1]
HOST = "media.example.test"
HOURS = '[{"day":1,"open":"10:00","close":"18:00"},{"day":0,"open":"09:00","close":"17:00"}]'
REVIEW = {
    "geo_checked_by": "content-lead",
    "geo_checked_at": "2026-12-01",
    "content_reviewed_by": "content-lead",
    "content_reviewed_at": "2026-12-02",
}
DUMPED = ("destinations", "destination_publication", "destination_photos", "destination_duplicate_reviews",
          "destination_osm_refs", "launch_areas", "curation_batches", "curation_changes", "footprints",
          "sensitive.crowd_observations", "besttime_venue_mappings", "besttime_usage", "data_sources")  # fmt: skip


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Any real HTTP request (a provider call or an image download) fails the test. The in-process ASGI client uses
    another transport class."""
    calls: list[str] = []

    async def refuse_async(_: object, request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url.host))
        raise AssertionError("network access during an editorial import")

    def refuse(_: object, request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url.host))
        raise AssertionError("network access during an editorial import")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refuse_async)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    return calls


@pytest.fixture
def no_blockers(monkeypatch: pytest.MonkeyPatch) -> None:
    async def none(*_: object) -> list[hygiene.Blocker]:
        return []

    monkeypatch.setattr(hygiene, "publication_blockers", none)


async def venue(
    session,  # noqa: ANN001
    name: str,
    lat: float = 19.0,
    lon: float = 72.8,
    category: str = "park",
    osm: int = 1001,
    hours: bool = False,
    **extra: object,
) -> uuid.UUID:
    """A catalogue record as the OSM pipeline stores it."""
    source = await f.source(session, "osm-destinations")
    ident = uuid.uuid4()
    await f.raw(
        session,
        "INSERT INTO destinations (id, name, category, location, country_code, timezone, admin_region, source_id, "
        "source_ref, osm_type, osm_id, opening_hours, hours_source_id, hours_verified_at) VALUES (:id, :n, :c, "
        "ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), 'IN', 'Asia/Kolkata', 'Maharashtra', :src, :ref, 'way', :osm, "
        "CAST(:h AS jsonb), :hs, CASE WHEN :unverified THEN NULL ELSE now() END)",
        id=ident,
        n=name,
        c=category,
        lat=lat,
        lon=lon,
        src=source,
        ref=f"way/{osm}",
        osm=osm,
        h='[{"day":0,"open":"00:00","close":"24:00"}]' if hours else None,
        hs=source if hours else None,
        unverified=not hours,
    )
    await f.raw(
        session,
        "INSERT INTO destination_osm_refs (osm_type, osm_id, destination_id, role) VALUES ('way', :o, :d, 'primary')",
        o=osm,
        d=ident,
    )
    for column, value in extra.items():
        await f.raw(session, f"UPDATE destinations SET {column} = :v WHERE id = :d", v=value, d=ident)  # noqa: S608
    await session.commit()
    return ident


def sheet(*rows: dict[str, str]) -> bytes:
    out = io.StringIO()
    writer = csv.DictWriter(out, TEMPLATE_COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def update(ident: uuid.UUID, name: str, key: str = "SYN-1", **cells: str) -> dict[str, str]:
    return {
        "import_key": key,
        "operation": "update_existing",
        "destination_id": str(ident),
        "expected_catalogue_name": name,
        **cells,
    }


def photo(ref: str = "shoot-1/a", **cells: str) -> dict[str, str]:
    return {
        "photo_url": f"https://{HOST}/{ref}.jpg",
        "photo_thumbnail_url": f"https://{HOST}/{ref}-1280.jpg",
        "photo_width": "2400",
        "photo_height": "1600",
        "photo_author": "Synthetic Photographer",
        "photo_license_name": "CC BY 4.0",
        "photo_license_url": "https://creativecommons.org/licenses/by/4.0/",
        "photo_attribution_text": "Synthetic Photographer / CC BY 4.0",
        "photo_source_key": "rova-photography",
        "photo_source_ref": ref,
        **cells,
    }


def new_record(ref: str = "SYN-NEW-1", name: str = "Synthetic Promenade", **cells: str) -> dict[str, str]:
    return {
        "import_key": ref,
        "operation": "create_new",
        "editorial_source_key": "rova-editorial",
        "editorial_source_ref": ref,
        "display_name": name,
        "category": "tourist_attraction",
        "lat": "19.100000",
        "lon": "72.900000",
        "admin_region": "Maharashtra",
        "country_code": "IN",
        "timezone": "Asia/Kolkata",
        "publication_status": "draft",
        **REVIEW,
        **cells,
    }


async def run(data: bytes, recovery: Path | None = None, **kw) -> dict:  # noqa: ANN003
    async with get_sessionmaker()() as s:
        return await curation.run_import(
            s,
            data,
            "synthetic.csv",
            apply=recovery is not None,
            actor="content-lead",
            recovery_dir=recovery,
            photo_hosts=[HOST],
            **kw,
        )


async def verify(data: bytes) -> dict:
    async with get_sessionmaker()() as s:
        return await curation.verify(s, data)


async def rollback(batch: str, **kw) -> dict:  # noqa: ANN003
    async with get_sessionmaker()() as s:
        return await curation.rollback(s, uuid.UUID(batch), actor="content-lead", **kw)


async def dump(session, *tables: str) -> dict[str, list[str]]:  # noqa: ANN001
    await session.rollback()
    out = {}
    for table in tables or DUMPED:
        rows = await f.raw(session, f"SELECT (to_jsonb(t) - 'updated_at')::text FROM {table} t ORDER BY 1")  # noqa: S608
        out[table] = [r[0] for r in rows]
    await session.rollback()
    return out


async def one(session, ident: uuid.UUID) -> dict:  # noqa: ANN001
    await session.rollback()
    [(row,)] = await f.raw(
        session,
        "SELECT to_jsonb(d) || jsonb_build_object('lat', ST_Y(location::geometry), 'hours_source', "
        "(SELECT key FROM data_sources WHERE id = d.hours_source_id)) FROM destinations d WHERE id = :i",
        i=ident,
    )
    await session.rollback()
    return row


def codes(result: dict) -> dict[str, set[str]]:
    return {r["import_key"]: {e["code"] for e in r["errors"]} for r in result["rows"]}


def full_update(ident: uuid.UUID, name: str = "Synthetic Gardens", key: str = "SYN-1") -> dict[str, str]:
    return update(
        ident,
        name,
        key,
        osm_type="way",
        osm_id="1001",
        category="park",
        category_override="garden",
        display_name="Synthetic Botanical Gardens",
        alt_names_add="The Gardens; Old Garden",
        locality_display="Synthetic Hill",
        lat="19.001000",
        lon="72.800000",
        admin_region="Maharashtra",
        country_code="IN",
        timezone="Asia/Kolkata",
        boundary_type_current="none",
        boundary_class="C",
        geofence_radius_m="350",
        crowd_contribution_eligible="no",
        description="A synthetic garden used only by tests.",
        description_source_key="rova-editorial",
        opening_hours_json=HOURS,
        hours_state="verified",
        hours_source_key="rova-editorial-hours",
        hours_verified_at="2026-12-01T10:00:00Z",
        hours_evidence_ref="synthetic evidence note",
        launch_wave="A",
        cluster_code="SYN-CLUSTER",
        publication_status="draft",
        closure_or_season_rule="closed during synthetic monsoon",
        besttime_identity_state="not_tested",
        review_note="synthetic review note",
        **REVIEW,
        **photo(),
    )


async def test_header_must_be_the_53_column_template(session) -> None:  # noqa: ANN001
    good = sheet(update(uuid.uuid4(), "x")).decode()
    for broken in (
        good.replace("review_note", "reviewer_note", 1),
        good.replace(",review_note", "", 1),
        good.replace("review_note", "review_note,review_note", 1),
    ):
        with pytest.raises(curation.CurationError) as exc:
            await run(broken.encode())
        assert exc.value.code == "not_the_template"


async def test_any_invalid_row_aborts_the_whole_file_and_reports_every_row(session, tmp_path) -> None:  # noqa: ANN001
    good = await venue(session, "Synthetic Gardens")
    other = await venue(session, "Synthetic Fort", 19.01, category="fort", osm=1002)
    before = await dump(session)
    hours = {"opening_hours_json": HOURS, "hours_source_key": "rova-editorial-hours"}
    rows = [
        update(good, "Synthetic Gardens", "OK", description="Fine.", description_source_key="rova-editorial"),
        update(other, "Synthetic Fort", "CATEGORY", category_override="castle_of_clouds"),
        update(other, "Synthetic Fort", "NOSOURCE", description="No source."),
        update(other, "Synthetic Fort", "HOURS", **hours),
        update(other, "Wrong Name", "NAME"),
        update(other, "Synthetic Fort", "OSMREF", osm_type="way", osm_id="999"),
        update(other, "Synthetic Fort", "AMBIGUOUS", osm_type="way", osm_id="1001"),
        update(uuid.uuid4(), "Synthetic Fort", "MISSING"),
        update(other, "Synthetic Fort", "SENTINEL", description=curation.CLEAR),
        update(other, "Synthetic Fort", "COORDS", lat="19.020000", lon="72.800000"),
        update(other, "Synthetic Fort", "HOST", **photo(photo_url="https://images.example.org/a.jpg")),
        update(other, "Synthetic Fort", "HTTP", **photo(photo_url=f"http://{HOST}/a.jpg")),
        update(other, "Synthetic Fort", "LICENCE", photo_source_key="rova-photography", photo_source_ref="x"),
        update(other, "Synthetic Fort", "COUNTRY", country_code="GB"),
        update(other, "Synthetic Fort", "PERSONAL", content_reviewed_by="a@b.test", content_reviewed_at="2026-12-01"),
        update(other, "Synthetic Fort", "FUTURE", geo_checked_by="x", geo_checked_at="2999-01-01"),
        update(other, "Synthetic Fort", "RANGE", lat="200", lon="72.8", **REVIEW),
        update(other, "Synthetic Fort", "BESTTIME", besttime_identity_state="mapped"),
        {
            "import_key": "ADDPHOTO",
            "operation": "add_photo",
            "destination_id": str(other),
            "review_note": "x",
            **photo(),
        },
        {"import_key": "NEW", "operation": "create_new", "display_name": "Synthetic Street"},
        {"import_key": "CLEARNAME", "operation": "clear", "destination_id": str(other), "display_name": curation.CLEAR},
        {"import_key": "OP", "operation": "delete", "destination_id": str(other)},
    ]
    result = await run(sheet(*rows), tmp_path / "recovery")
    assert result["status"] == "invalid" and result["batch_id"] is None
    got = codes(result)
    assert got.pop("OK") == set()
    for key, code in {
        "CATEGORY": "unknown_category",
        "NOSOURCE": "missing_source",
        "HOURS": "unverified_hours",
        "NAME": "name_mismatch",
        "OSMREF": "identity_mismatch",
        "AMBIGUOUS": "ambiguous_identity",
        "MISSING": "destination_not_found",
        "SENTINEL": "clear_outside_clear_operation",
        "COORDS": "unchecked_coordinates",
        "HOST": "photo_host_not_approved",
        "HTTP": "invalid_url",
        "LICENCE": "missing_licence_data",
        "COUNTRY": "country_mismatch",
        "PERSONAL": "personal_data",
        "FUTURE": "invalid_value",
        "RANGE": "coordinates_out_of_range",
        "BESTTIME": "provider_owned",
        "ADDPHOTO": "unsupported_columns",
        "NEW": "missing_value",
        "CLEARNAME": "not_clearable",
        "OP": "unknown_operation",
    }.items():
        assert code in got[key], (key, got[key])
    assert await dump(session) == before  # atomic: the valid row wrote nothing either
    assert not list((tmp_path / "recovery").glob("*"))


async def test_dry_run_previews_every_write_and_changes_nothing(session) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens")
    before = await dump(session)
    result = await run(sheet(full_update(ident)))
    assert (result["command"], result["status"], result["batch_id"]) == ("dry_run", "ok", None)
    [row] = result["rows"]
    changes = {(c["table"], c["field"]): (c["before"], c["after"]) for c in row["changes"]}
    assert changes[("destinations", "name")] == ("Synthetic Gardens", "Synthetic Botanical Gardens")
    assert changes[("destinations", "location")] == ([19.0, 72.8], [19.001, 72.8])
    assert changes[("destination_publication", "status")] == (None, "draft")
    assert ("destination_photos", "url") in changes
    assert changes[("launch_areas", "code")] == (None, "SYN-CLUSTER")
    json.dumps(result)
    assert await dump(session) == before


async def test_apply_verify_repeat_and_unrelated_data(client, session, tmp_path) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens", hours=True)
    bystander = await venue(session, "Synthetic Bystander", 19.5, osm=2002)
    user = await sign_in(client)
    uid = uuid.UUID((await client.get("/api/v1/me", headers=user["headers"])).json()["id"])
    await f.raw(
        session,
        "INSERT INTO footprints (id, user_id, destination_id, visited_at, location_verified) "
        "VALUES (:i, :u, :d, now(), true)",
        i=uuid.uuid4(),
        u=uid,
        d=ident,
    )
    await f.raw(
        session,
        "INSERT INTO sensitive.crowd_observations (destination_id, window_start, contributor_hash, accuracy_m) "
        "VALUES (:d, now(), decode('00', 'hex'), 10)",
        d=ident,
    )
    await f.raw(session, "INSERT INTO besttime_venue_mappings (destination_id) VALUES (:d)", d=ident)
    await session.commit()
    kept = (
        "footprints",
        "sensitive.crowd_observations",
        "besttime_venue_mappings",
        "besttime_usage",
        "destination_osm_refs",
    )
    before = await dump(session, *kept)
    untouched = await one(session, bystander)

    data = sheet(full_update(ident))
    assert (await verify(data))["status"] == "mismatch"
    recovery = tmp_path / "recovery"
    result = await run(data, recovery)
    assert result["status"] == "applied", result
    d = await one(session, ident)
    assert (d["name"], d["category"], d["locality"]) == ("Synthetic Botanical Gardens", "garden", "Synthetic Hill")
    assert d["alt_names"] == ["The Gardens", "Old Garden"] and d["geofence_radius_m"] == 350
    assert d["lat"] == pytest.approx(19.001) and d["crowd_contribution_eligible"] is False
    assert d["hours_source"] == "rova-editorial-hours" and [h["day"] for h in d["opening_hours"]] == [0, 1]
    assert (d["source_ref"], d["osm_id"], d["status"]) == ("way/1001", 1001, "active")
    assert d["editorial_fields"] == sorted(
        ["alt_names", "category", "crowd_contribution_eligible", "description", "locality", "location", "name",
         "opening_hours", "photos"]
    )  # fmt: skip
    assert await f.raw(
        session,
        "select status, launch_area_code, launch_wave, boundary_class, reviewed_by, closure_rule, hours_evidence_ref "
        "from destination_publication",
    ) == [("draft", "SYN-CLUSTER", "A", "C", "content-lead", "closed during synthetic monsoon",
           "synthetic evidence note")]  # fmt: skip
    assert await f.raw(session, "select code, supported from launch_areas") == [("SYN-CLUSTER", False)]
    assert await f.raw(
        session,
        "select key, is_simulated from data_sources where key like 'rova-%' order by key",
    ) == [("rova-editorial", False), ("rova-editorial-hours", False), ("rova-photography", False)]
    assert await dump(session, *kept) == before and await one(session, bystander) == untouched

    # Recovery information: in the database and in an owner-only file, with pre-images.
    path = Path(result["recovery_file"])
    assert path.parent == recovery and stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(recovery.stat().st_mode) == 0o700
    saved = json.loads(path.read_text())
    assert saved["state"] == "committed" and saved["batch_id"] == result["batch_id"]
    pre = next(c["pre_image"] for c in saved["changes"] if c["table_name"] == "destinations")
    assert pre["name"] == "Synthetic Gardens"
    assert await f.raw(session, "select status, actor, row_count from curation_batches") == [
        ("applied", "content-lead", 1)
    ]
    assert await f.raw(
        session, "select count(*) from curation_changes where table_name <> 'destinations' and pre_image is null"
    ) == [(2,)]  # publication record and photo were created

    assert (await verify(data))["status"] == "ok"
    state = await dump(session)
    again = await run(data, recovery)
    assert (again["status"], again["batch_id"]) == ("no_changes", None)
    assert again["rows"][0]["action"] == "unchanged"
    assert await dump(session) == state  # zero material changes, no new batch
    assert (await f.raw(session, "select count(*) from besttime_usage")) == [(0,)]

    r = await client.get(f"/api/v1/destinations/{ident}")
    body = r.json()
    assert r.status_code == 200 and body["description"] == "A synthetic garden used only by tests."
    assert body["opening_hours"]["status"] == "verified" and body["photos"][0]["attribution"]


async def test_create_new_needs_approval_stays_private_and_is_idempotent(
    client,  # noqa: ANN001
    session,  # noqa: ANN001
    tmp_path,
    monkeypatch,
) -> None:
    recovery = tmp_path / "recovery"
    data = sheet(new_record(description="A synthetic promenade.", description_source_key="rova-editorial"))
    result = await run(data, recovery)
    assert result["status"] == "applied" and result["summary"]["create"] == 1, result
    ident = uuid.UUID(result["rows"][0]["destination_id"])
    d = await one(session, ident)
    assert (d["status"], d["source_ref"], d["geofence_radius_m"]) == ("inactive", "SYN-NEW-1", 200)
    assert {"name", "category", "location", "description"} <= set(d["editorial_fields"])
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 404  # a draft is not public
    assert (await verify(data))["status"] == "ok"
    again = await run(data, recovery)
    assert again["status"] == "no_changes" and again["rows"][0]["destination_id"] == str(ident)

    # Publication goes through set_status: blockers fail the file and nothing is written.
    publish = sheet(new_record(publication_status="published"))

    async def blocked(*_: object) -> list[hygiene.Blocker]:
        return [hygiene.Blocker("synthetic_blocker", "not ready")]

    monkeypatch.setattr(hygiene, "publication_blockers", blocked)
    refused = await run(publish, recovery)
    assert refused["status"] == "invalid" and codes(refused)["SYN-NEW-1"] == {"publication_blocked"}
    assert (await one(session, ident))["status"] == "inactive"

    async def none(*_: object) -> list[hygiene.Blocker]:
        return []

    monkeypatch.setattr(hygiene, "publication_blockers", none)
    assert (await run(publish, recovery))["status"] == "applied"
    assert (await one(session, ident))["status"] == "active"
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 200
    assert await f.raw(session, "select status from destination_publication") == [("published",)]

    # The draft file again: a published record is not demoted by a default value, and the preview says so.
    stale = await run(data, recovery)
    assert stale["status"] == "no_changes" and "not applied" in stale["rows"][0]["warnings"][0]
    withdrawn = await run(sheet(new_record(publication_status="unpublished")), recovery)
    assert withdrawn["status"] == "applied"
    assert await f.raw(session, "select status from destination_publication") == [("unpublished",)]


async def test_create_new_refuses_a_likely_duplicate_and_records_listed_ones(session, tmp_path) -> None:  # noqa: ANN001
    existing = await venue(session, "Synthetic Promenade", 19.1001, 72.9)
    result = await run(sheet(new_record()), tmp_path / "r")
    assert codes(result)["SYN-NEW-1"] == {"possible_duplicate"}
    assert str(existing) in result["rows"][0]["errors"][0]["message"]
    assert await f.raw(session, "select count(*) from destinations") == [(1,)]
    await session.rollback()
    listed = await run(sheet(new_record(duplicate_ids_to_review=str(existing))), tmp_path / "r")
    assert listed["status"] == "applied"
    assert await f.raw(session, "select state from destination_duplicate_reviews") == [("pending",)]


async def test_new_point_must_be_inside_a_known_region(session, tmp_path) -> None:  # noqa: ANN001
    await f.place(session, "x", 19.0, 72.8, "MULTIPOLYGON(((72 18, 73 18, 73 20, 72 20, 72 18)))")
    await f.raw(session, "UPDATE places SET kind = 'state', name = 'Maharashtra'")
    await session.commit()
    outside = await run(sheet(new_record(lat="12.970000", lon="77.590000")))
    assert codes(outside)["SYN-NEW-1"] == {"outside_region"}
    assert (await run(sheet(new_record())))["status"] == "ok"


async def test_several_photographs_and_metadata_corrections(session, tmp_path) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens")
    recovery = tmp_path / "r"
    extra = [
        {"import_key": "SYN-1", "operation": "add_photo", "destination_id": str(ident), **photo(ref)}
        for ref in ("shoot-1/b", "shoot-1/c")
    ]
    data = sheet(update(ident, "Synthetic Gardens", **photo()), *extra)
    assert (await run(data, recovery))["status"] == "applied"
    rows = "select source_ref, position, author from destination_photos order by position"
    assert await f.raw(session, rows) == [
        (ref, i, "Synthetic Photographer") for i, ref in enumerate(("shoot-1/a", "shoot-1/b", "shoot-1/c"))
    ]
    await session.rollback()
    assert (await run(data, recovery))["status"] == "no_changes"

    fix = {
        "import_key": "SYN-1",
        "operation": "add_photo",
        "destination_id": str(ident),
        "photo_source_key": "rova-photography",
        "photo_source_ref": "shoot-1/b",
        "photo_author": "Corrected Author",
    }
    result = await run(sheet(fix), recovery)
    assert result["status"] == "applied"
    assert [c["field"] for c in result["rows"][0]["changes"]] == ["author"]  # blank cells kept the rest
    assert (await f.raw(session, rows))[1] == ("shoot-1/b", 1, "Corrected Author")
    assert await f.raw(session, "select count(*), count(url) from destination_photos") == [(3, 3)]
    assert "photos" in (await one(session, ident))["editorial_fields"]


async def test_blank_preserves_and_clear_removes_only_marked_fields(session, tmp_path) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens", hours=True, locality="Old Locality")
    recovery = tmp_path / "r"
    assert (await run(sheet(full_update(ident)), recovery))["status"] == "applied"
    full = await one(session, ident)

    blank = await run(sheet(update(ident, "Synthetic Gardens")), recovery)
    assert blank["status"] == "no_changes" and await one(session, ident) == full

    clear = {
        "import_key": "SYN-1",
        "operation": "clear",
        "destination_id": str(ident),
        "opening_hours_json": curation.CLEAR,
        "review_note": curation.CLEAR,
        "photo_url": curation.CLEAR,
        "photo_source_key": "rova-photography",
        "photo_source_ref": "shoot-1/a",
    }
    result = await run(sheet(clear), recovery)
    assert result["status"] == "applied", result
    d = await one(session, ident)
    assert (d["opening_hours"], d["hours_verified_at"], d["hours_source"]) == (None, None, "rova-editorial-hours")
    assert {"opening_hours", "photos"} <= set(d["editorial_fields"])
    for column in ("description", "locality", "alt_names", "name", "category"):
        assert d[column] == full[column]
    assert await f.raw(session, "select review_note, closure_rule from destination_publication") == [
        (None, "closed during synthetic monsoon")
    ]
    assert await f.raw(session, "select count(*) from destination_photos") == [(0,)]
    await session.rollback()
    assert (await run(sheet(clear), recovery))["status"] == "no_changes"
    assert (await verify(sheet(clear)))["status"] == "ok"

    rest = {
        "import_key": "SYN-1",
        "operation": "clear",
        "destination_id": str(ident),
        "description": curation.CLEAR,
        "locality_display": curation.CLEAR,
        "alt_names_add": curation.CLEAR,
        "cluster_code": curation.CLEAR,
    }
    assert (await run(sheet(rest), recovery))["status"] == "applied"
    d = await one(session, ident)
    assert (d["description"], d["description_source_id"], d["locality"], d["alt_names"]) == (None,) * 4
    assert await f.raw(session, "select launch_area_code, launch_wave from destination_publication") == [(None, "A")]
    assert (await verify(sheet(rest)))["status"] == "ok"


async def test_parent_and_duplicate_columns_record_review_pairs(session, tmp_path) -> None:  # noqa: ANN001
    parent = await venue(session, "Synthetic Park")
    child = await venue(session, "Synthetic Glasshouse", 19.0001, osm=1002)
    twin = await venue(session, "Synthetic Glass House", 19.0002, osm=1003)
    row = update(child, "Synthetic Glasshouse", parent_destination_id=str(parent), duplicate_ids_to_review=str(twin))
    assert codes(await run(sheet(row)))["SYN-1"] == {"not_reviewed"}
    data = sheet(row | REVIEW)
    assert (await run(data, tmp_path / "r"))["status"] == "applied"
    rows = await f.raw(
        session,
        "select state, primary_destination_id, reviewed_by from destination_duplicate_reviews order by state",
    )
    assert rows == [("parent_child", parent, "content-lead"), ("pending", None, None)]
    await session.rollback()
    assert (await run(data, tmp_path / "r"))["status"] == "no_changes"
    assert (await verify(data))["status"] == "ok"


@pytest.mark.parametrize("target", ["unpublished", "rejected"])
async def test_withdrawing_a_created_record_makes_it_inactive_again(
    client,  # noqa: ANN001
    session,  # noqa: ANN001
    tmp_path,
    no_blockers,
    target,
) -> None:
    recovery = tmp_path / "r"
    publish = sheet(new_record(publication_status="published"))
    ident = uuid.UUID((await run(publish, recovery))["rows"][0]["destination_id"])
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 200

    withdraw = sheet(new_record(publication_status=target))
    result = await run(withdraw, recovery)
    assert result["status"] == "applied", result
    assert (await one(session, ident))["status"] == "inactive"
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 404  # the filter is off
    assert (await run(withdraw, recovery))["status"] == "no_changes"

    # Rolling the withdrawal back publishes it again; publishing through the import still works afterwards.
    assert (await rollback(result["batch_id"]))["status"] == "rolled_back"
    assert (await one(session, ident))["status"] == "active"
    assert await f.raw(session, "select status from destination_publication") == [("published",)]
    await session.rollback()
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 200
    assert (await run(withdraw, recovery))["status"] == "applied"
    assert (await run(publish, recovery))["status"] == "applied"
    assert (await one(session, ident))["status"] == "active"


async def test_withdrawal_repairs_an_active_draft_but_not_a_catalogue_venue(session, tmp_path, no_blockers) -> None:  # noqa: ANN001
    recovery = tmp_path / "r"
    publish = sheet(new_record(publication_status="published"))
    ident = uuid.UUID((await run(publish, recovery))["rows"][0]["destination_id"])
    # Withdrawn without the import, which deactivates it too (B1-02).
    await publication.set_status(session, ident, publication.PublicationStatus.UNPUBLISHED, "OPS")
    await session.commit()
    assert (await one(session, ident))["status"] == "inactive"
    # A record withdrawn before that correction is still active until a withdrawal row is applied.
    await f.raw(session, "UPDATE destinations SET status = 'active' WHERE id = :d", d=ident)
    await session.commit()
    withdraw = sheet(new_record(publication_status="unpublished"))
    assert (await run(withdraw, recovery))["status"] == "applied"
    assert (await one(session, ident))["status"] == "inactive"

    # Once a refresh has linked an OSM object, the record is a catalogue venue and stays active.
    assert (await run(publish, recovery))["status"] == "applied"
    await f.raw(
        session,
        "INSERT INTO destination_osm_refs (osm_type, osm_id, destination_id, role) VALUES ('node', 7, :d, 'primary')",
        d=ident,
    )
    await session.commit()
    assert (await run(withdraw, recovery))["status"] == "applied"
    assert (await one(session, ident))["status"] == "active"
    # A catalogue record the import did not create is never deactivated.
    other = await venue(session, "Synthetic Gardens")
    row = update(other, "Synthetic Gardens", publication_status="unpublished", **REVIEW)
    assert (await run(sheet(row), recovery))["status"] == "applied"
    assert (await one(session, other))["status"] == "active"


async def test_rollback_restores_the_previous_state(client, session, tmp_path, no_blockers) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens", hours=True)
    other = await venue(session, "Synthetic Fort", 19.5, category="fort", osm=1002)
    recovery = tmp_path / "r"
    first = await run(sheet(update(ident, "Synthetic Gardens", **photo("old/1"))), recovery)
    assert first["status"] == "applied"
    tables = ("destinations", "destination_publication", "destination_photos", "destination_duplicate_reviews")
    before = await dump(session, *tables)

    data = sheet(
        full_update(ident) | {"publication_status": "published", "duplicate_ids_to_review": str(other)},
        new_record(publication_status="published"),
    )
    result = await run(data, recovery)
    assert result["status"] == "applied", result
    created = uuid.UUID(result["rows"][1]["destination_id"])
    cleared = await run(
        sheet(
            {
                "import_key": "SYN-1",
                "operation": "clear",
                "destination_id": str(ident),
                "photo_url": curation.CLEAR,
                "photo_source_key": "rova-photography",
                "photo_source_ref": "old/1",
            }
        ),
        recovery,
    )
    assert cleared["status"] == "applied"
    assert (await rollback(cleared["batch_id"]))["status"] == "rolled_back"  # the deleted photo row returns

    preview = await rollback(result["batch_id"], dry_run=True)
    assert preview["status"] == "ok" and preview["conflicts"] == []
    assert (await verify(data))["status"] == "ok"  # the preview wrote nothing
    assert (await rollback(result["batch_id"]))["status"] == "rolled_back"

    after = await dump(session, *tables)
    # The created record is kept, inactive and unpublished; everything else is exactly as before.
    assert (await one(session, created))["status"] == "inactive"
    assert await f.raw(session, "select status from destination_publication where destination_id = :d", d=created) == [
        ("unpublished",)
    ]
    assert (await client.get(f"/api/v1/destinations/{created}")).status_code == 404
    for table in tables:
        assert [r for r in after[table] if str(created) not in r] == before[table], table
    assert await f.raw(
        session, "select status from curation_batches where id = :i", i=uuid.UUID(result["batch_id"])
    ) == [("rolled_back",)]
    await session.rollback()
    with pytest.raises(curation.CurationError) as twice:
        await rollback(result["batch_id"])
    assert twice.value.code == "already_rolled_back"
    with pytest.raises(curation.CurationError) as unknown:
        await rollback(str(uuid.uuid4()))
    assert unknown.value.code == "unknown_batch"

    # The same file can be applied again after a rollback.
    again = await run(data, recovery)
    assert again["status"] == "applied" and again["rows"][1]["destination_id"] == str(created)
    assert (await verify(data))["status"] == "ok"


async def test_rollback_refuses_newer_changes_and_keeps_unrelated_ones(session, tmp_path) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens")
    recovery = tmp_path / "r"
    first = await run(
        sheet(update(ident, "Synthetic Gardens", description="First.", description_source_key="rova-editorial")),
        recovery,
    )
    second = await run(
        sheet(update(ident, "Synthetic Gardens", description="Second.", description_source_key="rova-editorial")),
        recovery,
    )
    state = await dump(session)
    refused = await rollback(first["batch_id"])
    assert refused["status"] == "conflict"
    assert refused["conflicts"] == [{"table": "destinations", "row_key": str(ident), "columns": ["description"]}]
    assert await dump(session) == state

    # A later import of another field and a source refresh of a column the batch never wrote are kept.
    third = await run(sheet(update(ident, "Synthetic Gardens", display_name="Reviewed Gardens")), recovery)
    await f.raw(session, "UPDATE destinations SET website = 'https://example.test' WHERE id = :i", i=ident)
    await session.commit()
    assert (await rollback(second["batch_id"]))["status"] == "rolled_back"
    d = await one(session, ident)
    assert (d["description"], d["name"], d["website"]) == ("First.", "Reviewed Gardens", "https://example.test")
    assert d["editorial_fields"] == ["description", "name"]
    assert third["status"] == "applied"
    assert (await rollback(first["batch_id"]))["status"] == "rolled_back"
    d = await one(session, ident)
    assert (d["description"], d["editorial_fields"]) == (None, ["name"])


async def test_rollback_does_not_withdraw_a_created_record_that_changed(session, tmp_path, no_blockers) -> None:  # noqa: ANN001
    created = await run(sheet(new_record()), tmp_path / "r")
    published = await run(sheet(new_record(publication_status="published")), tmp_path / "r")
    assert published["status"] == "applied"
    refused = await rollback(created["batch_id"])
    assert refused["status"] == "conflict"
    assert {c["table"] for c in refused["conflicts"]} == {"destinations", "destination_publication"}


async def test_new_record_takes_photos_from_the_same_file_and_rows_must_not_contradict(session, tmp_path) -> None:  # noqa: ANN001
    extra = {
        "import_key": "SYN-NEW-1",
        "operation": "add_photo",
        "editorial_source_key": "rova-editorial",
        "editorial_source_ref": "SYN-NEW-1",
        **photo("new/b"),
    }
    result = await run(sheet(extra, new_record(**photo("new/a"))), tmp_path / "r")
    assert result["status"] == "applied", result
    assert await f.raw(session, "select source_ref from destination_photos order by position") == [
        ("new/a",),
        ("new/b",),
    ]
    await session.rollback()

    ident = await venue(session, "Synthetic Gardens")
    text_a = {"description": "A.", "description_source_key": "rova-editorial"}
    clear = {"import_key": "C", "operation": "clear", "destination_id": str(ident), "description": curation.CLEAR}
    contradiction = await run(sheet(update(ident, "Synthetic Gardens", "U", **text_a), clear))
    assert codes(contradiction)["C"] == {"contradicting_rows"}
    twice = await run(sheet(update(ident, "Synthetic Gardens", "U1"), update(ident, "Synthetic Gardens", "U2")))
    assert codes(twice) == {"U1": set(), "U2": {"destination_repeated"}}
    same_photo = {"import_key": "P", "operation": "add_photo", "destination_id": str(ident), **photo("x")}
    repeated = await run(sheet(update(ident, "Synthetic Gardens", "U", **photo("x")), same_photo))
    assert codes(repeated)["P"] == {"photo_repeated"}


async def test_rollback_does_not_hide_a_created_record_linked_to_osm_since(session, tmp_path) -> None:  # noqa: ANN001
    created = await run(sheet(new_record()), tmp_path / "r")
    await f.raw(
        session,
        "INSERT INTO destination_osm_refs (osm_type, osm_id, destination_id, role) VALUES ('node', 7, :d, 'primary')",
        d=uuid.UUID(created["rows"][0]["destination_id"]),
    )
    await session.commit()
    refused = await rollback(created["batch_id"])
    assert refused["status"] == "conflict" and refused["conflicts"][0]["columns"] == ["osm_link"]


async def test_concurrent_import_is_refused(session, tmp_path) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens")
    async with get_sessionmaker()() as holder:
        await holder.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": CURATION_LOCK_KEY})
        with pytest.raises(curation.CurationError) as exc:
            await run(sheet(full_update(ident)), tmp_path / "r")
        assert exc.value.code == "concurrent_curation"
        with pytest.raises(curation.CurationError):
            await rollback(str(uuid.uuid4()))
    assert (await run(sheet(full_update(ident)), tmp_path / "r"))["status"] == "applied"


async def test_interrupted_apply_changes_nothing_and_leaves_its_recovery_file(
    session,  # noqa: ANN001
    tmp_path,
    monkeypatch,
) -> None:
    ident = await venue(session, "Synthetic Gardens")
    before = await dump(session)
    recovery = tmp_path / "r"
    write = curation._write_private

    def die_after_writing(path: Path, payload: dict) -> None:
        write(path, payload)
        raise KeyboardInterrupt  # the process stops between the recovery file and the commit

    monkeypatch.setattr(curation, "_write_private", die_after_writing)
    with pytest.raises(KeyboardInterrupt):
        await run(sheet(full_update(ident)), recovery)
    assert await dump(session) == before
    [path] = recovery.glob("*.json")
    assert json.loads(path.read_text())["state"] == "prepared"
    with pytest.raises(curation.CurationError) as exc:
        await rollback(path.stem)
    assert exc.value.code == "unknown_batch"


def test_recovery_directory_must_not_be_picked_up_by_git(tmp_path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)  # noqa: S603, S607
    with pytest.raises(curation.CurationError) as exc:
        curation.recovery_directory(repo / "recovery")
    assert exc.value.code == "recovery_dir_in_git" and not (repo / "recovery").exists()
    (repo / ".gitignore").write_text("private/\n")
    assert curation.recovery_directory(repo / "private" / "recovery").is_dir()


async def test_command_line(session, tmp_path) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens")
    sheet_file = tmp_path / "synthetic.csv"
    sheet_file.write_bytes(sheet(full_update(ident)))

    def cli(*args: str) -> tuple[int, dict]:
        done = subprocess.run(  # noqa: S603
            [sys.executable, str(BACKEND / "scripts" / "venue_curate.py"), *args],
            capture_output=True,
            text=True,
            cwd=BACKEND,
            timeout=60,
        )
        assert done.stdout, done.stderr
        return done.returncode, json.loads(done.stdout.strip().splitlines()[-1])

    apply = [str(sheet_file), "--apply", "--actor", "content-lead", "--recovery-dir", str(tmp_path / "r"),
             "--photo-host", HOST]  # fmt: skip
    rc, out = cli(str(sheet_file), "--photo-host", HOST)
    assert (rc, out["command"], out["status"]) == (0, "dry_run", "ok")
    assert await f.raw(session, "select count(*) from curation_batches") == [(0,)]
    await session.rollback()
    rc, out = cli(str(sheet_file))  # no approved photo host
    assert (rc, out["status"]) == (1, "invalid")
    rc, out = cli(str(sheet_file), "--verify")
    assert (rc, out["status"]) == (1, "mismatch")
    rc, out = cli(str(sheet_file), "--apply", "--photo-host", HOST)
    assert (rc, out["code"]) == (2, "actor_required")
    rc, applied = cli(*apply)
    assert (rc, applied["status"]) == (0, "applied")
    rc, out = cli(str(sheet_file), "--verify")
    assert (rc, out["status"]) == (0, "ok")
    rc, out = cli("--rollback", applied["batch_id"], "--actor", "content-lead")
    assert (rc, out["status"]) == (0, "rolled_back")
    assert (await one(session, ident))["name"] == "Synthetic Gardens"
