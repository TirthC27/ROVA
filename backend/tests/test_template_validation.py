"""Batch 3 validation of the original 54-row, 53-column destination import template (regional audit, PR #18).

tests/fixtures/pilot/original_template.csv is a byte copy of `09-seeding/DESTINATION_IMPORT_TEMPLATE.csv`: public
shortlisted destinations only. The catalogue here is synthetic: stand-ins built from the template's own identity
columns. The check against the authorised catalogue is tests/test_template_catalogue_identity.py.

Set ROVA_TEMPLATE_RESULT to a path to get the counts as JSON."""

from __future__ import annotations

import csv
import hashlib
import uuid
from collections import Counter
from pathlib import Path

import httpx
import pytest

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.domains.discovery import publication
from app.domains.discovery.venues import curation, review
from app.domains.discovery.venues.curation_contract import TEMPLATE_COLUMNS
from tests import factories as f
from tests.fixtures.pilot import evidence
from tests.test_curation_import import REVIEW, codes, dump, new_record, photo, run, sheet, update, venue

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "tests/fixtures/pilot/original_template.csv"
TEMPLATE_SHA256 = "1305d7c239492ba1cd15553f651f8302ca635b3a45686ce4fb376fb279826d5c"
CONTENT = ROOT / "content/regional_launch"
API = "/api/v1"
APPROVAL = ("lat", "lon", "geo_checked_by", "geo_checked_at", "content_reviewed_by", "content_reviewed_at")
# Synthetic points for the three proposed records, used only in the test database.
NEW_POINTS = {"RB-029": ("18.910000", "72.810000"), "RB-044": ("12.990000", "77.620000"),
              "RB-045": ("12.985000", "77.640000")}  # fmt: skip


def template() -> list[dict[str, str]]:
    with TEMPLATE.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def filled(row: dict[str, str], **cells: str) -> dict[str, str]:
    return {k: v for k, v in (row | cells).items() if v}


def approved(row: dict[str, str]) -> dict[str, str]:
    """A proposed record with synthetic approval data; the template itself has none."""
    lat, lon = NEW_POINTS[row["import_key"]]
    return filled(row, lat=lat, lon=lon, **REVIEW)


def drafts() -> list[dict[str, str]]:
    """The 54 rows as drafts: existing rows as they are, proposed rows with synthetic approvals."""
    return [filled(r) if r["operation"] == "update_existing" else approved(r) for r in template()]


async def stand_in(session, source: uuid.UUID, ident: str, name: str, row: dict[str, str], **extra: object) -> None:  # noqa: ANN001
    values: dict[str, object] = {
        "id": uuid.UUID(ident),
        "name": name,
        "category": row["category"],
        "lat": float(row["lat"]),
        "lon": float(row["lon"]),
        "cc": row["country_code"],
        "tz": row["timezone"],
        "region": row["admin_region"],
        "src": source,
        "ref": f"synthetic/{ident}",
        "osm_type": None,
        "osm_id": None,
        "radius": int(row["geofence_radius_m"]),
        "eligible": row["crowd_contribution_eligible"] == "yes",
        "mapped": row["boundary_type_current"] == "mapped",
    } | extra
    await f.raw(
        session,
        "INSERT INTO destinations (id, name, category, location, country_code, timezone, admin_region, source_id, "
        "source_ref, osm_type, osm_id, geofence_radius_m, crowd_contribution_eligible, boundary, boundary_type, "
        "boundary_confidence) VALUES (:id, :name, :category, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), :cc, :tz, "
        ":region, :src, :ref, :osm_type, :osm_id, :radius, :eligible, CASE WHEN :mapped THEN CAST(ST_Multi(CAST("
        "ST_Buffer(CAST(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS geography), 40) AS geometry)) AS geography) "
        "END, CASE WHEN :mapped THEN 'mapped' ELSE 'none' END, CASE WHEN :mapped THEN 'high' END)",
        **values,
    )
    if values["osm_id"] is not None:
        await f.raw(
            session,
            "INSERT INTO destination_osm_refs (osm_type, osm_id, destination_id, role) VALUES (:t, :o, :d, 'primary')",
            t=values["osm_type"],
            o=values["osm_id"],
            d=values["id"],
        )


