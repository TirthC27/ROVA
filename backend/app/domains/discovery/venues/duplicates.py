"""Duplicate, parent/child and source-identity candidates for human review (T05). Read-only: nothing is merged,
deactivated or deleted, and no boundary is changed.

Names use the importer's `name_key` and category compatibility (`venue_rules.yaml` `dedup`). Proximity is judged
both between representative points and between boundary edges: two records of one beach can have edges 9 m apart
and points 2.2 km apart. The distances below only select pairs for review (regional audit,
DUPLICATION_AUDIT.md section 2); they are not geofences and merge nothing.
"""

from __future__ import annotations

import re
import uuid
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.discovery.venues.classify import name_key
from app.domains.discovery.venues.config import Rules, rules

REVIEW_RADIUS_M = 1000  # same name further apart than this is treated as another place
SIMILAR_SPELLING_RATIO = 0.85
# One destination is compared with every active one this close to its point or boundary.
NEIGHBOUR_RADIUS_M = 25_000


@dataclass(frozen=True, slots=True)
class Names:
    full: frozenset[str]  # name keys
    weak: frozenset[frozenset[str]]  # token sets without category nouns

    @property
    def tokens(self) -> frozenset[str]:
        return frozenset().union(*self.weak)


def names_of(values: Iterable[str | None], r: Rules) -> Names:
    """Keys of every name of a destination. A name made of category nouns only ("Park") identifies nothing."""
    full: set[str] = set()
    weak: set[frozenset[str]] = set()
    for value in values:
        key = name_key(value, r.stopwords) if value else None
        if key and (specific := frozenset(key.split()) - r.generic_words):
            full.add(key)
            weak.add(specific)
    return Names(frozenset(full), frozenset(weak))


def similar_spelling(a: Names, b: Names) -> bool:
    return any(
        re.findall(r"\d+", x) == re.findall(r"\d+", y) and SequenceMatcher(None, x, y).ratio() >= SIMILAR_SPELLING_RATIO
        for x in a.full
        for y in b.full
    )


@dataclass(frozen=True, slots=True)
class Pair:
    """Measurements of two destinations. `edge_m` is the distance between their boundaries (the point stands in for
    a missing boundary); `a_holds_b` means b's point lies in a's boundary."""

    compatible: bool
    same_category: bool
    point_m: float
    edge_m: float
    overlap: float | None  # shared area / smaller area, when both have a boundary
    a_holds_b: bool
    b_holds_a: bool
    area_a: float | None
    area_b: float | None


def classify_pair(a: Names, b: Names, p: Pair, r: Rules | None = None) -> tuple[str, str | None] | None:
    """(tier, child) for a pair that needs review, else None. Tier: `likely`, `review` or `parent_child` (then child
    is "a" or "b")."""
    r = r or rules()
    near = min(p.point_m, p.edge_m)
    same_full = bool(a.full & b.full)
    if same_full and p.compatible and (near <= r.cross_source_radius_m or (p.overlap or 0) >= r.polygon_overlap_ratio):
        return "likely", None
    if (p.a_holds_b or p.b_holds_a) and a.tokens & b.tokens and not (same_full and near <= r.point_merge_radius_m):
        if p.a_holds_b and p.b_holds_a:
            return "parent_child", "a" if (p.area_a or 0) < (p.area_b or 0) else "b"
        return "parent_child", "b" if p.a_holds_b else "a"
    if same_full:
        if near <= r.point_merge_radius_m:
            return "likely", None
        return ("review", None) if near <= REVIEW_RADIUS_M else None
    if a.weak & b.weak:
        if p.same_category and near <= r.point_merge_radius_m:
            return "likely", None
        return ("review", None) if near <= REVIEW_RADIUS_M else None
    if near <= r.cross_source_radius_m and similar_spelling(a, b):
        return ("likely", None) if near <= r.point_merge_radius_m else ("review", None)
    return None


@dataclass(frozen=True, slots=True)
class Candidate:
    first: uuid.UUID  # first < second
    second: uuid.UUID
    tier: str
    child: uuid.UUID | None
    point_m: float
    edge_m: float
    overlap: float | None

    @property
    def evidence(self) -> dict[str, Any]:
        """Stored with the review record: measurements and ids only."""
        return {
            "kind": "parent_child" if self.tier == "parent_child" else "duplicate",
            "tier": self.tier,
            "child": str(self.child) if self.child else None,
            "point_m": round(self.point_m),
            "edge_m": round(self.edge_m),
            "overlap_ratio": None if self.overlap is None else round(self.overlap, 2),
        }


