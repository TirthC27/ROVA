"""Lane A (spec 11, 30): orchestration, resume, workers and progress.

Steps: guard -> snapshot -> plan -> identity.build and spatial.build -> per partition (fetch_chunk, identity.load,
spatial.load, pipeline.process_chunk, writers.write_part, checkpoint) -> publish all datasets -> manifest.
A record that cannot be read or processed keeps its row with an `unavailable` outcome and is counted; a failed
partition is recorded and the others continue.

The database is read by this process only; `workers` processes run the (pure, CPU-bound) record processing.
Errors are recorded as stage and exception type: messages may quote record values.
"""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import json
import multiprocessing
import os
import resource
import shutil
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.domains.discovery.venues.global_processing import (
    checkpoint,
    extraction,
    guard,
    identity,
    pipeline,
    precedence,
    reports,
    schema,
    spatial,
    versioning,
    writers,
)
from app.domains.discovery.venues.global_processing.assessment import Confidence, Dimension
from app.domains.discovery.venues.global_processing.records import InputRecord

DEFAULT_OUTPUT_DIRECTORY = Path("/projects/sandbox/.kiro/artifacts/ROVA_GLOBAL_PROCESSED_DATASET")
MANIFEST = "06_REPORTS/PROCESSING_MANIFEST.json"
_BYTES_PER_RECORD = 6_000  # parts plus published files, generous; checked against free disk before a run


@dataclass(frozen=True, kw_only=True)
class RunOptions:
    database_url: str
    output_directory: Path
    run_id: str  # "" derives a stable id from the snapshot and versions
    schema: str = "venue_global"
    countries: tuple[str, ...] | None = None  # None = every country in the catalogue
    chunk_size: int = 5000
    workers: int = 4
    resume: bool = False
    dry_run: bool = False
    limit_ids: tuple[str, ...] | None = None  # sample and incremental runs
    # Incremental runs (spec 35): an earlier full output whose other rows are carried into this one.
    previous_output: Path | None = None
    removed_ids: tuple[str, ...] = ()
    launch_shortlist: Path | None = None  # private CSV (catalogue_id column) summarised in the reports


