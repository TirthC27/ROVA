"""What each stage returns for one destination. Within a dimension the first assessment is the headline value."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from app.domains.discovery.venues.global_processing.assessment import Assessment


@dataclass(kw_only=True)
class IdentityResult:  # Lane A, spec 13
    assessments: list[Assessment] = field(default_factory=list)


@dataclass(kw_only=True)
class SemanticResult:  # Lane B, spec 14-18 and 23-26
    normalised_name: str | None = None  # matching key; never shown to users
    proposed_display_name: str | None = None  # None: no change proposed
    name_flags: list[str] = field(default_factory=list)
    name_scripts: list[str] = field(default_factory=list)
    primary_type: str = "unknown"  # taxonomy code of spec 15
    secondary_types: list[str] = field(default_factory=list)
    classification_rule_id: str = ""
    classification_confidence: str = "INSUFFICIENT_EVIDENCE"
    tourism_relevance: str = "unknown"
    visitor_suitability: str = "unknown"
    access_restriction: str = "unknown"
    residential_class: str | None = None  # spec 17 value when residential evidence exists
    hours_state: str = "unknown"
    # Filled by finalize(), after spatial results are known:
    content_state: str = "insufficient_data"
    content_missing: list[str] = field(default_factory=list)
    enrichment_priority: int | None = None  # 1 = highest
    crowd_readiness: str = "insufficient_evidence"
    crowd_reasons: list[str] = field(default_factory=list)
    sensitive: bool = False
    assessments: list[Assessment] = field(default_factory=list)


@dataclass(frozen=True, kw_only=True)
class GeoIssue:
    issue_code: str
    evidence: str = ""
    confidence: str = "INSUFFICIENT_EVIDENCE"
    action: str = "review"


@dataclass(kw_only=True)
class SpatialResult:  # Lane C, spec 19-22
    issues: list[GeoIssue] = field(default_factory=list)
    boundary_class: str = "missing"  # mapped | associated | point_only | missing
    geometry_type: str | None = None
    geometry_valid: bool | None = None  # None: no boundary to check
    geofence_state: str = "review_required"
    geofence_estimated: bool = False
    suggested_radius_m: int | None = None  # only ever an estimate
    geofence_uses: dict[str, str] = field(default_factory=dict)  # keys: schema.GEOFENCE_USES
    duplicate_group_id: str | None = None
    duplicate_tier: str | None = None  # likely | review (strongest pair)
    proposed_canonical_id: uuid.UUID | None = None
    parent_candidate_id: uuid.UUID | None = None
    assessments: list[Assessment] = field(default_factory=list)  # geography, boundary, duplicate, parent_child
