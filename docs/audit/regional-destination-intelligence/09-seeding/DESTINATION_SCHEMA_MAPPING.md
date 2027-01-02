# Destination schema mapping

Agent I. Maps every column of `DESTINATION_IMPORT_TEMPLATE.csv` to the schema on `main` at `63bcb0e`. STATICALLY VERIFIED against `backend/app/domains/discovery/models.py` (`models.py` below) and `venues/upsert.py`. No migration was written or applied.

## 1. Classes

| Class | Meaning |
|---|---|
| EXISTING | A database column or table holds it today |
| REQUIRED ADDITION | Needed for the launch plan and has no home today (proposal) |
| OPTIONAL FUTURE | Useful later; not a launch dependency |
| DERIVED | Computed by the system or the import; never typed by hand |
| PROVIDER | Comes from or belongs to an external provider |
| MANUAL | A person must verify it before import (can combine with another class) |

"Refresh" says what an OSM catalogue refresh does to a hand-edited value when the OSM object has changed.

## 2. Template columns

| Template column | Database target | Class | Refresh | Notes |
|---|---|---|---|---|
| `import_key` | none (shortlist id) | DERIVED | - | Row identity in the file |
| `operation` | none | DERIVED | - | `update_existing`, `create_new`, later `add_photo`, `clear` |
| `destination_id` | `destinations.id` | EXISTING | kept | Empty only for new rows |
| `osm_type`, `osm_id` | `destinations`, `destination_osm_refs` | EXISTING, PROVIDER | rewritten | Cross-check key |
| `editorial_source_key` | `destinations.source_id` via `data_sources.key` | EXISTING | - | New rows only |
| `editorial_source_ref` | `destinations.source_ref` | EXISTING | - | Unique with the source (`models.py:119`) |
| `expected_catalogue_name` | compared with `name` | DERIVED | - | Guard, never written |
| `launch_wave`, `cluster_code` | none | REQUIRED ADDITION | - | Section 3 |
| `publication_status` | none (`status` is active/inactive only) | REQUIRED ADDITION, MANUAL | - | Section 3 |
| `display_name` | `name` for new rows; no override column | REQUIRED ADDITION for existing rows, MANUAL | `name` overwritten | |
| `alt_names_add` | `alt_names` | EXISTING, MANUAL | overwritten | Search reads only `name` (`service.py` `search`) |
| `category` | `category` (FK `destination_categories`) | EXISTING | overwritten | Current value |
| `category_override` | none | REQUIRED ADDITION, MANUAL | - | |
| `lat`, `lon` | `location` | EXISTING, MANUAL check | overwritten | |
| `locality_display` | `locality` | EXISTING for new rows; override is a REQUIRED ADDITION | overwritten | Null on 2,091 Maharashtra records |
| `admin_region`, `country_code` | same names | EXISTING | overwritten | |
| `timezone` | `timezone` | EXISTING | kept if the import has none | |
| `boundary_type_current` | `boundary_type` | EXISTING, DERIVED | overwritten | Read-only in the file. `boundary` geometry is not carried |
| `boundary_class` | none | REQUIRED ADDITION (curation note), MANUAL | - | A to D, `R/04-location/DESTINATION_BOUNDARY_STRATEGY.md` |
| `geofence_radius_m` | `geofence_radius_m` (25 to 3,000) | EXISTING, MANUAL | preserved | Importer defaults 200 or 400 m |
| `crowd_contribution_eligible` | same | DERIVED | overwritten | Do not edit |
| `description` | `description` | EXISTING, MANUAL | preserved | |
| `description_source_key` | `description_source_id` | EXISTING | preserved | Required with a description |
| `opening_hours_json` | `opening_hours` `[{"day":0-6,"open":"HH:MM","close":"HH:MM"}]`, Monday = 0 | EXISTING, MANUAL | preserved if source is not OSM | |
| `hours_state` | derived from source and `hours_verified_at`; the API knows only `verified` / `unknown` | DERIVED today; more states are a REQUIRED ADDITION only if shown to users | - | `R/07-enrichment/OPENING_HOURS_AUDIT.md` section 5 |
| `hours_source_key` | `hours_source_id` | EXISTING | decides preservation | Set it even when clearing hours |
| `hours_verified_at` | same | EXISTING, MANUAL | preserved with the source | Only after a person checked |
| `hours_evidence_ref` | none | REQUIRED ADDITION (curation note) | - | |
| `photo_url`, `photo_thumbnail_url`, `photo_width`, `photo_height`, `photo_position` | `destination_photos` | EXISTING | preserved | Needs hosting |
| `photo_author`, `photo_license_name`, `photo_attribution_text` | same table, NOT NULL | EXISTING, MANUAL | preserved | |
| `photo_license_url`, `photo_source_page_url` | same table | EXISTING | preserved | |
| `photo_source_key`, `photo_source_ref` | `source_id`, `source_ref` | EXISTING | preserved | Idempotency key with the destination |
| `duplicate_ids_to_review` | none; decision applied through publication or `status` | DERIVED candidates, MANUAL decision | - | From `R/01-catalogue` groups plus Juhu Beach |
| `parent_destination_id` | none | OPTIONAL FUTURE | - | For launch, leave the child unpublished |
| `besttime_identity_state` | `besttime_venue_mappings.state` | PROVIDER, DERIVED | not touched | Written by the BestTime service only. The file records state, never a venue id |
| `closure_or_season_rule` | none | REQUIRED ADDITION (curation note); a user-visible closed state is OPTIONAL FUTURE | - | Today: set `status = inactive`, which survives refreshes |
| `geo_checked_by/at`, `content_reviewed_by/at`, `review_note` | none | REQUIRED ADDITION | - | Use a role or initials, not personal contact data |

