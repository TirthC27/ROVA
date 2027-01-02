"""T06: the draft wave A content (`content/regional_launch/`) and the photograph support it relies on.

The two committed files hold public shortlisted destinations only. Nothing in them is reviewed or published.
Import tests use synthetic records and synthetic photo URLs."""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

import httpx
import pytest

from app.domains.discovery.venues import curation
from app.domains.discovery.venues.curation_contract import TEMPLATE_COLUMNS
from tests.test_curation_import import HOST, codes, photo, run, sheet, update, venue

CONTENT = Path(__file__).resolve().parents[1] / "content/regional_launch"
KEYS = [f"RB-{n:03d}" for n in range(1, 55)]
REVIEW_CELLS = ("content_reviewed_by", "content_reviewed_at", "geo_checked_by", "geo_checked_at", "hours_verified_at")
REUSABLE = re.compile(r"CC0|Public domain|CC BY(-SA)? \d\.\d")
PHOTO_CELLS = (
    "photo_source_key",
    "photo_source_ref",
    "photo_source_page_url",
    "photo_author",
    "photo_license_name",
    "photo_license_url",
    "photo_attribution_text",
    "photo_width",
    "photo_height",
)


def read(name: str) -> list[dict[str, str]]:
    with (CONTENT / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_content_file_is_an_unreviewed_draft_of_the_54_shortlisted_records() -> None:
    rows = read("wave_a_content.csv")
    assert tuple(rows[0]) == TEMPLATE_COLUMNS and [r["import_key"] for r in rows] == KEYS
    assert sum(r["operation"] == "create_new" for r in rows) == 3
    for r in rows:
        assert r["publication_status"] == "draft" and r["hours_state"] == "unknown", r["import_key"]
        filled = [c for c in (*REVIEW_CELLS, "opening_hours_json", "hours_source_key") if r[c]]
        assert not filled and not [c for c in TEMPLATE_COLUMNS if c.startswith("photo_") and r[c]], r["import_key"]
    assert len({r["destination_id"] for r in rows if r["destination_id"]}) == 51


def test_descriptions_are_short_sourced_and_make_no_price_hours_or_crowd_claim() -> None:
    banned = re.compile(
        r"₹|\b(rupees?|free|entry|crowd\w*|quiet|busy|rated)\b|\bopen(s)? (daily|from|at|until)\b", re.IGNORECASE
    )
    for r in read("wave_a_content.csv"):
        text, note = r["description"], r["review_note"]
        if not text:
            assert "description pending" in note and not r["description_source_key"], r["import_key"]
            continue
        assert r["description_source_key"] == "rova-editorial" and "description facts: https://" in note
        assert 1 <= len(re.findall(r"[a-z0-9)]\.(?: |$)", text)) <= 3 and not banned.search(text), r["import_key"]


def test_content_file_passes_the_importer_validation_except_for_the_missing_approvals() -> None:
    rows = curation.parse((CONTENT / "wave_a_content.csv").read_bytes())
    for row in rows:
        if row.cells["operation"] == "create_new":
            assert [e["code"] for e in row.errors] == ["missing_value"], row.import_key
            assert "content_reviewed_by" in row.errors[0]["message"]
        else:
            assert not row.errors, (row.import_key, row.errors)


def test_photo_manifest_holds_licensed_candidates_or_marks_the_record_pending() -> None:
    names = {r["import_key"]: r["destination_id"] for r in read("wave_a_content.csv")}
    by_key: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in read("photo_manifest.csv"):
        assert r["destination_id"] == names[r["import_key"]]
        by_key[r["import_key"]].append(r)
    assert sorted(by_key) == KEYS
    refs = [r["photo_source_ref"] for rows in by_key.values() for r in rows if r["photo_source_ref"]]
    assert len(refs) == len(set(refs))
    for key, rows in by_key.items():
        if rows[0]["approval_state"] == "pending_acquisition":
            assert len(rows) == 1 and rows[0]["note"] and not any(rows[0][c] for c in PHOTO_CELLS), key
            continue
        assert [r["candidate_rank"] for r in rows] == [str(n) for n in range(1, len(rows) + 1)], key
        for r in rows:
            assert r["approval_state"] == "candidate" and r["commercial_reuse"] == "yes", key
            assert r["photo_source_key"] == "wikimedia-commons"
            assert r["photo_source_page_url"].startswith("https://commons.wikimedia.org/wiki/File:")
            assert r["photo_author"] and r["photo_attribution_text"] and r["modification_restrictions"], key
            assert REUSABLE.fullmatch(r["photo_license_name"]), key
            assert not curation.UNUSABLE_LICENCE.search(r["photo_license_name"])
            if r["photo_license_name"].startswith("CC BY"):
                assert r["photo_license_url"].startswith("https://creativecommons.org/licenses/by"), key
            assert int(r["photo_width"]) > 0 and int(r["photo_height"]) > 0
            assert date.fromisoformat(r["licence_checked_at"]) <= date.today()
    # File pages only: no direct image address that could be hotlinked.
    assert "upload.wikimedia.org" not in (CONTENT / "photo_manifest.csv").read_text()


async def test_manifest_rows_import_as_ordered_photos_credited_to_commons(
    client: httpx.AsyncClient,
    session,  # noqa: ANN001
    tmp_path: Path,
) -> None:
    """The manifest uses template column names: once a file is hosted, a candidate becomes an add_photo row."""
    ident = await venue(session, "Synthetic Gardens")
    first, second = [r for r in read("photo_manifest.csv") if r["import_key"] == "RB-001"][:2]
    rows = []
    for position, candidate in ((1, second), (0, first)):
        cells = {c: candidate[c] for c in PHOTO_CELLS if candidate[c]}
        cells |= {"photo_url": f"https://{HOST}/{position}.jpg", "photo_position": str(position)}
        rows.append({"import_key": f"SYN-P{position}", "operation": "add_photo", "destination_id": str(ident), **cells})
    result = await run(sheet(*rows), tmp_path / "r")
    assert result["status"] == "applied", result
    body = (await client.get(f"/api/v1/destinations/{ident}")).json()
    assert [p["url"] for p in body["photos"]] == [f"https://{HOST}/0.jpg", f"https://{HOST}/1.jpg"]
    primary = body["primary_photo"]
    assert primary == body["photos"][0] and (primary["width"], primary["height"]) == (
        int(first["photo_width"]),
        int(first["photo_height"]),
    )
    assert primary["author"] == first["photo_author"]
    assert primary["attribution"]["source_name"] == "Wikimedia Commons"
    assert primary["attribution"]["license_url"] == first["photo_license_url"]
    assert primary["attribution"]["source_url"] == first["photo_source_page_url"]


@pytest.mark.parametrize(
    "licence", ["CC BY-NC 4.0", "CC BY-ND 4.0", "CC BY-NC-SA 3.0", "All rights reserved", "Non-commercial use only"]
)
async def test_a_licence_without_commercial_reuse_or_modification_is_refused(session, licence: str) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens")
    result = await run(sheet(update(ident, "Synthetic Gardens", **photo(photo_license_name=licence))))
    assert "licence_not_reusable" in codes(result)["SYN-1"]


async def test_a_new_photo_needs_the_evidence_its_licence_and_source_require(session) -> None:  # noqa: ANN001
    ident = await venue(session, "Synthetic Gardens")
    for cells, missing in (
        (photo(photo_license_url=""), "photo_license_url"),
        (photo(photo_source_key="wikimedia-commons"), "photo_source_page_url"),
    ):
        result = await run(sheet(update(ident, "Synthetic Gardens", **cells)))
        error = result["rows"][0]["errors"][0]
        assert error["code"] == "missing_licence_data" and missing in error["message"]
    result = await run(sheet(update(ident, "Synthetic Gardens", **photo(photo_height=""))))
    assert "incomplete" in codes(result)["SYN-1"]