_COLUMNS = "d.id, d.name, d.alt_names, d.localized_names, d.category"
_SCOPE_SQL = text(f"""
    SELECT {_COLUMNS} FROM destinations d
    WHERE d.status = 'active' AND (CAST(:cc AS text) IS NULL OR d.country_code = :cc)
      AND (CAST(:region AS text) IS NULL OR d.admin_region = :region)
""")  # noqa: S608 - module constants only; values are bound
_NEIGHBOURS_SQL = text(f"""
    SELECT {_COLUMNS} FROM destinations t
    JOIN destinations d ON ST_DWithin(d.location, coalesce(t.boundary, t.location), :radius)
    WHERE t.id = :focus AND (d.status = 'active' OR d.id = t.id)
""")  # noqa: S608
# Pairs close enough for a related or similar name to matter, and pairs where a boundary contains the other's point
# (the `location` index serves both).
_SPATIAL_PAIRS_SQL = text("""
    SELECT a.id, b.id FROM destinations a JOIN destinations b ON ST_DWithin(b.location, a.location, :radius)
    WHERE a.id < b.id AND a.id = ANY(:ids) AND b.id = ANY(:ids)
      AND (CAST(:focus AS uuid) IS NULL OR a.id = :focus OR b.id = :focus)
    UNION
    SELECT least(p.id, c.id), greatest(p.id, c.id)
    FROM destinations p JOIN destinations c ON ST_DWithin(c.location, p.boundary, 0)
    WHERE p.boundary IS NOT NULL AND p.id <> c.id AND p.id = ANY(:ids) AND c.id = ANY(:ids)
      AND (CAST(:focus AS uuid) IS NULL OR p.id = :focus OR c.id = :focus)
""")
_MEASURE_SQL = text("""
    SELECT x.id, y.id,
           ST_Distance(x.location, y.location),
           ST_Distance(coalesce(x.boundary, x.location), coalesce(y.boundary, y.location)),
           CASE WHEN ST_IsValid(CAST(x.boundary AS geometry)) AND ST_IsValid(CAST(y.boundary AS geometry)) THEN
             ST_Area(CAST(ST_Intersection(CAST(x.boundary AS geometry), CAST(y.boundary AS geometry)) AS geography))
             / nullif(least(ST_Area(x.boundary), ST_Area(y.boundary)), 0) END,
           coalesce(ST_DWithin(y.location, x.boundary, 0), false),
           coalesce(ST_DWithin(x.location, y.boundary, 0), false),
           ST_Area(x.boundary), ST_Area(y.boundary)
    FROM unnest(CAST(:a AS uuid[]), CAST(:b AS uuid[])) AS pair(a, b)
    JOIN destinations x ON x.id = pair.a
    JOIN destinations y ON y.id = pair.b
""")


async def find_candidates(
    session: AsyncSession,
    *,
    focus: uuid.UUID | None = None,
    country: str | None = None,
    admin_region: str | None = None,
) -> list[Candidate]:
    """Candidate pairs among active destinations: of one destination (`focus`), or of a country/region."""
    r = rules()
    if focus is not None:
        result = await session.execute(_NEIGHBOURS_SQL, {"focus": focus, "radius": NEIGHBOUR_RADIUS_M})
    else:
        result = await session.execute(_SCOPE_SQL, {"cc": country, "region": admin_region})
    names: dict[uuid.UUID, Names] = {}
    category: dict[uuid.UUID, str] = {}
    for did, name, alt, localized, cat in result:
        names[did] = names_of([name, *(alt or []), *(localized or {}).values()], r)
        category[did] = cat
    if len(names) < 2:
        return []

    # Same name, at any distance: edges can be close while points are far apart.
    by_key: defaultdict[object, set[uuid.UUID]] = defaultdict(set)
    for did, n in names.items():
        for key in (*n.full, *n.weak):
            by_key[key].add(did)
    pairs: set[tuple[uuid.UUID, uuid.UUID]] = set()
    for ids in by_key.values():
        if focus is None:
            ordered = sorted(ids)
            pairs.update((x, y) for i, x in enumerate(ordered) for y in ordered[i + 1 :])
        elif focus in ids:
            pairs.update(tuple(sorted((focus, other))) for other in ids - {focus})
    near = await session.execute(
        _SPATIAL_PAIRS_SQL, {"ids": list(names), "focus": focus, "radius": r.cross_source_radius_m}
    )
    for a, b in near:
        if names[a].tokens & names[b].tokens or similar_spelling(names[a], names[b]):
            pairs.add((a, b))
    if not pairs:
        return []

    ordered_pairs = sorted(pairs)
    measured = await session.execute(
        _MEASURE_SQL, {"a": [p[0] for p in ordered_pairs], "b": [p[1] for p in ordered_pairs]}
    )
    compatible = r.compatible_pairs()
    out: list[Candidate] = []
    for a, b, point_m, edge_m, overlap, a_holds_b, b_holds_a, area_a, area_b in measured:
        ca, cb = category[a], category[b]
        same = ca == cb
        pair = Pair(
            same or (ca, cb) in compatible, same, point_m, edge_m, overlap, a_holds_b, b_holds_a, area_a, area_b
        )
        if found := classify_pair(names[a], names[b], pair, r):
            tier, child = found
            child_id = None if child is None else (a if child == "a" else b)
            out.append(Candidate(a, b, tier, child_id, point_m, edge_m, overlap))
    return sorted(out, key=lambda c: (c.first, c.second))


# Every OSM object an active destination claims: its own columns, an OSM-style source_ref, or `destination_osm_refs`.
_IDENTITY_SQL = text("""
    WITH claims AS (
        SELECT id AS destination_id, osm_type || '/' || osm_id AS ref FROM destinations
        WHERE status = 'active' AND osm_type IS NOT NULL AND osm_id IS NOT NULL
        UNION
        SELECT id, source_ref FROM destinations
        WHERE status = 'active' AND source_ref ~ '^(node|way|relation)/[0-9]+$'
        UNION
        SELECT r.destination_id, r.osm_type || '/' || r.osm_id FROM destination_osm_refs r
        JOIN destinations d ON d.id = r.destination_id WHERE d.status = 'active'
    )
    SELECT ref, array_agg(destination_id ORDER BY destination_id) FROM claims
    GROUP BY ref
    HAVING count(*) > 1 AND (CAST(:focus AS uuid) IS NULL OR bool_or(destination_id = :focus))
    ORDER BY ref
""")


async def identity_conflicts(
    session: AsyncSession, focus: uuid.UUID | None = None
) -> list[tuple[str, list[uuid.UUID]]]:
    """OSM objects claimed by more than one active destination, as (`type/id`, destination ids)."""
    return [(ref, list(ids)) for ref, ids in await session.execute(_IDENTITY_SQL, {"focus": focus})]
