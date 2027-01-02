"""Compose the stage results of one chunk into output rows. Pure: no I/O."""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Mapping, Sequence
from uuid import UUID

from app.domains.discovery.venues.global_processing import precedence, schema, semantic, versioning
from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.results import IdentityResult, SemanticResult, SpatialResult

Rows = dict[str, list[dict]]

_SUBSET_OF = {
    precedence.Outcome.ELIGIBLE: "eligible",
    precedence.Outcome.NEEDS_REVIEW: "review",
    precedence.Outcome.RESTRICTED: "restricted",
    precedence.Outcome.INVALID: "invalid",
    precedence.Outcome.PRESERVED_INACTIVE: "inactive",
    # DUPLICATE_CANDIDATE records are listed in 03_DUPLICATES.
}
_RECOMMENDATION = {
    precedence.Outcome.ELIGIBLE: "candidate_for_editorial_review",
    precedence.Outcome.NEEDS_REVIEW: "hold_for_review",
    precedence.Outcome.RESTRICTED: "do_not_recommend",
    precedence.Outcome.DUPLICATE_CANDIDATE: "hold_for_identity_resolution",
    precedence.Outcome.INVALID: "do_not_recommend",
    precedence.Outcome.PRESERVED_INACTIVE: "keep_inactive",
}


def _json(value: object) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _str(value: object) -> str | None:
    return None if value is None else str(value)


def _failed(rid: UUID, dimension: Dimension, error: str) -> Assessment:
    return Assessment(
        destination_id=rid, dimension=dimension, value="unavailable", rule_id="process.unavailable",
        evidence_source="processing", evidence=error, action=Action.REVIEW,
    )  # fmt: skip


def process_record(
    r: InputRecord, identity: IdentityResult | None, spatial: SpatialResult | None
) -> tuple[dict, SemanticResult, SpatialResult, list[Assessment]]:
    """One record. A stage that fails leaves its dimensions `unavailable`; the record is never dropped."""
    errors: list[str] = []
    sem = SemanticResult()
    spatial_result = spatial or SpatialResult()
    try:
        sem = semantic.assess(r)
        sem = semantic.finalize(r, sem, spatial_result)
    except Exception as exc:  # noqa: BLE001 - isolated per record; the type only, messages may quote values
        errors.append(f"semantic:{type(exc).__name__}")
        sem = SemanticResult()
    found = [*(identity.assessments if identity else []), *sem.assessments, *spatial_result.assessments]
    have = {a.dimension for a in found}
    error = ";".join(errors) or "stage_returned_nothing"
    found += [_failed(r.id, d, error) for d in Dimension if d not in have and d != Dimension.PUBLICATION]

    result = precedence.outcome(r.status, found)
    recommendation = _RECOMMENDATION[result]
    found.append(
        Assessment(
            destination_id=r.id,
            dimension=Dimension.PUBLICATION,
            value=recommendation,
            rule_id="publication.outcome",
            evidence_source="processing",
            evidence=result.value,
            confidence=Confidence.HIGH,
        )  # fmt: skip
    )
    version = versioning.rule_version()
    found = [dataclasses.replace(a, rule_version=version) for a in found]
    head: dict[Dimension, Assessment] = {}
    for a in found:
        head.setdefault(a.dimension, a)

    row = {
        "original_destination_id": str(r.id),
        "original_name": r.name,
        "original_alt_names": list(r.alt_names),
        "original_localized_names": _json(r.localized_names),
        "original_category": r.category,
        "original_subcategory": r.subcategory,
        "original_status": r.status,
        "original_inactive_reason": r.inactive_reason,
        "original_lat": r.lat,
        "original_lon": r.lon,
        "country_code": r.country_code,
        "admin_region": r.admin_region,
        "locality": r.locality,
        "place_id": _str(r.place_id),
        "timezone": r.timezone,
        "source_key": r.source_key,
        "source_ref": r.source_ref,
        "source_url": r.source_url,
        "osm_type": r.osm_type,
        "osm_id": r.osm_id,
        "osm_refs": list(r.osm_refs),
        "original_website": r.website,
        "original_description": r.description,
        "original_opening_hours": _json(r.opening_hours),
        "original_opening_hours_raw": r.opening_hours_raw,
        "original_geofence_radius_m": r.geofence_radius_m,
        "original_crowd_contribution_eligible": r.crowd_contribution_eligible,
        "original_boundary_type": r.boundary_type,
        "original_boundary_source_ref": r.boundary_source_ref,
        "original_boundary_area_m2": r.boundary_area_m2,
        "original_boundary_md5": r.boundary_md5,
        "original_publication_status": r.publication_status,
        "original_visitor_suitability": r.visitor_suitability,
        "editorial_fields": list(r.editorial_fields),
        "provider_mapping_state": r.provider_mapping_state,
        "provider_venue_id": r.provider_venue_id,
        "photo_count": r.photo_count,
        "content_hash": r.content_hash,
        "in_bengaluru_city": r.in_bengaluru_city,
        "normalised_name": sem.normalised_name,
        "proposed_display_name": sem.proposed_display_name,
        "name_flags": sem.name_flags,
        "name_scripts": sem.name_scripts,
        "proposed_category": sem.primary_type,
        "secondary_types": sem.secondary_types,
        "classification_confidence": sem.classification_confidence,
        "tourism_relevance": sem.tourism_relevance,
        "visitor_suitability": sem.visitor_suitability,
        "access_restriction": sem.access_restriction,
        "residential_class": sem.residential_class,
        "hours_state": sem.hours_state,
        "content_state": sem.content_state,
        "crowd_readiness": sem.crowd_readiness,
        "boundary_class": spatial_result.boundary_class,
        "geofence_state": spatial_result.geofence_state,
        "geo_issues": sorted(i.issue_code for i in spatial_result.issues),
        "duplicate_group_id": spatial_result.duplicate_group_id,
        "proposed_canonical_destination_id": _str(spatial_result.proposed_canonical_id),
        "parent_candidate_id": _str(spatial_result.parent_candidate_id),
        "processing_status": result.value,
        "publication_recommendation": recommendation,
        "secondary_flags": precedence.secondary_flags(found),
        "assessments": _json(
            [
                {k: v for k, v in dataclasses.asdict(a).items() if k not in ("destination_id", "rule_version")}
                for a in found
            ]
        ),
        "rule_version": version,
    }
    for d in Dimension:
        row[f"dim_{d}"] = head[d].value
        row[f"conf_{d}"] = head[d].confidence.value
    return row, sem, spatial_result, found