async def catalogue(session) -> dict[str, int]:  # noqa: ANN001
    """The 51 existing records and the records the template lists as possible duplicates of them."""
    source = await f.source(session, "osm-destinations")
    existing = [r for r in template() if r["operation"] == "update_existing"]
    for r in existing:
        await stand_in(
            session,
            source,
            r["destination_id"],
            r["expected_catalogue_name"],
            r,
            osm_type=r["osm_type"],
            osm_id=int(r["osm_id"]),
        )
    known = {r["destination_id"] for r in existing}
    partners = 0
    for r in existing:
        for other in filter(None, r["duplicate_ids_to_review"].split(";")):
            if other.strip() in known:
                continue
            partners += 1
            near = r | {"lat": str(float(r["lat"]) + 0.0003), "boundary_type_current": "none"}
            await stand_in(session, source, other.strip(), f"Synthetic Partner {partners}", near)
            known.add(other.strip())
    await session.commit()
    return {"existing": len(existing), "duplicate_partners": partners}


async def served(client: httpx.AsyncClient, ids: list[str]) -> list[dict]:
    out = []
    for ident in ids:
        r = await client.get(f"{API}/destinations/{ident}")
        assert r.status_code in (200, 404), r.text
        if r.status_code == 200:
            out.append(r.json())
    return out


def test_the_template_has_the_53_columns_and_54_rows() -> None:
    assert hashlib.sha256(TEMPLATE.read_bytes()).hexdigest() == TEMPLATE_SHA256
    rows = template()
    assert tuple(rows[0]) == TEMPLATE_COLUMNS and len(TEMPLATE_COLUMNS) == 53
    assert Counter(r["operation"] for r in rows) == {"update_existing": 51, "create_new": 3}
    assert {r["publication_status"] for r in rows} == {"draft"}
    assert len({r["destination_id"] for r in rows if r["destination_id"]}) == 51
    parsed = curation.parse(TEMPLATE.read_bytes())
    assert [r.import_key for r in parsed] == [r["import_key"] for r in rows]
    assert Counter(e["code"] for r in parsed for e in r.errors) == {"missing_value": 3}
    evidence.record(
        "ROVA_TEMPLATE_RESULT",
        "template_file",
        {
            "rows": len(rows),
            "columns": len(TEMPLATE_COLUMNS),
            "columns_with_data": sum(any(r[c] for r in rows) for c in TEMPLATE_COLUMNS),
            "columns_blank_in_every_row": sum(not any(r[c] for r in rows) for c in TEMPLATE_COLUMNS),
        },
    )


