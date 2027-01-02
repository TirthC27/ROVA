"""Data contract of the editorial import (T04): the 53-column template, operations and editorial data sources.

The template is `09-seeding/DESTINATION_IMPORT_TEMPLATE.csv` of the regional audit (PR #18). Blank cells preserve
stored data. Recovery information goes to `curation_batches` and `curation_changes`.
"""

from __future__ import annotations

from enum import StrEnum

TEMPLATE_COLUMNS: tuple[str, ...] = tuple(
    """import_key operation destination_id osm_type osm_id editorial_source_key editorial_source_ref
    expected_catalogue_name launch_wave cluster_code publication_status display_name alt_names_add category
    category_override lat lon locality_display admin_region country_code timezone boundary_type_current
    boundary_class geofence_radius_m crowd_contribution_eligible description description_source_key
    opening_hours_json hours_state hours_source_key hours_verified_at hours_evidence_ref photo_url
    photo_thumbnail_url photo_width photo_height photo_position photo_author photo_license_name photo_license_url
    photo_attribution_text photo_source_key photo_source_ref photo_source_page_url duplicate_ids_to_review
    parent_destination_id besttime_identity_state closure_or_season_rule geo_checked_by geo_checked_at
    content_reviewed_by content_reviewed_at review_note""".split()
)


class Operation(StrEnum):
    UPDATE_EXISTING = "update_existing"
    CREATE_NEW = "create_new"
    ADD_PHOTO = "add_photo"
    CLEAR = "clear"


# pg_advisory_xact_lock key: one editorial import or rollback writes at a time.
CURATION_LOCK_KEY = "rova.editorial_curation"

# data_sources rows of editorial content (all `is_simulated = false`). No licence is invented: the legal sign-off for
# editorial content stored beside ODbL rows is outstanding; each photograph carries its own licence.
EDITORIAL_SOURCE = "rova-editorial"
EDITORIAL_HOURS_SOURCE = "rova-editorial-hours"
PHOTOGRAPHY_SOURCE = "rova-photography"

EDITORIAL_SOURCES: dict[str, dict[str, str]] = {
    EDITORIAL_SOURCE: {
        "name": "ROVA editorial",
        "kind": "destinations",
        "license_name": "ROVA editorial content (licence terms pending legal review)",
        "attribution_text": "ROVA",
    },
    EDITORIAL_HOURS_SOURCE: {
        "name": "ROVA editorial hours",
        "kind": "hours",
        "license_name": "ROVA editorial content (licence terms pending legal review)",
        "attribution_text": "Opening hours reviewed by ROVA",
    },
    PHOTOGRAPHY_SOURCE: {
        "name": "ROVA photography",
        "kind": "photos",
        "license_name": "Per photograph",
        "attribution_text": "See each photograph's credit",
    },
}
