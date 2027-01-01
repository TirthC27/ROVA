"""Spec 24 and 26: content readiness and crowd intelligence readiness. Both need the spatial result. Provider
support is only reported from an existing mapping; nothing infers crowd levels."""

from __future__ import annotations

from app.domains.discovery.venues.geo_validation import is_sensitive
from app.domains.discovery.venues.global_processing.assessment import Action, Confidence, Dimension
from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.results import SemanticResult, SpatialResult
from app.domains.discovery.venues.global_processing.semantic.common import finding
from app.domains.discovery.venues.global_processing.semantic.rules import config

_BLOCKED = ("private_residence", "not_visitor", "unsuitable_candidate")


def _geo_review(spatial: SpatialResult) -> bool:
    return any(
        a.dimension == Dimension.GEOGRAPHY and a.action in (Action.REVIEW, Action.INVALIDATE)
        for a in spatial.assessments
    ) or any(i.action in (Action.REVIEW, Action.INVALIDATE) for i in spatial.issues)


def content(r: InputRecord, result: SemanticResult, spatial: SpatialResult) -> None:
    unusable = {"empty_name", "placeholder_name", "coordinate_string", "symbols_only"} & set(result.name_flags)
    blocking = [
        item
        for item, missing in (
            ("usable_name", unusable),
            ("category", result.primary_type == "unknown"),
            ("location", r.lat is None or r.lon is None),
        )
        if missing
    ]
    requirements = [
        state
        for state, needed in (
            ("description_required", not r.description),
            ("photo_required", not r.photo_count),
            (
                "attribution_required",
                (r.description and not r.description_source_key)
                or (r.photo_count and not r.photo_attribution_complete),
            ),
            ("geographic_review_required", _geo_review(spatial)),
        )
        if needed
    ]
    result.content_missing = blocking + [
        item
        for item, missing in (
            ("administrative_place", not r.place_id),
            ("description", not r.description),
            ("description_attribution", r.description and not r.description_source_key),
            ("photo", not r.photo_count),
            ("photo_attribution", r.photo_count and not r.photo_attribution_complete),
            ("website", not r.website),
            ("opening_hours", not (r.opening_hours or r.opening_hours_raw)),
            ("provider_mapping", not r.provider_venue_id),
        )
        if missing
    ]
    if blocking:
        result.content_state = "insufficient_data"
    elif len(requirements) > 1:
        result.content_state = "multiple_requirements"
    else:
        result.content_state = requirements[0] if requirements else "content_ready"

    cfg = config()["content"]
    priority = None
    if result.content_state != "content_ready":
        priority = cfg["priority_by_relevance"][result.tourism_relevance]
        launch = r.in_bengaluru_city or r.admin_region in cfg["launch_regions"].get(r.country_code, [])
        if launch or "notable_by_area" in r.boundary_flags:
            priority = max(1, priority - 1)
        if r.status != "active" or result.visitor_suitability in (*_BLOCKED, "review_required") or blocking:
            priority = 5
    result.enrichment_priority = priority
    evidence = f"requires:{','.join(requirements)};missing:{','.join(result.content_missing)}"
    result.assessments.append(
        finding(r, Dimension.CONTENT, result.content_state, "content.readiness", "destinations", evidence,
                Confidence.HIGH, Action.NONE if result.content_state == "content_ready" else Action.ENRICH),
    )  # fmt: skip


def crowd(r: InputRecord, result: SemanticResult, spatial: SpatialResult) -> None:
    sensitive = is_sensitive(r.category, r.subcategory)
    residential = result.residential_class in ("confirmed_restricted", "suspected_private_residence")
    result.sensitive = sensitive or residential
    mapped = bool(r.provider_venue_id)
    access_blocked = result.visitor_suitability in _BLOCKED or result.access_restriction in (
        "restricted",
        "suspected_restricted",
    )
    geo_review = _geo_review(spatial)
    boundary = spatial.boundary_class in ("mapped", "associated")
    reasons = [
        f"identity:{'source_ref' if r.source_ref else 'no_source_ref'}",
        f"boundary:{spatial.boundary_class}",
        f"duplicate_risk:{spatial.duplicate_tier or 'none_detected'}",
        f"provider_mapping:{'exists' if mapped else 'none'}",
        f"category:{r.category}",
        f"geography:{'review' if geo_review else 'no_issue_found'}",
        f"access:{result.access_restriction}",
        f"contribution_eligible:{str(r.crowd_contribution_eligible).lower()}",
    ] + (["sensitive"] if result.sensitive else [])

    if result.sensitive or access_blocked or not r.crowd_contribution_eligible:
        state = "first_party_signal_restricted"
    elif geo_review:
        state = "geographic_review_required"
    elif mapped:
        state = "provider_mapping_exists"
    elif (
        r.status != "active"
        or not r.source_ref
        or spatial.duplicate_tier
        or result.tourism_relevance in ("none", "unknown")
        or result.visitor_suitability == "review_required"
    ):
        state = "insufficient_evidence"
    elif boundary:
        state = "first_party_signal_candidate"
    else:
        state = "provider_validation_required"
    result.crowd_readiness, result.crowd_reasons = state, reasons
    confidence = {
        "provider_mapping_exists": Confidence.HIGH,
        "insufficient_evidence": Confidence.INSUFFICIENT,
    }.get(state, Confidence.MEDIUM)
    result.assessments.append(
        finding(r, Dimension.CROWD, state, f"crowd.{state}", "destinations", ";".join(reasons), confidence),
    )