def fingerprint(record: InputRecord) -> str:
    """Hash of every input value of a record (includes content_hash, boundary hash and editorial state)."""
    data = json.dumps(dataclasses.asdict(record), sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()[:24]


def _unavailable_row(r: InputRecord, reason: str) -> dict:
    """The master row of a record that could not be read or processed: identity kept, nothing claimed."""
    row: dict = dict.fromkeys(schema.MASTER)
    for column in schema.MASTER:
        if column.startswith("original_"):
            value = getattr(r, column.removeprefix("original_"), None)
        else:
            value = getattr(r, column, None)
        kind = schema.MASTER[column]
        if value is None:
            row[column] = [] if kind == "strs" else None
        elif kind == "strs":
            row[column] = [str(v) for v in value]
        elif kind == "json":
            row[column] = json.dumps(value, sort_keys=True, default=str, ensure_ascii=False)
        elif kind == "str":
            row[column] = str(value)
        else:
            row[column] = value
    outcome = precedence.Outcome.NEEDS_REVIEW if r.status == "active" else precedence.Outcome.PRESERVED_INACTIVE
    for d in Dimension:
        row[f"dim_{d}"] = "unavailable"
        row[f"conf_{d}"] = Confidence.INSUFFICIENT.value
    row |= {
        "original_destination_id": str(r.id),
        "original_lat": r.lat,
        "original_lon": r.lon,
        "processing_status": outcome.value,
        "publication_recommendation": "hold_for_review" if r.status == "active" else "keep_inactive",
        "secondary_flags": ["process.unavailable"],
        "assessments": json.dumps([{"rule_id": "process.unavailable", "evidence": reason}]),
        "rule_version": versioning.rule_version(),
    }
    return row


def _add_unavailable(rows: pipeline.Rows, r: InputRecord, reason: str) -> None:
    row = _unavailable_row(r, reason)
    rows["master"].append(row)
    subset = "review" if r.status == "active" else "inactive"
    rows[subset].append(
        {"destination_id": str(r.id), "country_code": r.country_code}
        | {k: row[k] for k in ("processing_status", "proposed_category", "secondary_flags", "rule_version")}
    )


def _process(records, identity_results, spatial_results, unreadable: dict) -> tuple[pipeline.Rows, dict]:
    """Rows of one chunk; a record that makes processing fail is isolated. Returns (rows, id -> reason)."""
    failed = {str(k): v for k, v in unreadable.items()}
    readable = [r for r in records if r.id not in unreadable]
    try:
        rows = pipeline.process_chunk(readable, identity_results, spatial_results)
    except Exception:  # noqa: BLE001 - find the record(s) responsible
        rows = pipeline.process_chunk([], {}, {})
        for r in readable:
            try:
                one = pipeline.process_chunk([r], identity_results, spatial_results)
            except Exception as exc:  # noqa: BLE001
                failed[str(r.id)] = f"process:{type(exc).__name__}"
                _add_unavailable(rows, r, failed[str(r.id)])
            else:
                for name, part in one.items():
                    rows[name] += part
    for r in records:
        if r.id in unreadable:
            _add_unavailable(rows, r, unreadable[r.id])
    rows["master"].sort(key=lambda row: row["original_destination_id"])
    return rows, failed


def process_partition(directory: Path, key: str, records, identity_results, spatial_results, unreadable) -> dict:
    """Worker: process one fetched partition and write its part files. Returns the checkpoint summary."""
    rows, failed = _process(records, identity_results, spatial_results, unreadable)
    rows[writers.FINGERPRINTS] = [
        {
            "destination_id": str(r.id),
            "country_code": r.country_code,
            "fingerprint": fingerprint(r),
            "lat": r.lat,
            "lon": r.lon,
        }
        for r in records
    ]
    master = rows["master"]
    return {
        "records": len(records),
        "rows": {name: writers.write_part(directory, name, key, part) for name, part in rows.items()},
        "outcomes": dict(Counter(row["processing_status"] for row in master)),
        "unavailable_records": sum(any(row[f"dim_{d}"] == "unavailable" for d in Dimension) for row in master),
        "failed_records": failed,
    }


def default_run_id(snapshot_id: str) -> str:
    return f"gvp-{snapshot_id}-{versioning.rule_version()[3:]}-{versioning.code_version()[5:]}"


async def _claim_schema(engine: AsyncEngine, name: str, snapshot_id: str) -> None:
    """The analytical tables are reused on resume, so a schema holds the results of one input and version only."""
    state = (snapshot_id, versioning.spatial_version())
    async with engine.begin() as conn:
        await conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {name}"))
        columns = "snapshot_id text, spatial_version text"
        await conn.execute(text(f"CREATE TABLE IF NOT EXISTS {name}.run_state ({columns})"))
        stored = (await conn.execute(text(f"SELECT * FROM {name}.run_state"))).first()
        if stored is None:
            await conn.execute(text(f"INSERT INTO {name}.run_state VALUES (:s, :v)"), {"s": snapshot_id, "v": state[1]})
        elif tuple(stored) != state:
            raise checkpoint.StaleCheckpoint(
                f"schema {name} holds results of another input or spatial version; use a new schema"
            )


def _free_bytes(directory: Path) -> int:
    probe = directory
    while not probe.exists():
        probe = probe.parent
    return shutil.disk_usage(probe).free


class _Progress:
    """Spec 30 counters: one line per partition and 07_RECOVERY/progress.json."""

    def __init__(self, directory: Path, partitions, cp: checkpoint.Checkpoint, emit: Callable[[str], None]) -> None:
        self.directory, self.partitions, self.cp, self.emit = directory, partitions, cp, emit
        self.started = time.monotonic()
        self.done_now = 0

    def state(self) -> dict:
        countries: dict[str, dict] = {}
        totals: Counter = Counter()
        outcomes: Counter = Counter()
        for p in self.partitions:
            c = countries.setdefault(
                p.country_code,
                {"expected": 0, "processed": 0, "partitions": 0, "completed": 0, "failed": 0, "failed_records": 0},
            )
            c["expected"] += p.size
            c["partitions"] += 1
            if summary := self.cp.completed.get(p.key):
                c["processed"] += summary["records"]
                c["completed"] += 1
                c["failed_records"] += len(summary["failed_records"])
                outcomes.update(summary["outcomes"])
            elif p.key in self.cp.failed:
                c["failed"] += 1
        for c in countries.values():
            totals.update(c)
        elapsed = time.monotonic() - self.started
        rss = sum(resource.getrusage(w).ru_maxrss for w in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
        return {
            "expected": totals["expected"],
            "processed": totals["processed"],
            "remaining": totals["expected"] - totals["processed"],
            "records_per_second": round(self.done_now / elapsed, 1) if elapsed > 0 else None,
            "completed_countries": sorted(k for k, c in countries.items() if c["completed"] == c["partitions"]),
            "completed_partitions": totals["completed"],
            "total_partitions": totals["partitions"],
            "failed_partitions": sorted(self.cp.failed),
            "review_required": outcomes[precedence.Outcome.NEEDS_REVIEW.value],
            "duplicate_candidate_records": outcomes[precedence.Outcome.DUPLICATE_CANDIDATE.value],
            "invalid": outcomes[precedence.Outcome.INVALID.value],
            "outcomes": dict(sorted(outcomes.items())),
            "peak_rss_mb": rss // 1024,
            "disk_free_gb": round(_free_bytes(self.directory) / 1e9, 1),
            "countries": countries,
        }

    def report(self, key: str) -> None:
        state = self.state()
        writers.write_json(self.directory / checkpoint.RECOVERY / "progress.json", state)
        country = key.rsplit("-", 1)[0]
        c = state["countries"][country]
        self.emit(
            f"{key}: {country} {c['processed']}/{c['expected']} | total {state['processed']}/{state['expected']} "
            f"| {state['records_per_second']}/s | failed partitions {len(state['failed_partitions'])} "
            f"| review {state['review_required']} | rss {state['peak_rss_mb']} MB"
        )


async def _run_partitions(engine, options: RunOptions, pending, cp, progress: _Progress) -> None:
    directory = Path(options.output_directory)
    workers = max(1, min(options.workers, os.cpu_count() or 1))
    pool = None
    if workers > 1 and len(pending) > 1:
        pool = ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))
    slots = asyncio.Semaphore(workers if pool else 1)
    loop = asyncio.get_running_loop()

    async def one(p: extraction.Partition) -> None:
        async with slots:
            stage = "fetch"
            try:
                unreadable: dict = {}
                async with engine.connect() as conn:
                    await conn.execute(text("SET TRANSACTION READ ONLY"))
                    records = await extraction.fetch_chunk(conn, p, unreadable)
                    if len(records) != p.size:
                        raise RuntimeError("partition size changed")
                    stage = "identity"
                    identity_results = await identity.load(conn, options.schema, records)
                    stage = "spatial"
                    spatial_results = await spatial.load(conn, options.schema, [r.id for r in records])
                stage = "process"
                args = (directory, p.key, records, identity_results, spatial_results, unreadable)
                if pool:
                    summary = await loop.run_in_executor(pool, process_partition, *args)
                else:
                    summary = process_partition(*args)
                cp.completed[p.key] = summary
                cp.failed.pop(p.key, None)
                progress.done_now += summary["records"]
            except Exception as exc:  # noqa: BLE001 - one partition must not stop the others
                cp.failed[p.key] = {"stage": stage, "error": type(exc).__name__}
                progress.emit(f"{p.key}: FAILED at {stage}: {type(exc).__name__}")
            checkpoint.save(directory, cp)
            progress.report(p.key)

    try:
        await asyncio.gather(*(one(p) for p in pending))
    finally:
        if pool:
            pool.shutdown(cancel_futures=True)


