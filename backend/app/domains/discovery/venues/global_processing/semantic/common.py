from __future__ import annotations

from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from app.domains.discovery.venues.global_processing.records import InputRecord


def finding(
    r: InputRecord,
    dimension: Dimension,
    value: str,
    rule_id: str,
    source: str,
    evidence: str = "",
    confidence: Confidence = Confidence.INSUFFICIENT,
    action: Action = Action.NONE,
    conflicting: tuple[str, ...] = (),
) -> Assessment:
    return Assessment(
        destination_id=r.id, dimension=dimension, value=value, rule_id=rule_id, evidence_source=source,
        evidence=evidence, confidence=confidence, action=action, conflicting=conflicting,
    )  # fmt: skip
