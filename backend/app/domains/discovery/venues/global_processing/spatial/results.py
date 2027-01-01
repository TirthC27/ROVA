"""Compose the per-destination SpatialResult (stored as JSON), read it back, and export the global datasets."""

from __future__ import annotations

import dataclasses
import json
import uuid
from collections.abc import AsyncIterator, Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.discovery.venues.global_processing import guard, versioning
from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from app.domains.discovery.venues.global_processing.results import GeoIssue, SpatialResult
from app.domains.discovery.venues.global_processing.spatial import readiness, sql

PAGE = 10_000
_ORDER = ("INSUFFICIENT_EVIDENCE", "LOW", "MEDIUM", "HIGH")


def compose(
    f: dict, candidates: list[dict], parent: dict | None, children: int, group: tuple[str, str | None] | None
) -> SpatialResult:
    did = f["id"]
    issues, correction = readiness.geography_issues(f)
    kind = readiness.boundary_class(f)
    state, estimated, radius, uses, reason = readiness.geofence(f, issues)
    out = SpatialResult(
        issues=issues,
        boundary_class=kind,
        geometry_type=f["geometry_type"],
        geometry_valid=f["valid"],
        geofence_state=state,
        geofence_estimated=estimated,
        suggested_radius_m=radius,
        geofence_uses=uses,
    )

    def add(dimension, value, rule, source, evidence="", confidence="INSUFFICIENT_EVIDENCE", action="none",  # noqa: ANN001
            conflicting=()):  # fmt: skip
        out.assessments.append(
            Assessment(
                destination_id=did,
                dimension=dimension,
                value=value,
                rule_id=rule,
                evidence_source=source,
                evidence=evidence,
                confidence=Confidence(confidence),
                action=Action(action),
                conflicting=tuple(conflicting),
            )  # fmt: skip
        )

    worst = next((a for a in ("invalidate", "review") if any(i.action == a for i in issues)), "none")
    if worst == "none":
        # Passing the checks is not proof of correctness: MEDIUM with a mapped country, LOW without one.
        add(Dimension.GEOGRAPHY, "passed_checks", "geography.checks", "destinations.location,places.boundary",
            confidence="MEDIUM" if f["claimed_mapped"] else "LOW")  # fmt: skip
    else:
        flagged = [i for i in issues if i.action == worst]
        add(Dimension.GEOGRAPHY, "invalid" if worst == "invalidate" else "issues", f"geography.{flagged[0].issue_code}",
            "destinations.location,places.boundary", ";".join(i.issue_code for i in flagged),
            max((i.confidence for i in flagged), key=_ORDER.index), worst,
            (f"proposed_correction={correction}",) if correction else ())  # fmt: skip
    bad_geometry = f["geometry_type"] is not None and (f["empty"] or not f["valid"])
    add(Dimension.BOUNDARY, "invalid_geometry" if bad_geometry else kind, f"boundary.{kind}",
        "destinations.boundary", f"geofence={state};reason={reason}",
        "HIGH" if bad_geometry or kind in ("point_only", "missing") else "MEDIUM",
        "review" if bad_geometry else "enrich" if kind in ("point_only", "missing") else "none")  # fmt: skip

    likely = [c for c in candidates if c["tier"] == "likely"]
    best = min(likely or candidates, key=lambda c: (-_ORDER.index(c["confidence"]), c["candidate_id"]), default=None)
    if best is None:
        add(Dimension.DUPLICATE, "no_candidate", "duplicate.none", "destinations", confidence="MEDIUM")
    else:
        out.duplicate_tier = "likely" if likely else "review"
        if group:
            out.duplicate_group_id = group[0]
            out.proposed_canonical_id = None if group[1] is None else uuid.UUID(group[1])
        add(Dimension.DUPLICATE, "likely_duplicate" if likely else "possible_duplicate",
            f"duplicate.{out.duplicate_tier}", "destinations,destination_osm_refs",
            f"{best['candidate_id']};candidates={len(candidates)}", best["confidence"],
            "resolve_duplicate" if likely else "review", best["conflicting"])  # fmt: skip

    if parent:
        reviewed = parent["relationship"] == "reviewed_parent_child"
        if not reviewed:
            out.parent_candidate_id = parent["parent"]
        add(Dimension.PARENT_CHILD, "reviewed_child" if reviewed else "child_candidate",
            f"parent_child.{parent['relationship']}",
            "destination_duplicate_reviews" if reviewed else "destinations.boundary",
            f"parent={parent['parent']}", parent["confidence"])  # fmt: skip
    elif children:
        add(Dimension.PARENT_CHILD, "parent_candidate", "parent_child.has_children", "destinations.boundary",
            f"children={children}", "LOW")  # fmt: skip
    else:
        add(Dimension.PARENT_CHILD, "no_candidate", "parent_child.none", "destinations.boundary", confidence="LOW")
    return out