LONG = "x" * 2100
# column -> (kind of the base row, cells to set, the error code or warning that proves the value was read)
PROBES: dict[str, tuple[str, dict[str, str], str]] = {
    "import_key": ("update", {"import_key": ""}, "missing_value"),
    "operation": ("update", {"operation": "upsert"}, "unknown_operation"),
    "destination_id": ("update", {"destination_id": "not-a-uuid"}, "invalid_value"),
    "osm_type": ("update", {"osm_type": "area", "osm_id": "1001"}, "invalid_value"),
    "osm_id": ("update", {"osm_type": "way", "osm_id": "999"}, "identity_mismatch"),
    "editorial_source_key": ("new", {"editorial_source_key": "someone-else"}, "invalid_value"),
    "editorial_source_ref": (
        "update",
        {"editorial_source_key": "rova-editorial", "editorial_source_ref": "nobody"},
        "identity_mismatch",
    ),
    "expected_catalogue_name": ("update", {"expected_catalogue_name": "Another Name"}, "name_mismatch"),
    "launch_wave": ("update", {"launch_wave": LONG}, "too_long"),
    "cluster_code": ("update", {"cluster_code": LONG}, "too_long"),
    "publication_status": ("update", {"publication_status": "live"}, "invalid_value"),
    "display_name": ("update", {"display_name": LONG}, "too_long"),
    "alt_names_add": ("update", {"alt_names_add": "x" * 201}, "too_long"),
    "category": ("update", {"category": "museum"}, "category_mismatch"),
    "category_override": ("update", {"category_override": "castle_of_clouds"}, "unknown_category"),
    "lat": ("update", {"lat": "19.5", "lon": "72.8"}, "unchecked_coordinates"),
    "lon": ("update", {"lat": "19.0", "lon": "east"}, "invalid_value"),
    "locality_display": ("update", {"locality_display": LONG}, "too_long"),
    "admin_region": ("update", {"admin_region": "Elsewhere"}, "unchecked_correction"),
    "country_code": ("update", {"country_code": "GB"}, "country_mismatch"),
    "timezone": ("update", {"timezone": "Mars/Base"}, "invalid_value"),
    "boundary_type_current": ("update", {"boundary_type_current": "mapped"}, "out of date"),
    "boundary_class": ("update", {"boundary_class": "Z"}, "invalid_value"),
    "geofence_radius_m": ("update", {"geofence_radius_m": "1"}, "invalid_value"),
    "crowd_contribution_eligible": ("update", {"crowd_contribution_eligible": "maybe"}, "invalid_value"),
    "description": ("update", {"description": "Synthetic text."}, "missing_source"),
    "description_source_key": (
        "update",
        {"description": "Synthetic text.", "description_source_key": "nobody"},
        "unknown_source",
    ),
    "opening_hours_json": ("update", {"opening_hours_json": "[]"}, "invalid_value"),
    "hours_state": ("update", {"hours_state": "verified"}, "incomplete"),
    "hours_source_key": ("update", {"hours_source_key": "someone-else"}, "invalid_value"),
    "hours_verified_at": ("update", {"hours_verified_at": "2999-01-01"}, "invalid_value"),
    "hours_evidence_ref": ("update", {"hours_evidence_ref": LONG}, "too_long"),
    "photo_url": ("photo", {"photo_url": "http://media.example.test/a.jpg"}, "invalid_url"),
    "photo_thumbnail_url": ("photo", {"photo_thumbnail_url": "http://media.example.test/a.jpg"}, "invalid_url"),
    "photo_width": ("photo", {"photo_width": "0"}, "invalid_value"),
    "photo_height": ("photo", {"photo_height": "tall"}, "invalid_value"),
    "photo_position": ("photo", {"photo_position": "-1"}, "invalid_value"),
    "photo_author": ("photo", {"photo_author": LONG}, "too_long"),
    "photo_license_name": ("photo", {"photo_license_name": "CC BY-NC 4.0"}, "licence_not_reusable"),
    "photo_license_url": ("photo", {"photo_license_url": "http://example.test/l"}, "invalid_url"),
    "photo_attribution_text": ("photo", {"photo_attribution_text": LONG}, "too_long"),
    "photo_source_key": ("photo", {"photo_source_key": "nobody"}, "unknown_source"),
    "photo_source_ref": ("photo", {"photo_source_ref": LONG}, "too_long"),
    "photo_source_page_url": ("photo", {"photo_source_page_url": "http://example.test/p"}, "invalid_url"),
    "duplicate_ids_to_review": ("update", {"duplicate_ids_to_review": str(uuid.UUID(int=1))}, "unknown_related"),
    "parent_destination_id": (
        "update",
        {"parent_destination_id": str(uuid.UUID(int=1)), **REVIEW},
        "unknown_related",
    ),
    "besttime_identity_state": ("update", {"besttime_identity_state": "mapped"}, "provider_owned"),
    "closure_or_season_rule": ("update", {"closure_or_season_rule": LONG}, "too_long"),
    "geo_checked_by": ("update", REVIEW | {"geo_checked_by": "a@b.test"}, "personal_data"),
    "geo_checked_at": ("update", REVIEW | {"geo_checked_at": "yesterday"}, "invalid_value"),
    "content_reviewed_by": ("update", REVIEW | {"content_reviewed_by": "a@b.test"}, "personal_data"),
    "content_reviewed_at": ("update", REVIEW | {"content_reviewed_at": "2999-01-01"}, "invalid_value"),
    "review_note": ("update", {"review_note": LONG}, "too_long"),
}


