"""Lane A: extraction, identity, writers, checkpoint resume, determinism, verification and incremental runs, on
synthetic rows in the test database. Lane C's spatial stage is replaced by a stub so these tests stand alone."""

from __future__ import annotations

import json
import uuid

import pyarrow.parquet as pq
import pytest
from sqlalchemy import text

from app.core.db import get_sessionmaker
from app.domains.discovery.venues.global_processing import (
    checkpoint,
    identity,
    incremental,
    pipeline,
    runner,
    schema,
    spatial,
    verify,
    writers,
)
from app.domains.discovery.venues.global_processing.results import SpatialResult
from tests.conftest import TEST_DB
from tests.global_processing.factory import make_record

SCHEMA = "lane_a_scratch"


@pytest.fixture(autouse=True)
def stub_spatial(monkeypatch):
    async def build(engine, schema_name, countries=None, progress=print):
        return {}

    async def load(conn, schema_name, ids):
        return {i: SpatialResult() for i in ids}

    async def export_rows(conn, schema_name, dataset):
        return
        yield

    monkeypatch.setattr(spatial, "build", build)
    monkeypatch.setattr(spatial, "load", load)
    monkeypatch.setattr(spatial, "export_rows", export_rows)


async def _drop_state() -> None:
    async with get_sessionmaker()() as s:
        await s.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        await s.execute(text(f"DROP TABLE IF EXISTS {SCHEMA}.run_state, {SCHEMA}.identity_conflicts"))
        await s.commit()


@pytest.fixture
async def catalogue():
    """Seven invented destinations in two countries, about 20 km apart."""
    await _drop_state()
    source = uuid.uuid4()
    ids = [uuid.UUID(int=n) for n in range(1, 8)]
    async with get_sessionmaker()() as s:
        await s.execute(
            text(
                "INSERT INTO data_sources (id, key, name, kind, license_name, attribution_text) "
                "VALUES (:id, 'osm-destinations', 'Synthetic', 'destinations', 'x', 'x')"
            ),
            {"id": source},
        )
        for n, rid in enumerate(ids, 1):
            await s.execute(
                text(
                    "INSERT INTO destinations (id, name, category, location, country_code, source_id, source_ref, "
                    "osm_type, osm_id, status, inactive_reason) VALUES (:id, :name, 'park', "
                    "ST_SetSRID(ST_MakePoint(:lon, 10.0), 4326), :cc, :source, :ref, 'node', :n, :status, :reason)"
                ),
                {
                    "id": rid,
                    "name": f"Invented Garden {n}",
                    "lon": 20.0 + n * 0.2,
                    "cc": "AE" if n <= 5 else "SG",
                    "source": source,
                    "ref": f"node/{n}",
                    "n": n,
                    "status": "inactive" if n == 5 else "active",
                    "reason": "source_removed" if n == 5 else None,
                },
            )
            await s.execute(
                text("INSERT INTO destination_osm_refs VALUES ('node', :n, :id, 'primary')"), {"n": n, "id": rid}
            )
        # way/99 is claimed by destination 2 (merged ref) and destination 3 (source_ref).
        await s.execute(text("INSERT INTO destination_osm_refs VALUES ('way', 99, :id, 'merged')"), {"id": ids[1]})
        await s.execute(text("UPDATE destinations SET source_ref = 'way/99' WHERE id = :id"), {"id": ids[2]})
        await s.commit()
    yield [str(i) for i in ids]
    await _drop_state()


def options(tmp_path, name="out", **overrides) -> runner.RunOptions:
    values = dict(
        database_url=TEST_DB, output_directory=tmp_path / name, run_id="", schema=SCHEMA, chunk_size=2, workers=1
    )
    return runner.RunOptions(**(values | overrides))


def master(directory) -> dict[str, dict]:
    rows = pq.read_table(writers.final_path(directory, "master")).to_pylist()
    assert len(rows) == len({r["original_destination_id"] for r in rows})
    return {r["original_destination_id"]: r for r in rows}


def quiet(_: str) -> None:
    pass


async def test_full_run_outputs_identity_and_verification(catalogue, tmp_path):
    manifest = await runner.run(options(tmp_path), quiet)
    out = tmp_path / "out"
    assert manifest["complete"] and manifest["master_rows"] == manifest["expected_records"] == 7
    assert manifest["partitions"] == 4  # AE 2+2+1, SG 2
    assert set(schema.DATASETS) <= set(manifest["files"])
    rows = master(out)
    assert set(rows) == set(catalogue)
    assert rows[catalogue[4]]["processing_status"] == "PRESERVED_INACTIVE"
    assert rows[catalogue[0]]["original_name"] == "Invented Garden 1" and rows[catalogue[0]]["original_lat"] == 10.0
    for claimant in (catalogue[1], catalogue[2]):  # way/99 is claimed through a merged ref and a source_ref
        assert rows[claimant]["dim_identity_integrity"] == "conflicting_source_claim"
    assert rows[catalogue[0]]["dim_identity_integrity"] == "consistent"
    assert pq.ParquetFile(writers.final_path(out, "master")).metadata.row_group(0).column(0).compression == "ZSTD"
    saved = json.loads(checkpoint.path(out).read_text())
    for field in ("snapshot_id", "input_checksums", "code_version", "rule_version", "completed", "failed"):
        assert field in saved
    assert saved["output_location"] == str(out) and saved["record_counts"]["master"] == 7

    checks = await verify.verify(TEST_DB, out)
    assert not {k: v for k, v in checks.items() if not v["passed"]}


