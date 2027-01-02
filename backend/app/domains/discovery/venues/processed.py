"""Import of the processed catalogue classifications into `destination_classifications` and the duplicate review
queue. Nothing is classified here. The input is either the extracted release of the global processing run
(`01_MASTER/`, `03_DUPLICATES/`, `05_CLASSIFICATION/`, `06_REPORTS/`, `07_RECOVERY/`) or the downloaded regional
handoff (`ROVA_REGIONAL_01_ALL.zip`), whose checksum must be listed in `catalogue_baseline/processed_regional.json`.

* Automated output only. `destination_publication` (the human review) and `destinations` are never written, and nothing
  is merged, deactivated, deleted or reassigned. A confirmed source identity merge is the OSM importer's.
* The release's checksums, the catalogue dump it was processed from and each record's destination id, source key and
  source ref are verified first. Any failure writes nothing. A destination the regional handoff only names as the other
  side of a pair has no source identity there; it must exist.
* One transaction under the curation lock, recorded in `curation_batches` and `curation_changes`, so that
  `curation.rollback` undoes it. Importing the same release again changes nothing.
* Output holds destination ids and counts, never names or coordinates.
"""

from __future__ import annotations

import functools
import hashlib
import json
import uuid
import zipfile
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.domains.discovery.venues import curation
from app.domains.discovery.venues.curation import CurationError

KIND = "classification"
BASELINE_DIR = Path(__file__).resolve().parents[5] / "docs/backend/venues/catalogue_baseline"
REGIONAL_ARCHIVE = "ROVA_REGIONAL_01_ALL.zip"
_REGIONAL_MEMBERS = {
    "master": "regional_all.parquet",
    "visitor": "regional_all.parquet",
    "duplicate_candidates": "duplicate_candidates.parquet",
    "parent_child": "parent_child_candidates.parquet",
}
# The regional handoff carries the visitor classification as prefixed columns of the one record file.
_REGIONAL_VISITOR = {
    "destination_id": "original_destination_id",
    "visitor_suitability": "visitor_suitability",
    "access_restriction": "visitor_access_restriction",
    "residential_class": "visitor_residential_class",
    "confidence": "visitor_confidence",
    "rule_id": "visitor_rule_id",
}
_CHUNK = 5_000
_COLUMNS = curation.TABLES["destination_classifications"][1]
_VALUES = tuple(c for c in _COLUMNS if c not in ("destination_id", "batch_id"))
_REVIEW_COLUMNS = ", ".join(curation.TABLES["destination_duplicate_reviews"][1])
# Candidate pairs with one of these are two places of one name rather than one place twice.
_BRANCH_EVIDENCE = frozenset({"common_name", "different_designator", "different_website"})


def recommendation_hold(residential_class: str | None, access_restriction: str, confidence: str | None) -> str | None:
    """The classification evidence policy: when a record is held back from recommendations until a person reviews it.

    A suspected private residence is one the processing rules found by a residence word in the name of an attraction,
    landmark or historic site with no sign of public access. Any other suspected restriction is held only on evidence
    above LOW (the name states that access is private); a word such as "office" alone only flags it."""
    if residential_class == "suspected_private_residence":
        return "suspected_residence"
    if access_restriction == "suspected_restricted" and confidence in ("MEDIUM", "HIGH"):
        return "suspected_restricted"
    return None


@dataclass(frozen=True)
class Release:
    info: dict[str, Any]  # processing version and source identity
    scope: dict[str, Any]
    records: dict[uuid.UUID, dict[str, Any]]  # in scope: the values of `destination_classifications`
    # (source key, source ref) of those and of their pair partners; None when the input does not state it.
    identities: dict[uuid.UUID, tuple[str, str] | None]
    pairs: list[dict[str, Any]]  # a < b, relationship, evidence, queue (needs a person's decision)


