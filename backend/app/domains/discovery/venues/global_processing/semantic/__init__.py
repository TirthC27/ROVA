"""Lane B (spec 14-18, 23-26): names, taxonomy, suitability, access, hours, content, crowd readiness.

Pure functions of an InputRecord: no database, no network. Both functions are deterministic.
Assessments returned: NAME, CATEGORY, TOURISM, VISITOR, ACCESS, OPERATIONAL from `assess`;
CONTENT and CROWD from `finalize`. The first assessment of a dimension is its headline.
"""

from __future__ import annotations

from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.results import SemanticResult, SpatialResult
from app.domains.discovery.venues.global_processing.semantic import access, hours, names, readiness, taxonomy


def assess(record: InputRecord) -> SemanticResult:
    name = names.check(record)
    kind = taxonomy.classify(record, name.folded)
    visit = access.assess(record, name.folded, kind.relevance)
    lifecycle = next((a.rule_id for a in visit.assessments if a.rule_id.startswith("lifecycle.")), None)
    hours_state, hours_found = hours.assess(record, lifecycle)
    secondary = list(kind.secondary)
    if visit.residential_class in ("suspected_private_residence", "unknown_accessibility"):
        secondary.append("residential_candidate")
    if visit.restriction == "restricted":
        secondary.append("private_restricted")
    return SemanticResult(
        normalised_name=name.normalised,
        proposed_display_name=name.proposed,
        name_flags=name.flags,
        name_scripts=name.scripts,
        primary_type=kind.primary,
        secondary_types=secondary,
        classification_rule_id=kind.rule_id,
        classification_confidence=kind.confidence.value,
        tourism_relevance=kind.relevance,
        visitor_suitability=visit.suitability,
        access_restriction=visit.restriction,
        residential_class=visit.residential_class,
        hours_state=hours_state,
        assessments=[*name.assessments, *kind.assessments, *visit.assessments, *hours_found],
    )


def finalize(record: InputRecord, result: SemanticResult, spatial: SpatialResult) -> SemanticResult:
    """Content and crowd readiness, which depend on duplicate risk and geographic quality."""
    readiness.content(record, result, spatial)
    readiness.crowd(record, result, spatial)
    return result