async def _export_global(engine, options: RunOptions, dataset: str) -> None:
    """Write spatial.export_rows as part files in batches, so a large dataset never sits in memory."""
    directory = Path(options.output_directory)
    for old in writers.part_path(directory, dataset, "x").parent.glob("*.parquet"):
        old.unlink()
    batch: list[dict] = []
    n = 0
    async with engine.connect() as conn:
        async for row in spatial.export_rows(conn, options.schema, dataset):
            batch.append(row)
            if len(batch) >= writers.BATCH:
                writers.write_part(directory, dataset, f"batch-{n:06d}", batch)
                batch, n = [], n + 1
    writers.write_part(directory, dataset, f"batch-{n:06d}", batch)


async def _publish(engine, options: RunOptions, partitions, cp, emit) -> tuple[dict, dict]:
    """Publish every dataset from completed parts: (files, failures)."""
    directory = Path(options.output_directory)
    previous = options.previous_output
    keys = [p.key for p in partitions if p.key in cp.completed]
    replaced = {i for p in partitions if p.key in cp.completed for i in (p.ids or ())} | set(options.removed_ids)
    files: dict = {}
    failures: dict = {}
    for name in [*schema.DATASETS, writers.FINGERPRINTS]:
        try:
            kwargs: dict = {"partition_keys": keys}
            if name in schema.GLOBAL_DATASETS:
                await _export_global(engine, options, name)
                kwargs = {}
            elif previous:
                kwargs |= {"previous": writers.final_path(previous, name), "exclude_ids": replaced}
            path, rows, sha = writers.publish(directory, name, **kwargs)
            files[name] = {"path": path.relative_to(directory).as_posix(), "rows": rows, "sha256": sha}
        except Exception as exc:  # noqa: BLE001
            failures[name] = type(exc).__name__
            writers.final_path(directory, name).unlink(missing_ok=True)  # never leave an older file in its place
            emit(f"publish {name}: FAILED: {type(exc).__name__}")
    return files, failures


