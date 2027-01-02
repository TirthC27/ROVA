"""Columns of every output dataset (spec 32). The writers take rows as dicts with exactly these keys.

Types: str, int, float, bool, strs (list of str), json (a JSON-encoded string). Every column is nullable.
Rows carry no run id or timestamp, so equal input and rules give equal files; those go to the manifest.
"""

from __future__ import annotations

from app.domains.discovery.venues.global_processing.assessment import Dimension

GEOFENCE_USES = ("nearby_discovery", "distance", "entry", "exit", "presence", "crowd_aggregation")


def _cols(spec: str) -> dict[str, str]:
    return dict(item.split(":") for item in spec.split())


_KEY = "destination_id:str country_code:str "

MASTER = _cols(
    "original_destination_id:str original_name:str original_alt_names:strs original_localized_names:json "
    "original_category:str original_subcategory:str original_status:str original_inactive_reason:str "
    "original_lat:float original_lon:float country_code:str admin_region:str locality:str place_id:str "
    "timezone:str source_key:str source_ref:str source_url:str osm_type:str osm_id:int osm_refs:strs "
    "original_website:str original_description:str original_opening_hours:json original_opening_hours_raw:str "
    "original_geofence_radius_m:int original_crowd_contribution_eligible:bool original_boundary_type:str "
    "original_boundary_source_ref:str original_boundary_area_m2:float original_boundary_md5:str "
    "original_publication_status:str original_visitor_suitability:str editorial_fields:strs "
    "provider_mapping_state:str provider_venue_id:str photo_count:int content_hash:str in_bengaluru_city:bool "
    "normalised_name:str proposed_display_name:str name_flags:strs name_scripts:strs "
    "proposed_category:str secondary_types:strs classification_confidence:str tourism_relevance:str "
    "visitor_suitability:str access_restriction:str residential_class:str hours_state:str content_state:str "
    "crowd_readiness:str boundary_class:str geofence_state:str geo_issues:strs duplicate_group_id:str "
    "proposed_canonical_destination_id:str parent_candidate_id:str "
    + " ".join(f"dim_{d}:str conf_{d}:str" for d in Dimension)
    + " processing_status:str publication_recommendation:str secondary_flags:strs assessments:json "
    "rule_version:str"
)

_SUBSET = _cols(_KEY + "processing_status:str proposed_category:str secondary_flags:strs rule_version:str")

DATASETS: dict[str, tuple[str, dict[str, str]]] = {  # name -> (path below the output directory, columns)
    "master": ("01_MASTER/ROVA_MASTER_VENUES", MASTER),
    "eligible": ("02_ELIGIBILITY/ROVA_ELIGIBLE_VENUES", _SUBSET),
    "review": ("02_ELIGIBILITY/ROVA_REVIEW_REQUIRED", _SUBSET),
    "restricted": ("02_ELIGIBILITY/ROVA_RESTRICTED_CANDIDATES", _SUBSET),
    "invalid": ("02_ELIGIBILITY/ROVA_INVALID_RECORDS", _SUBSET),
    "inactive": ("02_ELIGIBILITY/ROVA_PRESERVED_INACTIVE", _SUBSET),
    "duplicate_candidates": (
        "03_DUPLICATES/ROVA_DUPLICATE_CANDIDATES",
        _cols(
            "candidate_id:str group_id:str first_destination_id:str second_destination_id:str country_code:str "
            "tier:str confidence:str matching_evidence:json conflicting_evidence:strs point_m:float edge_m:float "
            "overlap_ratio:float review_required:bool rule_version:str"
        ),
    ),
    "duplicate_groups": (
        "03_DUPLICATES/ROVA_DUPLICATE_GROUPS",
        _cols(
            "group_id:str member_ids:strs size:int proposed_canonical_destination_id:str confidence:str "
            "review_required:bool rule_version:str"
        ),
    ),
    "parent_child": (
        "03_DUPLICATES/ROVA_PARENT_CHILD_CANDIDATES",
        _cols(
            "parent_destination_id:str child_destination_id:str country_code:str relationship:str confidence:str "
            "evidence:json rule_version:str"
        ),
    ),
    "geographic_issues": (
        "04_GEOGRAPHY/ROVA_GEOGRAPHIC_ISSUES",
        _cols(_KEY + "issue_code:str evidence:str confidence:str recommended_action:str rule_version:str"),
    ),
    "boundary_readiness": (
        "04_GEOGRAPHY/ROVA_BOUNDARY_READINESS",
        _cols(_KEY + "boundary_class:str geometry_type:str geometry_valid:bool area_m2:float boundary_flags:strs"),
    ),
    "geofence_readiness": (
        "04_GEOGRAPHY/ROVA_GEOFENCE_READINESS",
        _cols(
            _KEY
            + "category:str geofence_state:str estimated:bool suggested_radius_m:int "
            + " ".join(f"{u}:str" for u in GEOFENCE_USES)
        ),
    ),
    "tourism": (
        "05_CLASSIFICATION/ROVA_TOURISM_CLASSIFICATION",
        _cols(
            _KEY + "original_category:str primary_type:str secondary_types:strs tourism_relevance:str "
            "confidence:str rule_id:str"
        ),
    ),
    "visitor": (
        "05_CLASSIFICATION/ROVA_VISITOR_SUITABILITY",
        _cols(_KEY + "visitor_suitability:str access_restriction:str residential_class:str confidence:str rule_id:str"),
    ),
    "crowd": (
        "05_CLASSIFICATION/ROVA_CROWD_INTELLIGENCE_READINESS",
        _cols(
            _KEY + "crowd_readiness:str provider_mapping_exists:bool first_party_eligible_original:bool "
            "sensitive:bool reasons:strs"
        ),
    ),
    "content": (
        "05_CLASSIFICATION/ROVA_CONTENT_READINESS",
        _cols(_KEY + "content_state:str missing:strs enrichment_priority:int"),
    ),
}
# Built from the spatial tables, not per chunk.
GLOBAL_DATASETS = ("duplicate_candidates", "duplicate_groups", "parent_child")