async def test_every_column_is_interpreted(session) -> None:  # noqa: ANN001
    """One value per column that the importer can only answer correctly if it reads that column."""
    assert set(PROBES) == set(TEMPLATE_COLUMNS)
    ident = await venue(session, "Synthetic Gardens")
    bases = {
        "update": update(ident, "Synthetic Gardens"),
        "photo": update(ident, "Synthetic Gardens", **photo()),
        "new": new_record(),
    }
    for base in bases.values():
        clean = await run(sheet(base))
        assert clean["status"] in ("ok", "no_changes") and not clean["rows"][0]["warnings"], clean
    missed = []
    for column, (kind, cells, expected) in PROBES.items():
        [row] = (await run(sheet(bases[kind] | cells)))["rows"]
        seen = [e["code"] for e in row["errors"]] + row["warnings"]
        if not any(expected in s for s in seen):
            missed.append((column, expected, seen))
    assert not missed
    evidence.record(
        "ROVA_TEMPLATE_RESULT",
        "column_interpretation",
        {"columns": len(TEMPLATE_COLUMNS), "interpreted": len(PROBES) - len(missed), "method": "one probe per column"},
    )


async def test_all_51_existing_identities_resolve_and_the_3_new_rows_are_refused(session) -> None:  # noqa: ANN001
    made = await catalogue(session)
    before = await dump(session)
    result = await run(TEMPLATE.read_bytes())  # a dry run of the unchanged file
    assert result["status"] == "invalid" and result["batch_id"] is None
    assert result["summary"] == {"rows": 54, "create": 0, "change": 51, "unchanged": 0, "error": 3, "warnings": 0}
    rows = {r["import_key"]: r for r in result["rows"]}
    matched = [r for r in template() if rows[r["import_key"]]["destination_id"] == r["destination_id"] != ""]
    assert len(matched) == 51
    for key in NEW_POINTS:
        [error] = rows[key]["errors"]
        assert error["code"] == "missing_value" and all(field in error["message"] for field in APPROVAL), key
    assert await dump(session) == before
    evidence.record(
        "ROVA_TEMPLATE_RESULT",
        "synthetic_identity_check",
        {"checked": 51, "matched": len(matched), "ambiguous": 0, "missing": 0, "new_rows_refused": 3} | made,
    )


async def test_ambiguous_and_missing_identities_are_reported_not_guessed(session) -> None:  # noqa: ANN001
    await catalogue(session)
    rows = [filled(r) for r in template() if r["operation"] == "update_existing"]
    gone, crossed, renamed = rows[0], rows[1], rows[2]
    await f.raw(session, "DELETE FROM destinations WHERE id = :i", i=uuid.UUID(gone["destination_id"]))
    await session.commit()
    crossed["osm_type"], crossed["osm_id"] = rows[3]["osm_type"], rows[3]["osm_id"]  # another record's OSM object
    renamed["expected_catalogue_name"] = "Synthetic Wrong Name"
    got = codes(await run(sheet(*rows)))
    assert {k: v for k, v in got.items() if v} == {
        gone["import_key"]: {"destination_not_found"},
        crossed["import_key"]: {"ambiguous_identity"},
        renamed["import_key"]: {"name_mismatch"},
    }


async def test_proposed_destinations_need_data_and_approval(
    client: httpx.AsyncClient,
    session,  # noqa: ANN001
    tmp_path: Path,
) -> None:
    proposed = [r for r in template() if r["operation"] == "create_new"]
    assert [r["import_key"] for r in proposed] == list(NEW_POINTS)
    # Each approval field on its own is still required.
    for field in APPROVAL:
        rows = [{k: v for k, v in approved(r).items() if k != field} for r in proposed]
        result = await run(sheet(*rows))
        assert result["status"] == "invalid" and result["summary"]["error"] == 3, field
        assert all(any(field in e["message"] for e in r["errors"]) for r in result["rows"]), field
    assert await f.raw(session, "SELECT count(*) FROM destinations") == [(0,)]
    await session.rollback()

    created = await run(sheet(*(approved(r) for r in proposed)), tmp_path / "recovery")
    assert created["status"] == "applied" and created["summary"]["create"] == 3, created
    ids = [r["destination_id"] for r in created["rows"]]
    assert await served(client, ids) == []
    # Approved data alone does not publish: visitor suitability is a separate recorded decision.
    publish = await run(sheet(*(approved(r) | {"publication_status": "published"} for r in proposed)))
    assert publish["status"] == "invalid" and publish["summary"]["error"] == 3
    assert all("visitor_suitability_unreviewed" in r["errors"][0]["message"] for r in publish["rows"])
    evidence.record(
        "ROVA_TEMPLATE_RESULT",
        "new_record_validation",
        {
            "proposed": 3,
            "refused_as_shipped": 3,
            "required_approval_fields_checked": len(APPROVAL),
            "created_inactive_with_synthetic_approval": 3,
            "publish_refused_without_suitability_review": 3,
        },
    )


