"""Overall outcome: one deterministic precedence over all assessments (spec 27). First match wins:

1. PRESERVED_INACTIVE   the existing record is not active (never reactivated)
2. INVALID              any action `invalidate`
3. RESTRICTED           any action `restrict` with HIGH confidence
4. DUPLICATE_CANDIDATE  any action `resolve_duplicate`
5. NEEDS_REVIEW         any action `review`, or `restrict` without HIGH confidence
6. ELIGIBLE             otherwise (`none` and `enrich` never change the outcome)

Every non-`none` finding stays in `secondary_flags`, whatever the outcome. ELIGIBLE is not publication approval.
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum

from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence


class Outcome(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    RESTRICTED = "RESTRICTED"
    DUPLICATE_CANDIDATE = "DUPLICATE_CANDIDATE"
    INVALID = "INVALID"
    PRESERVED_INACTIVE = "PRESERVED_INACTIVE"


def outcome(status: str, assessments: Sequence[Assessment]) -> Outcome:
    if status != "active":
        return Outcome.PRESERVED_INACTIVE
    actions = {a.action for a in assessments}
    if Action.INVALIDATE in actions:
        return Outcome.INVALID
    if any(a.action == Action.RESTRICT and a.confidence == Confidence.HIGH for a in assessments):
        return Outcome.RESTRICTED
    if Action.RESOLVE_DUPLICATE in actions:
        return Outcome.DUPLICATE_CANDIDATE
    if actions & {Action.REVIEW, Action.RESTRICT}:
        return Outcome.NEEDS_REVIEW
    return Outcome.ELIGIBLE


def secondary_flags(assessments: Sequence[Assessment]) -> list[str]:
    return sorted({a.rule_id for a in assessments if a.action != Action.NONE})