def _write_recovery_notes(options: RunOptions, cp: checkpoint.Checkpoint) -> None:
    recovery = Path(options.output_directory) / checkpoint.RECOVERY
    writers.write_json(
        recovery / "versions_and_checksums.json",
        {
            "snapshot_id": cp.snapshot_id,
            "input_checksums": cp.input_checksums,
            "rule_version": cp.rule_version,
            "code_version": cp.code_version,
        },
    )
    rules = [*(versioning.PACKAGE / "config").glob("*.yaml"), versioning.VENUE_RULES]
    for source in rules:
        writers.write_text(recovery / "rules" / source.name, source.read_text(encoding="utf-8"))
    scope = " ".join(f"--country {c}" for c in options.countries) if options.countries else "--all"
    writers.write_text(
        recovery / "RESUME.md",
        "Run from backend/ with ROVA_DATABASE_URL set to the same disposable database:\n\n"
        f"    python scripts/venue_global_process.py {scope} --resume --run-id {cp.run_id} "
        f"--chunk-size {options.chunk_size} --schema {options.schema} "
        f"--output-directory {options.output_directory}\n\n"
        "Resume refuses a changed input, rule, code or chunk size.\n",
    )


async def run(options: RunOptions, progress: Callable[[str], None] = print, publish_only: bool = False) -> dict:
    """Returns the manifest (also written to 06_REPORTS/PROCESSING_MANIFEST.json). `complete` is false unless
    every expected record has exactly one master row."""
    guard.require_disposable(options.database_url)
    guard.check_schema(options.schema)
    directory = Path(options.output_directory)
    started_at = datetime.now(UTC).isoformat()
    engine = create_async_engine(options.database_url, pool_pre_ping=True)
    try:
        async with engine.connect() as conn:
            progress("snapshot: checksumming the catalogue")
            snap = await extraction.snapshot(conn)
            countries = options.countries
            if countries and (unknown := sorted(set(countries) - set(snap.by_country))):
                raise ValueError(f"countries not in the catalogue: {unknown}")
            partitions = await extraction.plan_partitions(conn, countries, options.chunk_size, options.limit_ids)
        expected = sum(p.size for p in partitions)
        run_id = options.run_id or default_run_id(snap.snapshot_id)
        restriction = None
        if options.limit_ids is not None:
            restriction = hashlib.sha256("\n".join(sorted(options.limit_ids)).encode()).hexdigest()[:16]
        cp = checkpoint.Checkpoint(
            run_id=run_id,
            snapshot_id=snap.snapshot_id,
            input_checksums=snap.checksums,
            code_version=versioning.code_version(),
            rule_version=versioning.rule_version(),
            chunk_size=options.chunk_size,
            restriction=restriction,
            output_location=str(directory),
        )
        plan = {
            "run_id": run_id,
            "snapshot_id": snap.snapshot_id,
            "input_checksums": snap.checksums,
            "rule_version": cp.rule_version,
            "code_version": cp.code_version,
            "chunk_size": options.chunk_size,
            "countries": list(countries) if countries else None,
            "restriction": restriction,
            "catalogue_records": snap.total,
            "catalogue_records_by_country": snap.by_country,
            "expected_records": expected,
            "partitions": len(partitions),
        }
        if options.dry_run:
            return plan | {"dry_run": True, "complete": False}

        if options.previous_output:
            before = json.loads((Path(options.previous_output) / MANIFEST).read_text(encoding="utf-8"))
            if Path(options.previous_output).resolve() == directory.resolve():
                raise ValueError("an incremental run needs a new output directory")
            if (before["rule_version"], before["code_version"]) != (cp.rule_version, cp.code_version):
                raise checkpoint.StaleCheckpoint("rules or code changed since the previous output: run everything")
        if options.resume:
            cp = checkpoint.resume(directory, cp)
        pending = [p for p in partitions if p.key not in cp.completed]
        needed = sum(p.size for p in pending) * _BYTES_PER_RECORD
        if _free_bytes(directory) < needed:
            raise RuntimeError(f"not enough disk space: about {needed // 10**6} MB needed")
        if publish_only:
            pending = []
        await _claim_schema(engine, options.schema, snap.snapshot_id)
        (directory / MANIFEST).unlink(missing_ok=True)  # no manifest while outputs are being rewritten
        checkpoint.save(directory, cp)
        _write_recovery_notes(options, cp)

        stats: dict = {}
        if not publish_only:
            async with engine.begin() as conn:
                progress("identity: catalogue-wide checks")
                stats["identity"] = await identity.build(conn, options.schema)
            # An incremental run assesses everything spatially: neighbours can be anywhere.
            scope = None if options.previous_output else countries
            if scope is None and options.limit_ids is not None and not options.previous_output:
                scope = tuple(sorted({p.country_code for p in partitions}))
            if scope is not None and set(scope) >= set(snap.by_country):
                scope = None  # every country: the same spatial tables as a full run
            progress("spatial: catalogue-wide checks")
            stats["spatial"] = await spatial.build(engine, options.schema, scope, progress)

        tracker = _Progress(directory, partitions, cp, progress)
        await _run_partitions(engine, options, pending, cp, tracker)
        files, publish_failures = await _publish(engine, options, partitions, cp, progress)

        expected_rows = expected
        if options.previous_output:
            expected_rows = snap.total
        outcomes: Counter = Counter()
        for summary in cp.completed.values():
            outcomes.update(summary["outcomes"])
        failed_records = {k: v for s in cp.completed.values() for k, v in s["failed_records"].items()}
        master_rows = files.get("master", {}).get("rows", 0)
        state = tracker.state()
        manifest = plan | {
            "expected_records": expected_rows,
            "master_rows": master_rows,
            "processed_records": state["processed"],
            "countries_processed": state["countries"],
            "outcomes_of_processed_records": dict(sorted(outcomes.items())),
            "unavailable_records": sum(s["unavailable_records"] for s in cp.completed.values()),
            "failed_records": failed_records,
            "failed_partitions": cp.failed,
            "failed_datasets": publish_failures,
            "files": files,
            "build_statistics": stats,
            "incremental": bool(options.previous_output),
            "peak_rss_mb": state["peak_rss_mb"],
            "started_at": started_at,
            "finished_at": datetime.now(UTC).isoformat(),
            "complete": master_rows == expected_rows and not cp.failed and not publish_failures,
        }
        writers.write_json(directory / MANIFEST, manifest)
        if "master" in files:
            reports.write(directory, manifest, options.launch_shortlist)
        if not manifest["complete"]:
            progress(f"INCOMPLETE: {master_rows}/{expected_rows} rows; see 07_RECOVERY/RESUME.md")
        return manifest
    finally:
        await engine.dispose()


async def export(options: RunOptions, progress: Callable[[str], None] = print) -> dict:
    """Republish datasets and manifest from the completed parts without processing (--export)."""
    return await run(dataclasses.replace(options, resume=True), progress, publish_only=True)
