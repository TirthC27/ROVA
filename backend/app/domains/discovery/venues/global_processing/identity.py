"""Lane A (spec 13): identity integrity. Conflicting OSM claims follow duplicates.identity_conflicts: a `type/id`
claimed by more than one active destination through osm_type/osm_id, source_ref or destination_osm_refs. Several
references of one destination are a valid relationship, never a duplicate. Nothing is deleted or changed."""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.discovery.venues.global_processing import guard
from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.results import IdentityResult

_OSM_REF = re.compile(r"^(node|way|relation)/[0-9]+$")


async def build(conn: AsyncConnection, schema: str) -> dict:
    """Catalogue-wide checks (source references claimed twice, orphaned mappings) stored in `schema`."""
    s = guard.check_schema(schema)
    for sql in (
        f"CREATE SCHEMA IF NOT EXISTS {s}",
        f"DROP TABLE IF EXISTS {s}.identity_conflicts",
        f"""CREATE TABLE {s}.identity_conflicts AS
            WITH claims AS (
                SELECT id AS destination_id, osm_type || '/' || osm_id AS ref FROM public.destinations
                WHERE status = 'active' AND osm_type IS NOT NULL AND osm_id IS NOT NULL
                UNION
                SELECT id, source_ref FROM public.destinations
                WHERE status = 'active' AND source_ref ~ '^(node|way|relation)/[0-9]+$'
                UNION
                SELECT r.destination_id, r.osm_type || '/' || r.osm_id FROM public.destination_osm_refs r
                JOIN public.destinations d ON d.id = r.destination_id WHERE d.status = 'active'
            ), shared AS (
                SELECT ref, array_agg(destination_id ORDER BY destination_id) AS ids FROM claims
                GROUP BY ref HAVING count(*) > 1
            )
            SELECT u.id AS destination_id, 'osm_ref' AS kind, shared.ref, array_remove(shared.ids, u.id) AS others
            FROM shared CROSS JOIN LATERAL unnest(shared.ids) AS u(id)""",
        f"""INSERT INTO {s}.identity_conflicts
            WITH shared AS (
                SELECT besttime_venue_id AS ref, array_agg(destination_id ORDER BY destination_id) AS ids
                FROM public.besttime_venue_mappings WHERE besttime_venue_id IS NOT NULL
                GROUP BY besttime_venue_id HAVING count(*) > 1
            )
            SELECT u.id, 'provider_venue', shared.ref, array_remove(shared.ids, u.id)
            FROM shared CROSS JOIN LATERAL unnest(shared.ids) AS u(id)""",
        f"CREATE INDEX ON {s}.identity_conflicts (destination_id)",
    ):
        await conn.execute(text(sql))
    stats = await conn.execute(
        text(f"""SELECT
            (SELECT count(DISTINCT ref) FROM {s}.identity_conflicts WHERE kind = 'osm_ref'),
            (SELECT count(DISTINCT destination_id) FROM {s}.identity_conflicts WHERE kind = 'osm_ref'),
            (SELECT count(DISTINCT ref) FROM {s}.identity_conflicts WHERE kind = 'provider_venue'),
            (SELECT count(*) FROM public.destination_osm_refs r
             WHERE NOT EXISTS (SELECT 1 FROM public.destinations d WHERE d.id = r.destination_id)),
            (SELECT count(*) FROM public.besttime_venue_mappings m
             WHERE NOT EXISTS (SELECT 1 FROM public.destinations d WHERE d.id = m.destination_id))""")
    )
    keys = (
        "conflicting_osm_refs",
        "destinations_with_conflicting_refs",
        "shared_provider_venues",
        "orphaned_osm_refs",
        "orphaned_provider_mappings",
    )
    return dict(zip(keys, stats.one(), strict=True))


def assess(r: InputRecord, conflicts: Sequence[tuple[str, Sequence[uuid.UUID]]] = ()) -> IdentityResult:
    """Findings of one record, most severe first. `conflicts` are (kind, other destination ids)."""
    found: list[Assessment] = []

    def add(value, rule, source, action=Action.NONE, evidence="", conflicting=(), confidence=Confidence.HIGH):
        found.append(
            Assessment(
                destination_id=r.id,
                dimension=Dimension.IDENTITY,
                value=value,
                rule_id=f"identity.{rule}",
                evidence_source=source,
                evidence=evidence,
                confidence=confidence,
                action=action,
                conflicting=conflicting,
            )
        )

    if r.id.int == 0:
        add("invalid_identifier", "nil_uuid", "destinations.id", Action.INVALIDATE)
    for kind, others in conflicts:
        table = "destination_osm_refs" if kind == "osm_ref" else "besttime_venue_mappings"
        add(
            "conflicting_source_claim",
            "osm_claimed_twice" if kind == "osm_ref" else "provider_venue_shared",
            table,
            Action.REVIEW,
            f"claimants={len(others) + 1}",
            tuple(sorted(str(o) for o in others)),
        )
    if not (r.source_ref or "").strip() or not r.source_key:
        add("missing_source_reference", "missing_source", "destinations.source_ref", Action.REVIEW)

    has_osm = r.osm_type is not None and r.osm_id is not None
    own = f"{r.osm_type}/{r.osm_id}" if has_osm else None
    primaries = [ref.rsplit(":", 1)[0] for ref in r.osm_refs if ref.endswith(":primary")]
    problems = []
    if (r.osm_type is None) != (r.osm_id is None):
        problems.append("partial_osm_identity")
    if len(primaries) > 1:
        problems.append("several_primary_refs")
    if own and _OSM_REF.match(r.source_ref or "") and r.source_ref != own:
        problems.append("source_ref_differs_from_osm_identity")
    if own and primaries and own not in primaries:
        problems.append("primary_ref_differs_from_osm_identity")
    if problems:
        add(
            "inconsistent_source_reference",
            "inconsistent_source",
            "destinations.osm_id",
            Action.REVIEW,
            ",".join(problems),
        )
    if (r.source_key or "").startswith("osm") and not has_osm and not r.osm_refs:
        add("missing_source_reference", "missing_osm_reference", "destinations.osm_id", Action.REVIEW)

    if not found:
        if len(r.osm_refs) > 1:
            add("consistent_multiple_refs", "multiple_refs", "destination_osm_refs", evidence=f"refs={len(r.osm_refs)}")
        else:
            add("consistent", "consistent", "destinations.source_ref")
    if r.place_id is None:
        add("missing_place_reference", "missing_place", "destinations.place_id", Action.ENRICH)
    return IdentityResult(assessments=found)


async def load(conn: AsyncConnection, schema: str, records: Sequence[InputRecord]) -> dict[uuid.UUID, IdentityResult]:
    """One IDENTITY assessment at least per record."""
    s = guard.check_schema(schema)
    rows = await conn.execute(
        text(f"""SELECT destination_id, kind, others FROM {s}.identity_conflicts
                 WHERE destination_id = ANY(CAST(:ids AS uuid[])) ORDER BY destination_id, kind, ref"""),
        {"ids": [str(r.id) for r in records]},
    )
    conflicts: dict[uuid.UUID, list] = {}
    for destination_id, kind, others in rows:
        conflicts.setdefault(destination_id, []).append((kind, others))
    return {r.id: assess(r, conflicts.get(r.id, ())) for r in records}
