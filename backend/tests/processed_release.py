"""TEST-ONLY synthetic processed-catalogue release in the extracted layout, built from destinations already stored.
No row comes from a real release."""

from __future__ import annotations

import hashlib
import json
import uuid
import zipfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from sqlalchemy import text

DUMP = "synthetic_catalogue.dump"
DUMP_SHA = "0" * 64
RULES, OLD_RULES = "gp-test-new", "gp-test-old"
_PATHS = {
    "master": "01_MASTER/ROVA_MASTER_VENUES.parquet",
    "visitor": "05_CLASSIFICATION/ROVA_VISITOR_SUITABILITY.parquet",
    "duplicate_candidates": "03_DUPLICATES/ROVA_DUPLICATE_CANDIDATES.parquet",
    "parent_child": "03_DUPLICATES/ROVA_PARENT_CHILD_CANDIDATES.parquet",
}
_STR, _NUM = pa.string(), pa.float64()
_SCHEMAS = {
    "master": pa.schema(
        [
            (c, _STR)
            for c in (
                "original_destination_id",
                "source_key",
                "source_ref",
                "content_hash",
                "country_code",
                "admin_region",
            )
        ]  # fmt: skip
        + [("in_bengaluru_city", pa.bool_())]
        + [(c, _STR) for c in ("processing_status", "publication_recommendation", "proposed_category", "rule_version")]
        + [("secondary_flags", pa.list_(_STR))]
    ),
    "visitor": pa.schema(
        [
            (c, _STR)
            for c in (
                "destination_id",
                "visitor_suitability",
                "access_restriction",
                "residential_class",
                "confidence",
                "rule_id",
            )
        ]  # fmt: skip
    ),
    "duplicate_candidates": pa.schema(
        [(c, _STR) for c in ("first_destination_id", "second_destination_id", "tier")]
        + [("conflicting_evidence", pa.list_(_STR))]
        + [(c, _NUM) for c in ("point_m", "edge_m", "overlap_ratio")]
    ),
    "parent_child": pa.schema([(c, _STR) for c in ("parent_destination_id", "child_destination_id", "relationship")]),
}


def suspected_residence(**values: object) -> dict:
    """What the processing rules say of a residence-like name without any sign of public access."""
    return {
        "processing_status": "NEEDS_REVIEW",
        "publication_recommendation": "hold_for_review",
        "visitor_suitability": "review_required",
        "access_restriction": "suspected_restricted",
        "residential_class": "suspected_private_residence",
        "confidence": "LOW",
        "rule_id": "residential.suspected_private_residence",
        "secondary_flags": ["residential.suspected_private_residence"],
        **values,
    }


def restricted(rule: str, confidence: str) -> dict:
    return {
        "processing_status": "NEEDS_REVIEW",
        "publication_recommendation": "hold_for_review",
        "visitor_suitability": "review_required",
        "access_restriction": "suspected_restricted",
        "confidence": confidence,
        "rule_id": rule,
        "secondary_flags": [rule],
    }


def pair(a: uuid.UUID, b: uuid.UUID, *conflicting: str, tier: str = "likely", overlap: float | None = None) -> dict:
    first, second = sorted((a, b))
    return {
        "first_destination_id": str(first),
        "second_destination_id": str(second),
        "tier": tier,
        "conflicting_evidence": list(conflicting),
        "point_m": 40.2,
        "edge_m": 12.0,
        "overlap_ratio": overlap,
    }


def child(parent: uuid.UUID, of: uuid.UUID, relationship: str) -> dict:
    return {"parent_destination_id": str(parent), "child_destination_id": str(of), "relationship": relationship}