def _sha256(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def _source_sha256(source_dump: str, baseline_dir: Path) -> str | None:
    """The committed checksum of a catalogue dump."""
    path = baseline_dir / f"{Path(source_dump).name}.sha256"
    return path.read_text().split()[0] if path.is_file() else None


_NOT_THE_BASELINE = "the release was not processed from a catalogue dump with a committed checksum"


def _manifest(directory: Path, baseline_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    path = directory / "06_REPORTS/PROCESSING_MANIFEST.json"
    m = json.loads(path.read_bytes())
    if not m["complete"] or m["failed_records"] or m["failed_partitions"] or m["failed_datasets"]:
        raise CurationError("release_incomplete", "the processing manifest reports an incomplete or failed run")
    source = m["evidence"].get("checksums", {}).get("input")
    if source is None:  # release v1.1 states the source dump beside the manifest, not inside it
        stated = json.loads((directory / "07_RECOVERY/versions_and_checksums.json").read_bytes())
        if any(stated[k] != m[k] for k in ("rule_version", "code_version", "snapshot_id")):
            raise CurationError("release_inconsistent", "the source statement belongs to another processing run")
        source = stated["source_release"]
    if _source_sha256(source["artifact"], baseline_dir) != source["sha256"]:
        raise CurationError("catalogue_mismatch", _NOT_THE_BASELINE)
    versions = {m["rule_version"], *(m.get("targeted_reprocessing") or {}).get("master_rows_by_rule_version", {})}
    info = {
        "run_id": m["run_id"],
        "snapshot_id": m["snapshot_id"],
        "code_version": m["code_version"],
        "rule_version": m["rule_version"],
        "rule_versions": sorted(versions),
        "source_dump": source["artifact"],
        "source_dump_sha256": source["sha256"],
        "manifest_sha256": _sha256(path),
    }
    return m, info


def _read(directory: Path, manifest: dict, dataset: str, columns: list[str], filters: Any = None) -> list[dict]:
    """Rows of one dataset, after its checksum and row count are verified against the manifest."""
    import pyarrow.parquet as pq

    entry = manifest["files"][dataset]
    path = directory / entry["path"]
    if not path.is_file() or _sha256(path) != entry["sha256"] or pq.read_metadata(path).num_rows != entry["rows"]:
        raise CurationError("release_checksum", f"{entry['path']} does not match the manifest")
    return pq.read_table(path, columns=columns, filters=filters).to_pylist()


Loader = Callable[..., list[dict]]  # (dataset, columns, filters=None)


def _regional(directory: Path, baseline_dir: Path) -> tuple[dict[str, Any], Loader]:
    """The regional handoff has no manifest: the committed list of handoffs names the run and the source dump."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    path = directory / REGIONAL_ARCHIVE
    digest = _sha256(path)
    known = json.loads((baseline_dir / "processed_regional.json").read_bytes())
    entry = next((e for e in known if e["sha256"] == digest), None)
    if entry is None:
        raise CurationError("release_checksum", f"{REGIONAL_ARCHIVE} is not a committed regional handoff")
    source_sha256 = _source_sha256(entry["source_dump"], baseline_dir)
    if source_sha256 is None:
        raise CurationError("catalogue_mismatch", _NOT_THE_BASELINE)
    info = {k: entry[k] for k in ("run_id", "snapshot_id", "code_version", "rule_version", "source_dump")}
    info |= {
        "rule_versions": sorted(entry["rule_versions"]),
        "source_dump_sha256": source_sha256,
        "manifest_sha256": digest,
    }

    def load(dataset: str, columns: list[str], filters: Any = None) -> list[dict]:
        with zipfile.ZipFile(path) as archive:
            data = pa.BufferReader(archive.read(_REGIONAL_MEMBERS[dataset]))
        if dataset == "visitor":  # a superset of the wanted rows is harmless: they are looked up by id
            rows = pq.read_table(data, columns=[_REGIONAL_VISITOR[c] for c in columns]).to_pylist()
            return [{c: r[_REGIONAL_VISITOR[c]] for c in columns} for r in rows]
        return pq.read_table(data, columns=columns, filters=filters).to_pylist()

    return info, load


def read_release(
    directory: Path,
    *,
    country: str | None = None,
    regions: Sequence[str] = (),
    bengaluru: bool = False,
    baseline_dir: Path | None = None,
) -> Release:
    """The release, restricted to a country and/or to the union of `regions` and Bengaluru city."""
    import pyarrow.compute as pc

    regional = (directory / REGIONAL_ARCHIVE).is_file()
    if regional:
        info, load = _regional(directory, baseline_dir or BASELINE_DIR)
    else:
        manifest, info = _manifest(directory, baseline_dir or BASELINE_DIR)
        load = functools.partial(_read, directory, manifest)
    where = pc.field("country_code") == country if country else None
    area = pc.field("admin_region").isin(list(regions)) if regions else None
    if bengaluru:
        city = pc.field("in_bengaluru_city") == True  # noqa: E712 - an Arrow expression
        area = city if area is None else area | city
    if area is not None:
        where = area if where is None else where & area
    identity = ["original_destination_id", "source_key", "source_ref"]
    master = load(
        "master",
        [
            *identity,
            "content_hash",
            "processing_status",
            "publication_recommendation",
            "proposed_category",
            "secondary_flags",
            "rule_version",
        ],  # fmt: skip
        where,
    )
    if not master:
        raise CurationError("empty_scope", "no record of the release is in this scope")
    ids = [r["original_destination_id"] for r in master]
    wanted = pc.field("destination_id").isin(ids) if where is not None else None
    visitor = {
        r["destination_id"]: r
        for r in load(
            "visitor",
            [
                "destination_id",
                "visitor_suitability",
                "access_restriction",
                "residential_class",
                "confidence",
                "rule_id",
            ],  # fmt: skip
            wanted,
        )
    }
    records, identities = {}, {}
    for r in master:
        key = r["original_destination_id"]
        v = visitor.get(key)
        if v is None or r["rule_version"] not in info["rule_versions"]:
            raise CurationError("release_inconsistent", "a record has no classification or an unknown rule version")
        ident = uuid.UUID(key)
        identities[ident] = (r["source_key"], r["source_ref"])
        records[ident] = {
            "run_id": info["run_id"],
            "rule_version": r["rule_version"],
            "content_hash": r["content_hash"],
            "processing_status": r["processing_status"],
            "publication_recommendation": r["publication_recommendation"],
            "visitor_suitability": v["visitor_suitability"],
            "access_restriction": v["access_restriction"],
            "residential_class": v["residential_class"],
            "confidence": v["confidence"],
            "rule_id": v["rule_id"],
            "proposed_category": r["proposed_category"],
            "secondary_flags": r["secondary_flags"] or [],
            "hold_reason": recommendation_hold(v["residential_class"], v["access_restriction"], v["confidence"]),
        }
    if len(records) != len(master):
        raise CurationError("release_inconsistent", "a destination id appears more than once")

    pairs = _pairs(load, info["run_id"], ids if where is not None else None)
    partners = {str(x) for p in pairs for x in (p["a"], p["b"])} - set(ids)
    if partners:
        for r in load("master", identity, pc.field("original_destination_id").isin(list(partners))):
            identities[uuid.UUID(r["original_destination_id"])] = (r["source_key"], r["source_ref"])
    if regional:  # the handoff holds no record for a partner outside the region
        for x in partners:
            identities.setdefault(uuid.UUID(x), None)
    if any(x not in identities for p in pairs for x in (p["a"], p["b"])):
        raise CurationError("release_inconsistent", "a pair names a destination that is not in the release")
    scope = {"country": country, "regions": sorted(regions), "bengaluru": bengaluru}
    return Release(info, scope, records, identities, pairs)


def _pairs(load: Loader, run_id: str, ids: list[str] | None) -> list[dict[str, Any]]:
    """Every pair with a side in `ids`. A duplicate candidate is queued for a person. Of the parent/child pairs only
    those with related names are: a venue merely contained in another is a distinct place and needs no decision."""
    import pyarrow.compute as pc

    def either(first: str, second: str) -> Any:
        return None if ids is None else pc.field(first).isin(ids) | pc.field(second).isin(ids)

    out: dict[tuple[uuid.UUID, uuid.UUID], dict[str, Any]] = {}

    def add(x: str, y: str, relationship: str, queue: bool, evidence: dict[str, Any]) -> None:
        a, b = sorted((uuid.UUID(x), uuid.UUID(y)))
        evidence |= {"relationship": relationship, "source": run_id}
        out.setdefault((a, b), {"a": a, "b": b, "relationship": relationship, "queue": queue, "evidence": evidence})

    for r in load(
        "duplicate_candidates",
        [
            "first_destination_id",
            "second_destination_id",
            "tier",
            "conflicting_evidence",
            "point_m",
            "edge_m",
            "overlap_ratio",
        ],  # fmt: skip
        either("first_destination_id", "second_destination_id"),
    ):
        conflicting = set(r["conflicting_evidence"] or ())
        if conflicting & _BRANCH_EVIDENCE:
            relationship = "separate_branch"
        elif "incompatible_category" in conflicting and (r["overlap_ratio"] or 0) > 0:
            relationship = "overlapping_distinct"
        else:
            relationship = "probable_duplicate"
        overlap = r["overlap_ratio"]
        add(
            r["first_destination_id"],
            r["second_destination_id"],
            relationship,
            True,
            {
                "kind": "duplicate",
                "tier": r["tier"],
                "child": None,
                "point_m": round(r["point_m"]),
                "edge_m": round(r["edge_m"]),
                "overlap_ratio": None if overlap is None else round(overlap, 2),
            },
        )
    for r in load(
        "parent_child",
        ["parent_destination_id", "child_destination_id", "relationship"],
        either("parent_destination_id", "child_destination_id"),
    ):
        named = r["relationship"] != "contains"
        add(
            r["parent_destination_id"],
            r["child_destination_id"],
            "parent_child" if named else "overlapping_distinct",
            named,
            {"kind": "parent_child", "tier": "parent_child", "child": r["child_destination_id"]},
        )
    return list(out.values())


async def _stage(session: AsyncSession, release: Release) -> None:
    columns = (
        "destination_id uuid PRIMARY KEY, in_scope boolean, source_key text, source_ref text, "
        "secondary_flags varchar(64)[], " + ", ".join(f"{c} text" for c in _VALUES if c != "secondary_flags")
    )
    await session.execute(text(f"CREATE TEMP TABLE processed_stage ({columns}) ON COMMIT DROP"))
    rows = [
        {"destination_id": str(i), "in_scope": i in release.records}
        | dict(zip(("source_key", "source_ref"), identity or (None, None), strict=True))
        | release.records.get(i, {})
        for i, identity in release.identities.items()
    ]
    insert = (
        "INSERT INTO processed_stage SELECT * FROM jsonb_populate_recordset(NULL::processed_stage, CAST(:j AS jsonb))"
    )
    for start in range(0, len(rows), _CHUNK):
        await session.execute(text(insert), {"j": json.dumps(rows[start : start + _CHUNK])})
    await session.execute(text("ANALYZE processed_stage"))


async def _identity_problems(session: AsyncSession) -> list[dict[str, str]]:
    rows = await session.execute(
        text(
            "SELECT s.destination_id, CASE WHEN d.id IS NULL THEN 'missing' ELSE 'source_mismatch' END "
            "FROM processed_stage s LEFT JOIN destinations d ON d.id = s.destination_id "
            "LEFT JOIN data_sources ds ON ds.id = d.source_id "
            "WHERE d.id IS NULL OR (s.source_key IS NOT NULL "
            "AND (ds.key IS DISTINCT FROM s.source_key OR d.source_ref IS DISTINCT FROM s.source_ref)) "
            "ORDER BY 1"
        )
    )
    return [{"destination_id": str(i), "problem": problem} for i, problem in rows]


async def _confirmed_merges(session: AsyncSession, ids: list[uuid.UUID]) -> set[frozenset[uuid.UUID]]:
    """The definitive survivor rule: a recorded OSM relationship of a merged record names a different, active one."""
    rows = await session.execute(
        text(
            "SELECT d.id, r.destination_id FROM destinations d "
            "JOIN destination_osm_refs r ON r.osm_type = d.osm_type AND r.osm_id = d.osm_id "
            "JOIN destinations s ON s.id = r.destination_id AND s.status = 'active' "
            "WHERE r.destination_id <> d.id AND d.status = 'inactive' AND d.inactive_reason = 'merged' "
            "AND d.id = ANY(:ids)"
        ),
        {"ids": ids},
    )
    return {frozenset(r) for r in rows}


async def _report(session: AsyncSession, release: Release) -> dict[str, Any]:
    """Counts for the scope, read from the stage and the stored human decisions."""
    counts = (
        (
            await session.execute(
                text(
                    """
    WITH r AS (
        SELECT s.*, d.content_hash AS current_hash, p.destination_id AS record,
               nullif(p.visitor_suitability, 'unreviewed') AS human
        FROM processed_stage s JOIN destinations d ON d.id = s.destination_id
        LEFT JOIN destination_publication p ON p.destination_id = s.destination_id
        WHERE s.in_scope)
    SELECT count(*) AS matched,
      count(*) FILTER (WHERE current_hash IS DISTINCT FROM content_hash) AS changed_since_processing,
      count(*) FILTER (WHERE residential_class = 'suspected_private_residence') AS suspected_residences,
      count(*) FILTER (WHERE access_restriction = 'suspected_restricted') AS suspected_restricted,
      count(*) FILTER (WHERE hold_reason = 'suspected_residence' AND human IS NULL) AS held_suspected_residence,
      count(*) FILTER (WHERE hold_reason = 'suspected_restricted' AND human IS NULL) AS held_suspected_restricted,
      count(*) FILTER (WHERE hold_reason IS NOT NULL AND human IS NOT NULL) AS holds_released_by_review,
      count(record) AS publication_records_preserved,
      count(human) AS suitability_decisions_preserved,
      count(*) FILTER (WHERE (human = 'public_visitor' AND (hold_reason IS NOT NULL OR visitor_suitability IN
            ('review_required', 'unsuitable_candidate')))
        OR (human IN ('private_residence', 'not_visitor') AND visitor_suitability = 'likely_visitor')) AS conflicts
    FROM r"""
                )
            )
        )
        .mappings()
        .one()
    )
    merges = await _confirmed_merges(session, list(release.identities))
    relationships = Counter(
        "source_identity_merge" if frozenset((p["a"], p["b"])) in merges else p["relationship"] for p in release.pairs
    )
    decided = await session.scalar(
        text(
            "SELECT count(*) FROM destination_duplicate_reviews r JOIN unnest(CAST(:a AS uuid[]), CAST(:b AS uuid[])) "
            "AS x(a, b) ON r.destination_a = x.a AND r.destination_b = x.b WHERE r.reviewed_at IS NOT NULL"
        ),
        {"a": [p["a"] for p in release.pairs], "b": [p["b"] for p in release.pairs]},
    )
    return {
        **counts,
        "relationships": dict(sorted(relationships.items())),
        "duplicate_decisions_preserved": decided,
    }


async def _write(session: AsyncSession, release: Release, batch_id: uuid.UUID) -> dict[str, int]:
    values = ", ".join(_VALUES)
    staged = ", ".join(f"s.{c}" for c in _VALUES)
    stored = ", ".join(f"c.{c}" for c in _VALUES)
    assign = ", ".join(f"{c} = excluded.{c}" for c in ("batch_id", *_VALUES))
    columns = ", ".join(_COLUMNS)
    # The subquery of the last SELECT sees the table as it was before this statement: the pre-image.
    written = await session.execute(
        text(
            f"""
    WITH changed AS (
        SELECT s.destination_id, {staged} FROM processed_stage s
        LEFT JOIN destination_classifications c ON c.destination_id = s.destination_id
        WHERE s.in_scope AND (c.destination_id IS NULL OR ROW({stored}) IS DISTINCT FROM ROW({staged}))
    ), written AS (
        INSERT INTO destination_classifications (destination_id, batch_id, {values})
        SELECT destination_id, CAST(:batch AS uuid), {values} FROM changed
        ON CONFLICT (destination_id) DO UPDATE SET {assign}
        RETURNING {columns}
    )
    INSERT INTO curation_changes (batch_id, seq, table_name, row_key, pre_image, post_image)
    SELECT CAST(:batch AS uuid), row_number() OVER (ORDER BY w.destination_id), 'destination_classifications',
        w.destination_id,
        (SELECT to_jsonb(o) FROM (SELECT {columns} FROM destination_classifications c
                                  WHERE c.destination_id = w.destination_id) o),
        to_jsonb(w)
    FROM written w"""  # noqa: S608 - column names are code constants; values are bound
        ),
        {"batch": batch_id},
    )
    merges = await _confirmed_merges(session, list(release.identities))
    queue = [
        {"a": str(p["a"]), "b": str(p["b"]), "evidence": p["evidence"]}
        for p in release.pairs
        if p["queue"] and frozenset((p["a"], p["b"])) not in merges
    ]
    # An existing pair, decided or not, is left as it is.
    queued = await session.execute(
        text(
            f"""
    WITH written AS (
        INSERT INTO destination_duplicate_reviews (id, destination_a, destination_b, evidence)
        SELECT gen_random_uuid(), x.a, x.b, x.evidence
        FROM jsonb_to_recordset(CAST(:j AS jsonb)) AS x(a uuid, b uuid, evidence jsonb)
        ON CONFLICT (destination_a, destination_b) DO NOTHING
        RETURNING {_REVIEW_COLUMNS}
    )
    INSERT INTO curation_changes (batch_id, seq, table_name, row_key, pre_image, post_image)
    SELECT CAST(:batch AS uuid), :seq + row_number() OVER (ORDER BY w.id), 'destination_duplicate_reviews', w.id,
        NULL, to_jsonb(w)
    FROM written w"""  # noqa: S608 - column names are code constants; values are bound
        ),
        {"batch": batch_id, "seq": written.rowcount, "j": json.dumps(queue)},
    )
    return {"classifications_written": written.rowcount, "duplicate_pairs_queued": queued.rowcount}


async def run_import(
    session: AsyncSession,
    release: Release,
    *,
    mode: str = "dry_run",
    actor: str = "dry-run",
    recovery_dir: Path | None = None,
) -> dict[str, Any]:
    """`validate` (identity and decision checks only), `dry_run` (the whole import, rolled back) or `apply`.
    `session` must have no transaction open."""
    if mode not in ("validate", "dry_run", "apply"):
        raise ValueError(f"unknown mode: {mode}")
    if mode == "apply":
        if not actor.strip() or len(actor) > 120:
            raise CurationError("actor_required", "--apply needs an actor (a role or initials, at most 120 characters)")
        if recovery_dir is None:
            raise CurationError("recovery_dir_required", "--apply needs a recovery directory")
        recovery_dir = curation.recovery_directory(recovery_dir)
    result: dict[str, Any] = {
        "command": f"classification_{mode}",
        "release": release.info,
        "scope": release.scope,
        "batch_id": None,
        "recovery_file": None,
    }
    recovery: dict[str, Any] | None = None
    path: Path | None = None
    try:
        await curation._begin(session)
        await session.execute(text("SET LOCAL statement_timeout = 0"))
        await _stage(session, release)
        if problems := await _identity_problems(session):
            await session.rollback()
            summary = {"records": len(release.records), "identity_problems": len(problems)}
            return result | {"status": "invalid", "summary": summary, "problems": problems[:100]}
        summary = await _report(session, release)
        if mode == "validate":
            await session.rollback()
            return result | {"status": "ok", "summary": summary}
        batch_id = uuid.uuid4()
        await curation._sql_insert(
            session,
            "curation_batches",
            {
                "id": batch_id,
                "file_name": release.info["run_id"][:255],
                "file_sha256": release.info["manifest_sha256"],
                "actor": actor,
                "row_count": len(release.records),
                "summary": {},
            },
        )
        summary |= await _write(session, release, batch_id)
        changed = summary["classifications_written"] + summary["duplicate_pairs_queued"]
        if mode == "dry_run" or not changed:
            await session.rollback()
            return result | {"status": "ok" if changed else "no_changes", "summary": summary}
        stored = {"kind": KIND, **release.info, "scope": release.scope, **summary}
        await session.execute(
            text("UPDATE curation_batches SET summary = CAST(:s AS jsonb) WHERE id = :i"),
            {"s": json.dumps(stored), "i": batch_id},
        )
        changes = await session.execute(
            text(
                "SELECT table_name, row_key, pre_image, post_image FROM curation_changes WHERE batch_id = :i "
                "ORDER BY seq"
            ),
            {"i": batch_id},
        )
        recovery = {
            "batch_id": str(batch_id),
            "state": "prepared",
            "database": await session.scalar(text("SELECT current_database()")),
            "release": release.info,
            "actor": actor,
            "written_at": utcnow(),
            "changes": [dict(r) for r in changes.mappings()],
        }
        assert recovery_dir is not None
        path = recovery_dir / f"{batch_id}.json"
        curation._write_private(path, recovery)
        await session.commit()
    except BaseException:
        await session.rollback()
        raise
    result |= {"status": "applied", "batch_id": str(batch_id), "recovery_file": str(path), "summary": summary}
    try:
        curation._write_private(path, {**recovery, "state": "committed"})
    except OSError:  # committed all the same; the database batch is authoritative
        result["warning"] = "the batch is committed but its recovery file still says prepared"
    return result


async def verify(session: AsyncSession, release: Release) -> dict[str, Any]:
    """Compare what is stored with the release, in a read-only transaction; shares no write logic with the import."""
    mismatches: list[dict[str, Any]] = []
    try:
        await curation._begin(session, read_only=True)
        columns = ", ".join(("destination_id", *_VALUES))
        rows = await session.execute(
            text(f"SELECT {columns} FROM destination_classifications WHERE destination_id = ANY(:ids)"),  # noqa: S608
            {"ids": list(release.records)},
        )
        found = {r["destination_id"]: r for r in rows.mappings()}
        for ident, expected in release.records.items():
            stored = found.get(ident)
            bad = ["missing"] if stored is None else [c for c in _VALUES if stored[c] != expected[c]]
            if bad:
                mismatches.append({"destination_id": str(ident), "fields": bad})
        merges = await _confirmed_merges(session, list(release.identities))
        queued = [p for p in release.pairs if p["queue"] and frozenset((p["a"], p["b"])) not in merges]
        stored_pairs = await session.execute(
            text(
                "SELECT r.destination_a, r.destination_b FROM destination_duplicate_reviews r "
                "JOIN unnest(CAST(:a AS uuid[]), CAST(:b AS uuid[])) AS x(a, b) "
                "ON r.destination_a = x.a AND r.destination_b = x.b"
            ),
            {"a": [p["a"] for p in queued], "b": [p["b"] for p in queued]},
        )
        present = {tuple(r) for r in stored_pairs}
        mismatches += [
            {"pair": [str(p["a"]), str(p["b"])], "fields": ["duplicate_review_missing"]}
            for p in queued
            if (p["a"], p["b"]) not in present
        ]
    finally:
        await session.rollback()
    return {
        "command": "classification_verify",
        "status": "mismatch" if mismatches else "ok",
        "release": release.info,
        "scope": release.scope,
        "summary": {"records": len(release.records), "pairs": len(queued), "mismatches": len(mismatches)},
        "mismatches": mismatches[:100],
    }
