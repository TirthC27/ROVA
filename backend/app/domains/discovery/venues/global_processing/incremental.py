"""Lane A (spec 35): which destinations need reprocessing since an earlier run (content hash, source version,
editorial changes, rule version), including the spatial neighbours of changed records. Nothing is scheduled.

    python -m app.domains.discovery.venues.global_processing.incremental PREVIOUS_OUTPUT NEW_OUTPUT [--schema NAME]

Works against ROVA_DATABASE_URL. It plans from the input fingerprints of the earlier run and processes only the
affected records into NEW_OUTPUT, carrying every other row over. `--schema` must not hold results of another input.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.domains.discovery.venues.duplicates import NEIGHBOUR_RADIUS_M, REVIEW_RADIUS_M
from app.domains.discovery.venues.global_processing import extraction, guard, runner, versioning, writers


@dataclass(frozen=True)
class Plan:
    full_run_reason: str | None  # set when everything must be reprocessed
    changed: tuple[str, ...] = ()
    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    dependent: tuple[str, ...] = ()  # unchanged records whose neighbourhood or relationships changed

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(sorted({*self.changed, *self.added, *self.dependent}))


async def _current_fingerprints(conn) -> dict[str, str]:
    out: dict[str, str] = {}
    for partition in await extraction.plan_partitions(conn, None, 5000):
        errors: dict = {}
        for r in await extraction.fetch_chunk(conn, partition, errors):
            out[str(r.id)] = runner.fingerprint(r)
    return out


def _related(previous: Path, ids: set[str]) -> set[str]:
    """Earlier duplicate and parent-child partners of `ids`."""
    out: set[str] = set()
    wanted = pa.array(sorted(ids), type=pa.string())
    for dataset, a, b in (
        ("duplicate_candidates", "first_destination_id", "second_destination_id"),
        ("parent_child", "parent_destination_id", "child_destination_id"),
    ):
        path = writers.final_path(previous, dataset)
        if not path.exists():
            continue
        for batch in pq.ParquetFile(path).iter_batches(writers.BATCH, columns=[a, b]):
            for here, there in ((a, b), (b, a)):
                mask = pc.is_in(batch[here], value_set=wanted)
                out.update(batch[there].filter(mask).to_pylist())
    return out


_NEIGHBOURS = text("""
    WITH moved AS (
        SELECT location, boundary FROM public.destinations WHERE id = ANY(CAST(:ids AS uuid[]))
        UNION ALL
        SELECT ST_SetSRID(ST_MakePoint(lon, lat), 4326)::geography, NULL::geography
        FROM unnest(CAST(:lons AS float8[]), CAST(:lats AS float8[])) AS old(lon, lat)
    )
    SELECT d.id::text FROM moved m JOIN public.destinations d ON ST_DWithin(d.location, m.location, :radius)
    UNION
    SELECT d.id::text FROM moved m JOIN public.destinations d ON ST_DWithin(d.location, m.boundary, :radius)
    WHERE m.boundary IS NOT NULL
    UNION
    SELECT d.id::text FROM moved m JOIN public.destinations d ON ST_DWithin(d.location, m.location, :wide)
    WHERE d.boundary IS NOT NULL AND ST_DWithin(d.boundary, m.location, :radius)
""")
_SHARED_REFS = text("""
    SELECT o.destination_id::text FROM public.destination_osm_refs r
    JOIN public.destinations d ON d.id = r.destination_id
    JOIN public.destination_osm_refs o ON o.destination_id <> d.id AND o.osm_type = d.osm_type AND o.osm_id = d.osm_id
    WHERE r.destination_id = ANY(CAST(:ids AS uuid[]))
""")


async def plan(database_url: str, previous: Path) -> Plan:
    guard.require_disposable(database_url)
    previous = Path(previous)
    manifest_path = previous / runner.MANIFEST
    fingerprints = writers.final_path(previous, writers.FINGERPRINTS)
    if not manifest_path.exists() or not fingerprints.exists():
        return Plan("no complete earlier output")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not manifest.get("complete") or (manifest.get("restriction") and not manifest.get("incremental")):
        return Plan("the earlier output is not complete")
    if manifest.get("countries"):
        return Plan("the earlier output does not cover every country")
    if manifest["rule_version"] != versioning.rule_version():
        return Plan("classification rules changed")
    if manifest["code_version"] != versioning.code_version():
        return Plan("processing code changed")

    before = {r["destination_id"]: r for r in pq.read_table(fingerprints).to_pylist()}
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as conn:
            current = await _current_fingerprints(conn)
            changed = {i for i, f in current.items() if i in before and before[i]["fingerprint"] != f}
            added = set(current) - set(before)
            removed = set(before) - set(current)
            # Review decisions are not part of a record, and they change duplicate results.
            reviews: set[str] = set()
            snap = await extraction.snapshot(conn)
            if snap.checksums["destination_duplicate_reviews"] != manifest["input_checksums"].get(
                "destination_duplicate_reviews"
            ):
                sql = "SELECT destination_a::text, destination_b::text FROM public.destination_duplicate_reviews"
                reviews = {i for row in await conn.execute(text(sql)) for i in row}
            touched = changed | added | removed
            dependent = reviews | _related(previous, touched | reviews)
            if touched:
                old = [before[i] for i in touched & set(before) if before[i]["lat"] is not None]
                params = {
                    "ids": sorted(changed | added),
                    "lats": [r["lat"] for r in old],
                    "lons": [r["lon"] for r in old],
                    "radius": REVIEW_RADIUS_M,
                    "wide": NEIGHBOUR_RADIUS_M,
                }
                dependent |= set((await conn.execute(_NEIGHBOURS, params)).scalars())
                dependent |= set((await conn.execute(_SHARED_REFS, {"ids": sorted(touched)})).scalars())
    finally:
        await engine.dispose()
    dependent = (dependent & set(current)) - changed - added
    return Plan(None, tuple(sorted(changed)), tuple(sorted(added)), tuple(sorted(removed)), tuple(sorted(dependent)))


async def update(options: runner.RunOptions, previous: Path, progress=print) -> dict:
    """Plan against `previous` and run what is needed into options.output_directory."""
    planned = await plan(options.database_url, previous)
    if planned.full_run_reason:
        progress(f"incremental: full run ({planned.full_run_reason})")
        return await runner.run(options, progress)
    progress(
        f"incremental: {len(planned.changed)} changed, {len(planned.added)} added, "
        f"{len(planned.removed)} removed, {len(planned.dependent)} dependent"
    )
    only = dict(limit_ids=planned.ids, removed_ids=planned.removed, previous_output=Path(previous), countries=None)
    return await runner.run(runner.RunOptions(**{**options.__dict__, **only}), progress)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("previous", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--schema", default="venue_global_incremental")
    ap.add_argument("--chunk-size", type=int, default=5000)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args(argv)
    options = runner.RunOptions(
        database_url=os.environ["ROVA_DATABASE_URL"],
        output_directory=args.output,
        run_id="",
        schema=args.schema,
        chunk_size=args.chunk_size,
        workers=args.workers,
    )
    manifest = asyncio.run(update(options, args.previous))
    raise SystemExit(0 if manifest["complete"] else 1)


if __name__ == "__main__":
    main()