async def build(
    session,  # noqa: ANN001
    root: Path,
    records: dict[uuid.UUID, dict],
    *,
    candidates: list[dict] = (),
    parents: list[dict] = (),
    run_id: str = "gvp-test-1",
    source_in_manifest: bool = True,
) -> tuple[Path, Path]:
    """Write a release for `records` (id -> values that differ from an unremarkable record). Returns the release
    directory and the directory holding the committed checksum of the catalogue it claims to come from."""
    rows = await session.execute(
        text(
            "SELECT d.id, s.key, d.source_ref, d.content_hash, d.country_code, d.admin_region, d.category "
            "FROM destinations d JOIN data_sources s ON s.id = d.source_id WHERE d.id = ANY(:ids)"
        ),
        {"ids": list(records)},
    )
    stored = {r.id: r for r in rows}
    await session.rollback()
    tables: dict[str, list[dict]] = {name: [] for name in _SCHEMAS}
    for ident, values in records.items():
        d = stored.get(ident)
        v = {
            "processing_status": "ELIGIBLE",
            "publication_recommendation": "candidate_for_editorial_review",
            "visitor_suitability": "likely_visitor",
            "access_restriction": "unknown",
            "residential_class": None,
            "confidence": "LOW",
            "rule_id": "visitor.category_typical",
            "secondary_flags": [],
            "rule_version": OLD_RULES,
            "source_key": d.key if d else "test-fixture",
            "source_ref": d.source_ref if d else "test:absent",
            "content_hash": d.content_hash if d else None,
            "country_code": d.country_code if d else "IN",
            "admin_region": d.admin_region if d else None,
            "proposed_category": d.category if d else "beach",
            "in_bengaluru_city": False,
            **values,
        }
        tables["master"].append({**v, "original_destination_id": str(ident)})
        tables["visitor"].append({**v, "destination_id": str(ident)})
    tables["duplicate_candidates"], tables["parent_child"] = list(candidates), list(parents)

    release, baseline = root / "release", root / "baseline"
    baseline.mkdir(parents=True, exist_ok=True)
    (baseline / f"{DUMP}.sha256").write_text(f"{DUMP_SHA}  {DUMP}\n")
    files = {}
    for name, rows_of in tables.items():
        path = release / _PATHS[name]
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.Table.from_pylist(rows_of, schema=_SCHEMAS[name]), path)
        files[name] = {
            "path": _PATHS[name],
            "rows": len(rows_of),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    manifest = {
        "complete": True,
        "failed_records": {},
        "failed_partitions": {},
        "failed_datasets": {},
        "run_id": run_id,
        "snapshot_id": "test-snapshot",
        "code_version": "code-test",
        "rule_version": RULES,
        "targeted_reprocessing": {"master_rows_by_rule_version": {RULES: 0, OLD_RULES: len(records)}},
        "evidence": {"checksums": {"input": {"artifact": DUMP, "sha256": DUMP_SHA}}},
        "files": files,
    }
    if not source_in_manifest:  # the layout of release v1.1
        manifest["evidence"] = {}
        stated = {k: manifest[k] for k in ("rule_version", "code_version", "snapshot_id")}
        stated["source_release"] = {"artifact": DUMP, "sha256": DUMP_SHA}
        (release / "07_RECOVERY").mkdir(exist_ok=True)
        (release / "07_RECOVERY/versions_and_checksums.json").write_text(json.dumps(stated))
    (release / "06_REPORTS").mkdir(exist_ok=True)
    (release / "06_REPORTS/PROCESSING_MANIFEST.json").write_text(json.dumps(manifest))
    return release, baseline


def regional(release: Path, baseline: Path) -> Path:
    """The same release as the downloaded regional handoff, listed as a committed one in `baseline`."""
    tables = {name: pq.read_table(release / path) for name, path in _PATHS.items()}
    manifest = json.loads((release / "06_REPORTS/PROCESSING_MANIFEST.json").read_text())
    visitor = {r["destination_id"]: r for r in tables["visitor"].to_pylist()}
    rows = []
    for r in tables["master"].to_pylist():
        v = visitor[r["original_destination_id"]]
        prefixed = {f"visitor_{c}": v[c] for c in ("access_restriction", "residential_class", "confidence", "rule_id")}
        rows.append(r | {"visitor_suitability": v["visitor_suitability"]} | prefixed)
    members = {
        "regional_all.parquet": pa.Table.from_pylist(rows),
        "duplicate_candidates.parquet": tables["duplicate_candidates"],
        "parent_child_candidates.parquet": tables["parent_child"],
    }
    directory = release.parent / "regional"
    directory.mkdir()
    path = directory / "ROVA_REGIONAL_01_ALL.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for name, table in members.items():
            sink = pa.BufferOutputStream()
            pq.write_table(table, sink)
            archive.writestr(name, sink.getvalue().to_pybytes())
    entry = {k: manifest[k] for k in ("run_id", "snapshot_id", "code_version", "rule_version")}
    entry |= {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "rule_versions": [RULES, OLD_RULES],
        "source_dump": DUMP,
    }
    (baseline / "processed_regional.json").write_text(json.dumps([entry]))
    return directory
