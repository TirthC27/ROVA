"""The single command end to end with every stage real, on an invented catalogue: identity, semantics, spatial,
precedence, datasets, reports, verification and quality validation."""

from __future__ import annotations

import json
import math
import subprocess
import sys
import uuid
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from sqlalchemy import text

from app.core.db import get_sessionmaker
from app.domains.discovery.venues.global_processing import pipeline, validate, writers
from tests.conftest import TEST_DB
from tests.global_processing.factory import make_record

SCHEMA = "lead_integration"
BACKEND = Path(__file__).resolve().parents[2]
LAT, LON = 10.0, 60.0  # no real place

# n, name, category, metres east, extra
CATALOGUE = [
    (1, "Quillon Sands Beach", "beach", 0, {}),
    (2, "Quillon Sands Beach", "beach", 40, {}),
    (3, "Orchid Galleria", "shopping_mall", 3000, {"box": 100}),
    (4, "Saffron Table", "cultural_attraction", 3020, {}),
    (5, "Closed Pavilion", "park", 5000, {"status": "inactive", "reason": "source_removed"}),
    (6, "Meridian Lodge", "historic_site", 7000, {"manual": "private_residence"}),
    (7, "Null Island Marker", "monument", None, {}),
    (8, "Harbour Museum", "museum", 9000, {"mapped_venue": "synthetic-venue-1", "editorial": ["name"]}),
    (9, "लालटेन मंदिर", "religious_site", 11_000, {}),
    (10, "Unnamed", "park", 13_000, {}),
]


def _lon(east_m: float) -> float:
    return LON + east_m / (111_320 * math.cos(math.radians(LAT)))


async def _drop() -> None:
    async with get_sessionmaker()() as s:
        await s.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE"))
        await s.commit()


@pytest.fixture
async def catalogue():
    await _drop()
    source = uuid.uuid4()
    async with get_sessionmaker()() as s:
        await s.execute(
            text(
                "INSERT INTO data_sources (id, key, name, kind, license_name, attribution_text) "
                "VALUES (:id, 'osm-destinations', 'Synthetic', 'destinations', 'x', 'x')"
            ),
            {"id": source},
        )
        for n, name, category, east, extra in CATALOGUE:
            rid = uuid.UUID(int=n)
            box = None
            if half := extra.get("box"):
                w, e = _lon(east - half), _lon(east + half)
                box = f"MULTIPOLYGON((({w} 9.999,{e} 9.999,{e} 10.001,{w} 10.001,{w} 9.999)))"
            await s.execute(
                text(
                    "INSERT INTO destinations (id, name, category, location, boundary, boundary_type, "
                    "boundary_confidence, boundary_area_m2, country_code, source_id, source_ref, osm_type, osm_id, "
                    "status, inactive_reason, editorial_fields) VALUES (:id, :name, :category, "
                    "ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), ST_GeogFromText(CAST(:b AS text)), :bt, :bc, "
                    "ST_Area(ST_GeogFromText(CAST(:b AS text))), 'SG', :s, :ref, 'node', :n, :status, :reason, "
                    "CAST(:editorial AS text[]))"
                ),
                {
                    "id": rid,
                    "name": name,
                    "category": category,
                    "lon": 0.0 if east is None else _lon(east),
                    "lat": 0.0 if east is None else LAT,
                    "b": box,
                    "bt": "mapped" if box else "none",
                    "bc": "high" if box else None,
                    "s": source,
                    "ref": f"node/{n}",
                    "n": n,
                    "status": extra.get("status", "active"),
                    "reason": extra.get("reason"),
                    "editorial": extra.get("editorial", []),
                },
            )
            if manual := extra.get("manual"):
                await s.execute(
                    text(
                        "INSERT INTO destination_publication (destination_id, status, visitor_suitability) "
                        "VALUES (:id, 'draft', :v)"
                    ),
                    {"id": rid, "v": manual},
                )
            if venue := extra.get("mapped_venue"):
                await s.execute(text("INSERT INTO besttime_venues (venue_id) VALUES (:v)"), {"v": venue})
                await s.execute(
                    text(
                        "INSERT INTO besttime_venue_mappings (destination_id, besttime_venue_id, state) "
                        "VALUES (:id, :v, 'matched')"
                    ),
                    {"id": rid, "v": venue},
                )
        await s.commit()
    yield
    await _drop()


def command(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(  # noqa: S603 - our own script and arguments
        [sys.executable, "scripts/venue_global_process.py", *args],
        cwd=BACKEND,
        env={"ROVA_DATABASE_URL": TEST_DB, "PATH": "/usr/bin:/bin", "PYTHONPATH": str(BACKEND)},
        capture_output=True,
        text=True,
        timeout=300,
    )


async def test_single_command_end_to_end(catalogue, tmp_path):
    out = tmp_path / "out"
    shortlist = tmp_path / "shortlist.csv"
    shortlist.write_text(f"shortlist_id,catalogue_id\nX-1,{uuid.UUID(int=8)}\nX-2,\n")
    args = ("--all", "--output-directory", str(out), "--schema", SCHEMA, "--workers", "2", "--chunk-size", "4")
    done = command(*args, "--launch-shortlist", str(shortlist))
    assert done.returncode == 0, done.stdout + done.stderr

    rows = {
        uuid.UUID(r["original_destination_id"]).int: r
        for r in pq.read_table(writers.final_path(out, "master")).to_pylist()
    }
    status = {n: r["processing_status"] for n, r in rows.items()}
    assert status[1] == status[2] == "DUPLICATE_CANDIDATE"
    assert status[3] == "ELIGIBLE" and status[4] != "DUPLICATE_CANDIDATE"
    assert rows[4]["parent_candidate_id"] == str(uuid.UUID(int=3))  # inside the mall, not a duplicate of it
    assert status[5] == "PRESERVED_INACTIVE"
    assert status[6] == "RESTRICTED"
    assert status[7] == "INVALID"
    assert rows[8]["provider_venue_id"] == "synthetic-venue-1" and rows[8]["editorial_fields"] == ["name"]
    assert rows[9]["original_name"] == "लालटेन मंदिर" and rows[9]["normalised_name"]
    assert rows[9]["crowd_readiness"] == "first_party_signal_restricted"
    assert status[10] == "INVALID"

    summary = (out / "06_REPORTS/GLOBAL_PROCESSING_SUMMARY.md").read_text(encoding="utf-8")
    assert "1 found in this run" in summary and "Harbour" not in summary

    checked = command("--validate", "--output-directory", str(out))
    results = json.loads((out / "06_REPORTS/QUALITY_VALIDATION_RESULTS.json").read_text())
    assert checked.returncode == 0 and results["passed"], results
    assert results["sample_records"] and results["assertion_violations"] == {}


def test_a_name_made_of_stopwords_keeps_a_matching_key():
    assert pipeline.process_chunk([make_record(name="The")], {}, {})["master"][0]["normalised_name"] == "the"


def test_validation_catches_overrides_and_destructive_names():
    row = dict.fromkeys(validate._COLUMNS) | {
        "original_status": "inactive",
        "processing_status": "ELIGIBLE",
        "original_visitor_suitability": "private_residence",
        "original_name": "Abc",
        "normalised_name": "abc",
        "proposed_display_name": "Abcd",
    }
    assert set(validate._violations(row)) == {
        "inactive_reactivated",
        "manual_decision_overridden",
        "display_name_adds_characters",
    }