async def test_resume_processes_only_what_failed(catalogue, tmp_path, monkeypatch):
    real = identity.load
    calls: list[int] = []

    async def failing(conn, schema_name, records):
        if any(str(r.id) == catalogue[2] for r in records):
            raise OSError("boom")
        return await real(conn, schema_name, records)

    monkeypatch.setattr(identity, "load", failing)
    first = await runner.run(options(tmp_path), quiet)
    assert not first["complete"] and first["master_rows"] == 5
    assert first["failed_partitions"] == {"AE-00001": {"stage": "identity", "error": "OSError"}}

    async def counting(conn, schema_name, records):
        calls.append(len(records))
        return await real(conn, schema_name, records)

    monkeypatch.setattr(identity, "load", counting)
    second = await runner.run(options(tmp_path, resume=True), quiet)
    assert second["complete"] and second["master_rows"] == 7 and calls == [2]
    assert second["run_id"] == first["run_id"]

    await runner.run(options(tmp_path, "uninterrupted", workers=2), quiet)
    checks = await verify.verify(TEST_DB, tmp_path / "out", compare_to=tmp_path / "uninterrupted")
    assert checks["repeated_execution_is_deterministic"]["passed"]


async def test_resume_refuses_changed_input_or_chunk_size(catalogue, tmp_path):
    await runner.run(options(tmp_path), quiet)
    with pytest.raises(checkpoint.StaleCheckpoint, match="chunk_size"):
        await runner.run(options(tmp_path, resume=True, chunk_size=3), quiet)
    async with get_sessionmaker()() as s:
        await s.execute(text("UPDATE destinations SET name = 'Renamed' WHERE id = :id"), {"id": catalogue[0]})
        await s.commit()
    with pytest.raises(checkpoint.StaleCheckpoint, match="snapshot_id"):
        await runner.run(options(tmp_path, resume=True), quiet)
    with pytest.raises(checkpoint.StaleCheckpoint, match="schema"):
        await runner.run(options(tmp_path, "new"), quiet)


async def test_a_failing_record_keeps_its_row(catalogue, tmp_path, monkeypatch):
    real = pipeline.process_chunk

    def failing(records, identity_results, spatial_results):
        if any(str(r.id) == catalogue[3] for r in records):
            raise ValueError("boom")
        return real(records, identity_results, spatial_results)

    monkeypatch.setattr(pipeline, "process_chunk", failing)
    manifest = await runner.run(options(tmp_path), quiet)
    assert manifest["complete"] and manifest["failed_records"] == {catalogue[3]: "process:ValueError"}
    row = master(tmp_path / "out")[catalogue[3]]
    assert row["dim_name_quality"] == "unavailable" and row["processing_status"] == "NEEDS_REVIEW"


async def test_dry_run_writes_nothing_and_countries_filter(catalogue, tmp_path):
    plan = await runner.run(options(tmp_path, dry_run=True), quiet)
    assert plan["expected_records"] == 7 and not (tmp_path / "out").exists()
    manifest = await runner.run(options(tmp_path, countries=("SG",)), quiet)
    assert manifest["complete"] and set(master(tmp_path / "out")) == set(catalogue[5:])
    with pytest.raises(ValueError, match="not in the catalogue"):
        await runner.run(options(tmp_path, countries=("ZZ",)), quiet)


async def test_incremental_reprocesses_changes_and_neighbours(catalogue, tmp_path):
    await runner.run(options(tmp_path), quiet)
    assert (await incremental.plan(TEST_DB, tmp_path / "out")).ids == ()
    async with get_sessionmaker()() as s:
        await s.execute(text("UPDATE destinations SET name = 'Renamed' WHERE id = :id"), {"id": catalogue[0]})
        # Move 7 next to 4: 4 is unchanged but its neighbourhood is not.
        await s.execute(
            text("UPDATE destinations SET location = ST_SetSRID(ST_MakePoint(20.8001, 10.0), 4326) WHERE id = :id"),
            {"id": catalogue[6]},
        )
        await s.execute(text("DELETE FROM destinations WHERE id = :id"), {"id": catalogue[5]})
        await s.commit()
    plan = await incremental.plan(TEST_DB, tmp_path / "out")
    assert plan.full_run_reason is None and set(plan.changed) == {catalogue[0], catalogue[6]}
    assert plan.removed == (catalogue[5],) and catalogue[3] in plan.dependent and catalogue[4] not in plan.dependent

    await _drop_state()
    manifest = await incremental.update(options(tmp_path, "next"), tmp_path / "out", quiet)
    assert manifest["complete"] and manifest["master_rows"] == 6
    rows = master(tmp_path / "next")
    assert rows[catalogue[0]]["original_name"] == "Renamed" and catalogue[5] not in rows
    checks = await verify.verify(TEST_DB, tmp_path / "next")
    assert not {k: v for k, v in checks.items() if not v["passed"]}


def test_identity_findings_for_one_record():
    inconsistent = identity.assess(make_record(3, source_ref="node/9", place_id=None)).assessments
    assert [a.value for a in inconsistent] == ["inconsistent_source_reference", "missing_place_reference"]
    several = make_record(4, osm_refs=("node/4:primary", "way/8:merged"), place_id=uuid.uuid4())
    assert [(a.value, a.action) for a in identity.assess(several).assessments] == [("consistent_multiple_refs", "none")]


def test_writer_rejects_rows_outside_the_schema(tmp_path):
    with pytest.raises(ValueError, match="schema"):
        writers.write_part(tmp_path, "content", "AE-00000", [{"destination_id": "x"}])
    assert not writers.part_path(tmp_path, "content", "AE-00000").exists()