def process_chunk(
    records: Sequence[InputRecord], identity: Mapping[UUID, IdentityResult], spatial: Mapping[UUID, SpatialResult]
) -> Rows:
    """Rows of every per-record dataset, in record order."""
    out: Rows = {name: [] for name in schema.DATASETS if name not in schema.GLOBAL_DATASETS}
    for r in records:
        row, sem, sp, _ = process_record(r, identity.get(r.id), spatial.get(r.id))
        out["master"].append(row)
        key = {"destination_id": str(r.id), "country_code": r.country_code}
        if subset := _SUBSET_OF.get(precedence.Outcome(row["processing_status"])):
            out[subset].append(
                key | {k: row[k] for k in ("processing_status", "proposed_category", "secondary_flags", "rule_version")}
            )
        out["geographic_issues"] += [
            key
            | {
                "issue_code": i.issue_code,
                "evidence": i.evidence,
                "confidence": i.confidence,
                "recommended_action": i.action,
                "rule_version": row["rule_version"],
            }
            for i in sp.issues
        ]
        out["boundary_readiness"].append(
            key
            | {
                "boundary_class": sp.boundary_class,
                "geometry_type": sp.geometry_type,
                "geometry_valid": sp.geometry_valid,
                "area_m2": r.boundary_area_m2,
                "boundary_flags": list(r.boundary_flags),
            }
        )
        out["geofence_readiness"].append(
            key
            | {
                "category": r.category,
                "geofence_state": sp.geofence_state,
                "estimated": sp.geofence_estimated,
                "suggested_radius_m": sp.suggested_radius_m,
            }
            | {u: sp.geofence_uses.get(u, "unknown") for u in schema.GEOFENCE_USES}
        )
        out["tourism"].append(
            key
            | {
                "original_category": r.category,
                "primary_type": sem.primary_type,
                "secondary_types": sem.secondary_types,
                "tourism_relevance": sem.tourism_relevance,
                "confidence": sem.classification_confidence,
                "rule_id": sem.classification_rule_id,
            }
        )
        out["visitor"].append(
            key
            | {
                "visitor_suitability": sem.visitor_suitability,
                "access_restriction": sem.access_restriction,
                "residential_class": sem.residential_class,
                "confidence": row[f"conf_{Dimension.VISITOR}"],
                "rule_id": next((a.rule_id for a in sem.assessments if a.dimension == Dimension.VISITOR), ""),
            }
        )
        out["crowd"].append(
            key
            | {
                "crowd_readiness": sem.crowd_readiness,
                "provider_mapping_exists": r.provider_venue_id is not None,
                "first_party_eligible_original": r.crowd_contribution_eligible,
                "sensitive": sem.sensitive,
                "reasons": sem.crowd_reasons,
            }
        )
        out["content"].append(
            key
            | {
                "content_state": sem.content_state,
                "missing": sem.content_missing,
                "enrichment_priority": sem.enrichment_priority,
            }
        )
    return out