async def test_drafts_cannot_appear_publicly(
    client: httpx.AsyncClient,
    session,  # noqa: ANN001
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await catalogue(session)
    result = await run(sheet(*drafts()), tmp_path / "recovery")
    assert result["status"] == "applied", result
    ids = [r["destination_id"] for r in result["rows"]]
    assert await f.raw(session, "SELECT status, count(*) FROM destination_publication GROUP BY 1") == [("draft", 54)]
    await session.rollback()
    async with get_sessionmaker()() as s:
        assert (await curation.verify(s, sheet(*drafts())))["status"] == "ok"

    # Filter off (the default): the 3 proposed records are inactive; the 51 existing ones are served as before,
    # with nothing the draft added.
    public = await served(client, ids)
    existing = {r["destination_id"]: r["expected_catalogue_name"] for r in template() if r["destination_id"]}
    assert {p["id"]: p["name"] for p in public} == existing
    assert all(p["description"] is None and p["photos"] == [] for p in public)

    monkeypatch.setattr(get_settings(), "publication_filter_enabled", True)
    assert await served(client, ids) == []
    for lat, lon in ((18.93, 72.83), (19.07, 72.83), (12.97, 77.60)):
        r = await client.get(f"{API}/destinations", params={"lat": lat, "lon": lon, "radius_m": 30_000})
        assert r.status_code == 200 and r.json()["items"] == []
    for name in list(existing.values())[:10]:
        r = await client.get(f"{API}/search", params={"q": name[:80], "type": "destination"})
        assert r.status_code == 200 and r.json()["items"] == [], "a draft appears in search"
    async with get_sessionmaker()() as s:
        assert await publication.eligible_ids(s, [uuid.UUID(i) for i in ids]) == set()
    evidence.record(
        "ROVA_TEMPLATE_RESULT",
        "publication_visibility",
        {
            "drafts": 54,
            "visible_with_filter_on": 0,
            "visible_with_filter_off_existing_catalogue_records": len(public),
            "visible_with_filter_off_proposed_records": 0,
            "draft_content_added_to_existing_records": 0,
        },
    )


async def test_duplicate_review_is_enforced_before_publication(session, tmp_path: Path) -> None:  # noqa: ANN001
    made = await catalogue(session)
    result = await run(sheet(*drafts()), tmp_path / "recovery")
    assert result["status"] == "applied", result
    listed = [r for r in template() if r["duplicate_ids_to_review"]]
    assert await f.raw(session, "SELECT state, count(*) FROM destination_duplicate_reviews GROUP BY 1") == [
        ("pending", len(listed))
    ]
    await session.rollback()

    # The unchanged drafts cannot be published at all.
    as_is = await run(sheet(*(r | {"publication_status": "published"} for r in drafts())))
    assert as_is["status"] == "invalid" and as_is["summary"]["error"] == 54

    # Synthetic reviews of the listed rows: only the duplicate decision is still missing.
    reviewed = await run(sheet(*(filled(r, **REVIEW) for r in listed)), tmp_path / "recovery")
    assert reviewed["status"] == "applied", reviewed
    blocked = 0
    for row in listed:
        ident, other = uuid.UUID(row["destination_id"]), uuid.UUID(row["duplicate_ids_to_review"])
        async with get_sessionmaker()() as s:
            await review.record_review(s, ident, "pilot-editor", suitability="public_visitor", geo_checked=True)
            await s.commit()
        async with get_sessionmaker()() as s:
            with pytest.raises(publication.PublicationError) as refused:
                await publication.set_status(s, ident, publication.PublicationStatus.PUBLISHED, "pilot-editor")
            blocked += "duplicate_review_pending" in {b.code for b in refused.value.blockers}
        async with get_sessionmaker()() as s:
            await review.decide_duplicate(s, ident, other, "distinct", "pilot-editor")
            await s.commit()
        async with get_sessionmaker()() as s:
            try:
                await publication.set_status(s, ident, publication.PublicationStatus.PUBLISHED, "pilot-editor")
                left: set[str] = set()
            except publication.PublicationError as exc:
                left = {b.code for b in exc.blockers}
            assert not {c for c in left if c.startswith(("duplicate_", "marked_"))}, (row["import_key"], left)
            await s.rollback()
    assert blocked == len(listed) == 9
    evidence.record(
        "ROVA_TEMPLATE_RESULT",
        "duplicate_review_enforcement",
        {
            "rows_listing_duplicates": len(listed),
            "pending_pairs_recorded": len(listed),
            "publication_blocked_while_pending": blocked,
            "duplicate_blockers_after_distinct_decision": 0,
            "unchanged_drafts_publishable": 0,
        }
        | made,
    )


async def test_missing_photography_and_descriptions_are_reported_accurately(
    client: httpx.AsyncClient,
    session,  # noqa: ANN001
    tmp_path: Path,
) -> None:
    rows = template()
    photo_columns = [c for c in TEMPLATE_COLUMNS if c.startswith("photo_")]
    without_description = [r for r in rows if not r["description"]]
    without_photo = [r for r in rows if not any(r[c] for c in photo_columns)]
    assert (len(without_description), len(without_photo)) == (54, 54)

    await catalogue(session)
    result = await run(sheet(*drafts()), tmp_path / "recovery")
    assert result["status"] == "applied", result
    assert await f.raw(
        session,
        "SELECT count(*), count(description), (SELECT count(*) FROM destination_photos) FROM destinations "
        "WHERE id IN (SELECT destination_id FROM destination_publication)",
    ) == [(54, 0, 0)]
    await session.rollback()
    public = await served(client, [r["destination_id"] for r in rows if r["destination_id"]])
    assert len(public) == 51 and all(p["primary_photo"] is None and p["description"] is None for p in public)

    # The prepared content (not yet reviewed, not imported here) against the same 54 records.
    with (CONTENT / "wave_a_content.csv").open(newline="", encoding="utf-8") as fh:
        content = list(csv.DictReader(fh))
    with (CONTENT / "photo_manifest.csv").open(newline="", encoding="utf-8") as fh:
        manifest = list(csv.DictReader(fh))
    assert [r["import_key"] for r in content] == [r["import_key"] for r in rows]
    drafted = [r for r in content if r["description"]]
    pending = [r for r in content if "description pending" in r["review_note"]]
    assert len(drafted) + len(pending) == 54 and not [r for r in pending if r["description"]]
    candidates = {r["import_key"] for r in manifest if r["approval_state"] == "candidate"}
    acquire = {r["import_key"] for r in manifest if r["approval_state"] == "pending_acquisition"}
    assert len(candidates) + len(acquire) == 54 and not candidates & acquire
    evidence.record(
        "ROVA_TEMPLATE_RESULT",
        "missing_content",
        {
            "template_rows_without_description": len(without_description),
            "template_rows_without_photo": len(without_photo),
            "prepared_descriptions_unreviewed": len(drafted),
            "prepared_descriptions_pending": len(pending),
            "destinations_with_photo_candidates": len(candidates),
            "destinations_pending_photo_acquisition": len(acquire),
            "photo_candidates": sum(r["approval_state"] == "candidate" for r in manifest),
            "approved_or_hosted_photos": sum(
                r["approval_state"] not in ("candidate", "pending_acquisition") for r in manifest
            ),
        },
    )
