"""Spec 21: judge candidate pairs with the existing ROVA duplicate rules, then group without chaining. Pure."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from app.domains.discovery.venues.config import Rules, rules
from app.domains.discovery.venues.duplicates import Names, Pair, classify_pair
from app.domains.discovery.venues.global_processing.spatial.rules import spatial_rules


@dataclass(frozen=True, slots=True, kw_only=True)
class Side:
    id: uuid.UUID
    names: Names
    category: str
    subcategory: str | None = None
    website: str | None = None  # normalised; only compared, never emitted
    # Canonical suggestion: (has manual decision, has boundary, area, has website, number of names)
    rank: tuple = (False, False, 0.0, False, 0)


@dataclass(slots=True, kw_only=True)
class Candidate:
    first: uuid.UUID  # first < second
    second: uuid.UUID
    tier: str  # likely | review
    confidence: str  # HIGH | MEDIUM | LOW
    matching: dict
    conflicting: list[str] = field(default_factory=list)
    point_m: float
    edge_m: float
    overlap: float | None

    @property
    def strength(self) -> tuple:
        order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}[self.confidence]
        return (order, min(self.point_m, self.edge_m), str(self.first), str(self.second))


_ROMAN = frozenset({"ii", "iii", "iv", "vi", "vii", "viii", "ix", "xi", "xii"})


def _designators(names: Names) -> set[str]:
    """Numbers and letters that tell sibling features apart: "Gate 1" and "Gate 2", "Stone (A)" and "Stone (B)"."""
    return {t for t in names.tokens if t.isdigit() or t in _ROMAN or (len(t) == 1 and t.isascii() and t.isalpha())}


def _hash(prefix: str, ids: Iterable[uuid.UUID]) -> str:
    return prefix + hashlib.sha256(",".join(sorted(map(str, ids))).encode()).hexdigest()[:16]


def candidate_id(a: uuid.UUID, b: uuid.UUID) -> str:
    return _hash("dc-", (a, b))


def group_id(members: Iterable[uuid.UUID]) -> str:
    return _hash("dg-", members)


def judge(
    a: Side,
    b: Side,
    *,
    point_m: float,
    edge_m: float,
    overlap: float | None,
    a_holds_b: bool,
    b_holds_a: bool,
    area_a: float | None,
    area_b: float | None,
    common_name: bool = False,
    shared_source: bool = False,
    identical_geometry: bool = False,
    r: Rules | None = None,
) -> Candidate | None:
    """One pair (a.id < b.id), or None when it is not a duplicate candidate (parent/child pairs included)."""
    r = r or rules()
    same_category = a.category == b.category
    compatible = same_category or (a.category, b.category) in r.compatible_pairs()
    pair = Pair(compatible, same_category, point_m, edge_m, overlap, a_holds_b, b_holds_a, area_a, area_b)
    near = min(point_m, edge_m)
    same_name = bool(a.names.full & b.names.full)
    same_site = bool(a.website and a.website == b.website)
    found = classify_pair(a.names, b.names, pair, r)
    if found and found[0] == "parent_child":
        if not shared_source:
            return None
        found = None
    if shared_source:
        tier = "likely"
    elif found:
        tier = found[0]
    elif compatible and near <= r.cross_source_radius_m and (same_site or identical_geometry):
        tier = "review"  # names differ (other language or script): shared evidence, not enough to group
    else:
        return None

    conflicting = []
    if not compatible:
        conflicting.append("incompatible_category")
    if a.subcategory and b.subcategory and a.subcategory != b.subcategory:
        conflicting.append("different_subcategory")
    if a.website and b.website and not same_site:
        conflicting.append("different_website")
    one, other = _designators(a.names), _designators(b.names)
    if one and other and one != other and not (shared_source or identical_geometry):
        conflicting.append("different_designator")
        tier = "review"
    if common_name and not shared_source:
        # A name many destinations carry identifies nothing by itself: without shared geometry the pair is only a
        # question for review, however close (adjacent archaeological features, playgrounds, land parcels).
        conflicting.append("common_name")
        if near > r.cross_source_radius_m:
            return None
        if not (identical_geometry or (overlap or 0) >= r.polygon_overlap_ratio):
            tier = "review"
    # Boundary proximity reaches pairs far beyond the scope in which similar spelling was a rule: neighbouring areas
    # with near-identical names ("East ..." and "West ...") are only a question for review.
    if (
        tier == "likely"
        and not (same_name or a.names.weak & b.names.weak or shared_source or identical_geometry)
        and (overlap or 0) < r.polygon_overlap_ratio
        and point_m > r.cross_source_radius_m
    ):
        tier = "review"
    if tier == "likely" and not shared_source and {"different_subcategory", "different_website"} & set(conflicting):
        tier = "review"

    strong = near <= r.point_merge_radius_m or (overlap or 0) >= r.polygon_overlap_ratio
    if tier == "review":
        confidence = "LOW"
    elif shared_source or (same_name and same_category and strong and not conflicting):
        confidence = "HIGH"
    else:
        confidence = "MEDIUM"
    matching = {
        "same_name_key": same_name,
        "same_category": same_category,
        "compatible_category": compatible,
        "shared_source_ref": shared_source,
        "shared_website": same_site,
        "identical_geometry": identical_geometry,
        "boundary_proximity": edge_m < point_m,
    }
    return Candidate(
        first=a.id, second=b.id, tier=tier, confidence=confidence, matching=matching, conflicting=conflicting,
        point_m=point_m, edge_m=edge_m, overlap=overlap,
    )  # fmt: skip


def cap(candidates: Iterable[Candidate], limit: int | None = None) -> tuple[list[Candidate], int]:
    """At most `limit` candidates per destination, strongest first. Returns (kept, number dropped)."""
    limit = limit or spatial_rules()["duplicates"]["max_candidates_per_destination"]
    count: dict[uuid.UUID, int] = {}
    kept, dropped = [], 0
    for c in sorted(candidates, key=lambda c: c.strength):
        if count.get(c.first, 0) >= limit or count.get(c.second, 0) >= limit:
            dropped += 1
            continue
        count[c.first] = count.get(c.first, 0) + 1
        count[c.second] = count.get(c.second, 0) + 1
        kept.append(c)
    return sorted(kept, key=lambda c: (c.first, c.second)), dropped


def groups(candidates: Iterable[Candidate]) -> list[list[uuid.UUID]]:
    """Groups of `likely` pairs in which every pair is itself likely: A~B and B~C never put A with C."""
    likely = sorted((c for c in candidates if c.tier == "likely"), key=lambda c: c.strength)
    linked = {frozenset((c.first, c.second)) for c in likely}
    member_of: dict[uuid.UUID, set[uuid.UUID]] = {}
    for c in likely:
        x, y = member_of.setdefault(c.first, {c.first}), member_of.setdefault(c.second, {c.second})
        if x is not y and all(frozenset((i, j)) in linked for i in x for j in y):
            x |= y
            for i in y:
                member_of[i] = x
    unique = {id(g): g for g in member_of.values() if len(g) > 1}
    return sorted(sorted(g) for g in unique.values())


def canonical(members: list[uuid.UUID], rank: Mapping[uuid.UUID, tuple]) -> uuid.UUID | None:
    """The one member that ranks strictly above all others, else None (no suggestion)."""
    best = max(rank[m] for m in members)
    top = [m for m in members if rank[m] == best]
    return top[0] if len(top) == 1 else None