Additional photos go on extra rows with `operation = add_photo` and the same `destination_id`.

Not in the template on purpose: street address, entry fee, parking, accessibility, ratings, popularity, visitor counts (no column, no source, or no launch surface); `is_hidden_gem` (deferred feature); website and other venue contact fields.

## 3. Proposed additions

One curation table covers the required set without touching imported columns:

| Proposal | Fields | Why |
|---|---|---|
| `destination_publication` | `destination_id` (PK, FK), `status` (draft/published/hidden), `launch_wave`, `cluster_code`, `display_name`, `category_override`, `locality_display`, `boundary_class`, `hours_evidence_ref`, `closure_rule`, `reviewed_by`, `reviewed_at`, `note` | Publishes an allow-list, keeps overrides across refreshes, leaves new OSM records unpublished by default |
| Launch areas (table or configuration) | code, name, state, centre, radius or polygon, `supported`, search aliases | Scopes the area picker and the outside-area message |

If discovery filters on publication, apply it to every read path that filters `status = 'active'`: `discovery/service.py` `base_query` and search, related places, Quiet Nearby, the crowd list and heatmap queries (`crowds/router.py:178, 270, 320`), geofence cells (`discovery/geofences.py:32`) and observation attribution (`crowds/engine.py:75`). A missed path leaks uncurated venues.

**Alternative with no migration.** Set every non-launch record `inactive` with `inactive_reason` NULL (the upsert keeps such records inactive), and run that again after every refresh because new records arrive active. It needs a script (the admin API is per record and the dump has 1,199,311 active records), overloads "inactive" to mean both closed and unpublished, gives no place for name overrides, and stops the importer from linking a later OSM object to an inactive editorial record (the link requires `status = 'active'`). Recommendation: the curation table. It is a contract-neutral schema change and a product and architecture decision.

## 4. New candidate records

A new row needs `name`, `category`, `location`, `country_code`, `source_id`, `source_ref`; set `timezone`, `admin_region`, `locality`. A later refresh links an OSM object to it when the name key matches within 300 m and the category is compatible (`venue_rules.yaml:244, 253`); the OSM geometry then fills `boundary`. STATICALLY VERIFIED. Streets have no import rule, so Church Street and similar stay editorial point records. An honest hand-drawn corridor would need a `curated` boundary type, because `boundary_type` allows only `mapped`, `associated`, `none` (`models.py:121`).

## 5. Licensing

The venue rows are ODbL. Content stored beside them may fall under share-alike terms for derived databases; legal sign-off is recorded as outstanding (`docs/backend/venues/SPRINT1_CLOSURE.md:46`, cited by `R/01-catalogue/DATABASE_CAPABILITY_MATRIX.md` section 4). A separate editorial table does not by itself settle this.
