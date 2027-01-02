"""The per-dimension assessment record (spec 27 and 28)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum


class Dimension(StrEnum):
    IDENTITY = "identity_integrity"
    NAME = "name_quality"
    CATEGORY = "category_quality"
    TOURISM = "tourism_relevance"
    VISITOR = "visitor_suitability"
    ACCESS = "access_confidence"
    GEOGRAPHY = "geographic_quality"
    BOUNDARY = "boundary_quality"
    DUPLICATE = "duplicate_risk"
    PARENT_CHILD = "parent_child_risk"
    OPERATIONAL = "operational_information"
    CONTENT = "content_completeness"
    CROWD = "crowd_readiness"
    PUBLICATION = "publication_readiness"


class Confidence(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INSUFFICIENT = "INSUFFICIENT_EVIDENCE"


class Action(StrEnum):
    NONE = "none"
    ENRICH = "enrich"  # missing optional data; never changes the outcome
    REVIEW = "review"
    RESOLVE_DUPLICATE = "resolve_duplicate"
    RESTRICT = "restrict"  # only with HIGH confidence (affirmative evidence)
    INVALIDATE = "invalidate"  # the record is unusable or corrupt


@dataclass(frozen=True, slots=True, kw_only=True)
class Assessment:
    """`evidence` is a value or safe reference: never a venue name, coordinate or personal data. Missing evidence
    uses confidence INSUFFICIENT and a value such as `unknown`, never a value that reads as a pass or a negative."""

    destination_id: uuid.UUID
    dimension: Dimension
    value: str
    rule_id: str  # "<area>.<name>", e.g. "name.placeholder"
    evidence_source: str  # column or table, e.g. "destinations.category"
    evidence: str = ""
    confidence: Confidence = Confidence.INSUFFICIENT
    action: Action = Action.NONE
    conflicting: tuple[str, ...] = ()
    rule_version: str = ""  # filled by pipeline.process_chunk