def dumps(result: SpatialResult) -> str:
    return json.dumps(dataclasses.asdict(result), default=str, sort_keys=True, separators=(",", ":"))


def loads(value: str) -> SpatialResult:
    data = json.loads(value)
    data["issues"] = [GeoIssue(**i) for i in data["issues"]]
    data["assessments"] = [
        Assessment(
            **a
            | {
                "destination_id": uuid.UUID(a["destination_id"]),
                "dimension": Dimension(a["dimension"]),
                "confidence": Confidence(a["confidence"]),
                "action": Action(a["action"]),
                "conflicting": tuple(a["conflicting"]),
            }
        )
        for a in data["assessments"]
    ]
    for key in ("proposed_canonical_id", "parent_candidate_id"):
        data[key] = None if data[key] is None else uuid.UUID(data[key])
    return SpatialResult(**data)


async def assemble(conn: AsyncConnection, schema: str) -> int:
    from app.domains.discovery.venues.global_processing.spatial.build import copy

    def q(statement: str):  # noqa: ANN202
        return text(statement.format(s=schema))

    candidates: dict[uuid.UUID, list[dict]] = {}
    for c in (await conn.execute(q("SELECT candidate_id, a, b, tier, confidence, conflicting FROM {s}.sp_candidate"))
              ).mappings():  # fmt: skip
        for did in (c["a"], c["b"]):
            candidates.setdefault(did, []).append(dict(c))
    groups = {}
    for gid, members, best in await conn.execute(q("SELECT group_id, members, canonical FROM {s}.sp_group")):
        groups.update({uuid.UUID(m): (gid, best) for m in members})
    parents = {r["child"]: dict(r) for r in (await conn.execute(q("SELECT * FROM {s}.sp_parent"))).mappings()}
    children: dict[uuid.UUID, int] = {}
    for p in parents.values():
        children[p["parent"]] = children.get(p["parent"], 0) + 1
    after, total = None, 0
    while page := (await conn.execute(q(sql.FACTS), {"after": after, "n": PAGE})).mappings().all():
        rows = [
            (f["id"], dumps(compose(dict(f), candidates.get(f["id"], []), parents.get(f["id"]),
                                    children.get(f["id"], 0), groups.get(f["id"]))))
            for f in page
        ]  # fmt: skip
        await copy(conn, schema, "sp_result", ("id", "result"), rows)
        after, total = page[-1]["id"], total + len(page)
    return total


async def load(conn: AsyncConnection, schema: str, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, SpatialResult]:
    statement = text(f"SELECT id, result FROM {guard.check_schema(schema)}.sp_result WHERE id = ANY(:ids)")  # noqa: S608
    return {did: loads(value) for did, value in await conn.execute(statement, {"ids": list(ids)})}


_EXPORT = {
    "duplicate_candidates": (
        "SELECT candidate_id, group_id, a::text AS first_destination_id, b::text AS second_destination_id, "
        "cc AS country_code, tier, confidence, matching AS matching_evidence, conflicting AS conflicting_evidence, "
        "point_m, edge_m, overlap AS overlap_ratio, true AS review_required FROM {s}.sp_candidate ORDER BY a, b"
    ),
    "duplicate_groups": (
        "SELECT group_id, members AS member_ids, cardinality(members) AS size, "
        "canonical AS proposed_canonical_destination_id, confidence, true AS review_required "
        "FROM {s}.sp_group ORDER BY group_id"
    ),
    "parent_child": (
        "SELECT parent::text AS parent_destination_id, child::text AS child_destination_id, cc AS country_code, "
        "relationship, confidence, evidence FROM {s}.sp_parent ORDER BY child"
    ),
}


async def export_rows(conn: AsyncConnection, schema: str, dataset: str) -> AsyncIterator[dict]:
    statement = text(_EXPORT[dataset].format(s=guard.check_schema(schema)))
    version = versioning.rule_version()
    result = await conn.stream(statement)
    async for row in result.mappings():
        yield dict(row) | {"rule_version": version}
