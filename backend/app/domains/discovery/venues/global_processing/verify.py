"""Lane A (spec 34): acceptance checks over a published output directory and the source database."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.domains.discovery.venues.global_processing import extraction, guard, precedence, runner, schema, writers
from app.domains.discovery.venues.global_processing.assessment import Confidence, Dimension

_NETWORK_IMPORT = re.compile(r"^\s*(?:from|import)\s+(httpx|requests|aiohttp|urllib\.request|socket)\b", re.M)
_ORIGINALS = text("""
    SELECT id::text AS original_destination_id, name AS original_name, category AS original_category,
           status AS original_status, source_ref, osm_type, osm_id, country_code,
           ST_Y(location::geometry) AS original_lat, ST_X(location::geometry) AS original_lon,
           md5(ST_AsEWKB(boundary::geometry)) AS original_boundary_md5
    FROM public.destinations WHERE id = ANY(CAST(:ids AS uuid[]))
""")
_COMPARED = (
    "original_name original_category original_status source_ref osm_type osm_id country_code "
    "original_lat original_lon original_boundary_md5"
).split()


async def verify(database_url: str, output_directory: Path, compare_to: Path | None = None) -> dict:
    """{check name: {"passed": bool, "detail": str}} for the criteria of spec 34 that files and database can show.
    `compare_to` is a second run of the same input and rules, for the determinism criterion."""
    guard.require_disposable(database_url)
    directory = Path(output_directory)
    checks: dict[str, dict] = {}

    def check(name: str, passed: bool, detail: str = "") -> None:
        checks[name] = {"passed": bool(passed), "detail": detail}

    manifest_path = directory / runner.MANIFEST
    if not manifest_path.exists():
        check("manifest_present", False, "no manifest: the run did not finish")
        return checks
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest["files"]

    # 19, 20, 24: every file reopens, has exactly the declared columns, and matches its recorded rows and checksum.
    broken = []
    for name in schema.DATASETS:
        try:
            info = files[name]
            path = directory / info["path"]
            parquet = pq.ParquetFile(path)
            if parquet.schema_arrow.names != list(schema.DATASETS[name][1]):
                broken.append(f"{name}:columns")
            if sum(b.num_rows for b in parquet.iter_batches(writers.BATCH)) != info["rows"]:
                broken.append(f"{name}:rows")
            if writers.sha256_file(path) != info["sha256"]:
                broken.append(f"{name}:sha256")
        except Exception as exc:  # noqa: BLE001
            broken.append(f"{name}:{type(exc).__name__}")
    check("files_reopen_and_match_manifest", not broken, ",".join(broken))
    check("only_declared_columns_exported", not any(b.endswith(":columns") for b in broken), "no user data columns")
    if any(b.startswith("master:") for b in broken):
        return checks

    seen: set[str] = set()
    duplicates = missing_source = regenerated = 0
    differences: Counter = Counter()
    by_country: Counter = Counter()
    statuses: Counter = Counter()
    bad_outcome = bad_unknown = reactivated = 0
    dims = [str(d) for d in Dimension]
    columns = [
        *("original_destination_id processing_status publication_recommendation".split()),
        *_COMPARED,
        *(f"dim_{d}" for d in dims),
        *(f"conf_{d}" for d in dims),
    ]
    confidences = {c.value for c in Confidence}
    insufficient = Confidence.INSUFFICIENT.value
    outcomes = {o.value for o in precedence.Outcome}

    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as conn:
            master = pq.ParquetFile(directory / files["master"]["path"])
            for batch in master.iter_batches(5000, columns=columns):
                rows = batch.to_pylist()
                params = {"ids": [r["original_destination_id"] for r in rows]}
                source = {r["original_destination_id"]: r for r in (await conn.execute(_ORIGINALS, params)).mappings()}
                for row in rows:
                    rid = row["original_destination_id"]
                    duplicates += rid in seen
                    seen.add(rid)
                    by_country[row["country_code"]] += 1
                    statuses[row["processing_status"]] += 1
                    original = source.get(rid)
                    if original is None:
                        regenerated += 1
                        continue
                    differences.update(c for c in _COMPARED if row[c] != original[c])
                    missing_source += row["source_ref"] is None
                    no_value = any(row[f"dim_{d}"] is None for d in dims)
                    bad_outcome += no_value or row["processing_status"] not in outcomes
                    bad_unknown += any(
                        row[f"conf_{d}"] not in confidences
                        or (row[f"dim_{d}"] in ("unknown", "unavailable") and row[f"conf_{d}"] != insufficient)
                        for d in dims
                    )
                    reactivated += (
                        original["original_status"] != "active"
                        and row["processing_status"] != precedence.Outcome.PRESERVED_INACTIVE.value
                    )
            sql = (
                "SELECT id::text, country_code FROM public.destinations "
                "WHERE CAST(:countries AS text[]) IS NULL OR country_code = ANY(CAST(:countries AS text[]))"
            )
            source_ids = (await conn.execute(text(sql), {"countries": manifest["countries"]})).all()
            current = await extraction.snapshot(conn)
    finally:
        await engine.dispose()

    restricted_run = manifest["restriction"] and not manifest["incremental"]
    if restricted_run:
        expected_total = manifest["expected_records"]
        check("all_identifiers_accounted", len(seen) == expected_total, f"{len(seen)}/{expected_total} (sample run)")
    else:
        absent = sum(1 for rid, _ in source_ids if rid not in seen)
        check("all_identifiers_accounted", absent == 0, f"{absent} missing of {len(source_ids)}")
        expected_countries = Counter(c for _, c in source_ids)
        check("every_country_accounted", by_country == expected_countries, f"{len(by_country)} countries")
        expected_total = len(source_ids)
    check("no_identifier_regenerated", regenerated == 0, f"{regenerated} unknown identifiers")
    check("no_duplicate_master_rows", duplicates == 0, f"{duplicates} duplicates")
    check("row_counts_reconcile", len(seen) + duplicates == expected_total == files["master"]["rows"])
    subsets = sum(files[n]["rows"] for n in ("eligible", "review", "restricted", "invalid", "inactive") if n in files)
    subsets += statuses[precedence.Outcome.DUPLICATE_CANDIDATE.value]
    check("outcome_subsets_reconcile", subsets == files["master"]["rows"], f"{subsets}/{files['master']['rows']}")
    check("every_record_has_an_outcome", bad_outcome == 0, f"{bad_outcome} rows without one")
    check("unknown_is_distinguishable", bad_unknown == 0, f"{bad_unknown} rows with unknown values stated as known")
    recoverable = not differences and not missing_source
    check("original_values_recoverable", recoverable, json.dumps(differences, sort_keys=True))
    check("geometry_unchanged", not differences["original_boundary_md5"])
    check("inactive_not_reactivated", reactivated == 0, f"{reactivated} reactivated")

    # 9-16: processing changed nothing in the catalogue, relationships, mappings, publication or provider usage.
    changed = sorted(t for t, md5 in manifest["input_checksums"].items() if current.checksums.get(t) != md5)
    check("source_tables_unchanged", not changed, ",".join(changed))
    package = Path(__file__).resolve().parent
    network = sorted(p.name for p in package.rglob("*.py") if _NETWORK_IMPORT.search(p.read_text(encoding="utf-8")))
    check("no_network_clients_in_processing", not network, ",".join(network))

    # 12: every candidate still names records that exist in the master file.
    try:
        dangling = 0
        for dataset, cols in (
            ("duplicate_candidates", ("first_destination_id", "second_destination_id")),
            ("parent_child", ("parent_destination_id", "child_destination_id")),
        ):
            for batch in pq.ParquetFile(directory / files[dataset]["path"]).iter_batches(writers.BATCH):
                for column in cols:
                    dangling += sum(1 for v in batch[column].to_pylist() if v not in seen)
        # A run limited to some countries can hold pairs that cross into another one.
        scoped = bool(manifest["countries"] or restricted_run)
        check("duplicate_candidates_reviewable", scoped or not dangling, f"{dangling} references outside the master")
    except Exception as exc:  # noqa: BLE001
        check("duplicate_candidates_reviewable", False, type(exc).__name__)

    # 23
    failed = manifest["failed_partitions"] or manifest["failed_datasets"]
    check(
        "failures_accounted",
        manifest["complete"] and not failed,
        f"failed partitions {len(manifest['failed_partitions'])}, datasets {len(manifest['failed_datasets'])}, "
        f"records {len(manifest['failed_records'])}, unavailable {manifest['unavailable_records']}",
    )
    if compare_to is not None:
        other = json.loads((Path(compare_to) / runner.MANIFEST).read_text(encoding="utf-8"))["files"]
        differing = sorted(n for n in schema.DATASETS if other.get(n, {}).get("sha256") != files[n]["sha256"])
        check("repeated_execution_is_deterministic", not differing, ",".join(differing))
    return checks
