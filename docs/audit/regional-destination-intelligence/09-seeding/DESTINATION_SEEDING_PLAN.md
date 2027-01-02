# Destination seeding plan

Agent I. Audit base `main` at `63bcb0e`, 2026-12-31 (sandbox clock). Plan only: no data was inserted or changed, no migration was written, no provider was called. Evidence classes follow section 24 of the task brief. Paths starting `R/` are relative to `docs/audit/regional-destination-intelligence/`.

Companion files: `DESTINATION_SCHEMA_MAPPING.md`, `DESTINATION_IMPORT_TEMPLATE.csv` (54 wave A rows), `REGIONAL_LAUNCH_MATRIX.csv` (184 rows), `SEEDING_PREREQUISITES.md`, `GEOGRAPHIC_EXPANSION_PLAN.md`, `UNSUPPORTED_LOCATION_EXPERIENCE.md`.

## 1. Position

Seeding ROVA means curating records that already exist, not creating a catalogue. The canonical dump holds 4,231 Maharashtra and 1,130 Bengaluru venues (VERIFIED, `R/00-preflight/EXISTING_CATALOGUE_STATUS.md` section 2). Of the 54 wave A destinations, 51 are existing records and 3 are new candidates (Colaba Causeway, Church Street, MG Road and Brigade Road) (`R/02-geography/LAUNCH_SCENARIOS.md`).

| Readiness today, wave A (54) | Count | Class |
|---|---:|---|
| Ready to publish | 0 | VERIFIED (`R/07-enrichment/DESTINATION_CONTENT_REQUIREMENTS.md` section 6) |
| With a photo or a description | 0 | VERIFIED |
| Need geographic validation first (13 existing, 3 new) | 16 | VERIFIED records; rules HYPOTHESIS |
| With a mapped polygon | 44 (7 point only, 3 no record) | VERIFIED |
| Unreviewed OSM hours currently served as "verified" | 10 | STATICALLY VERIFIED (`backend/app/domains/discovery/service.py:224-249`, `venues/upsert.py:211-212`) |
| Mapped to a BestTime venue | 0 | VERIFIED |
| Curated experience-compatible alternatives: at least 3 / 1 to 2 / none | 11 / 30 / 10 (3 new rows not computed) | VERIFIED counts, HYPOTHESIS rules (`R/06-recommendations/ALTERNATIVE_DENSITY_MATRIX.csv`) |

Three things block a usable first session even after every record is enriched:

1. **Explore renders no destinations** (FINDING-510). `ExploreContent` draws a title, a hero and three cards; `ExploreHome.sections` is filled (`android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreViewModel.kt:312-317`) and never read by `ExploreScreen.kt:165-198`. STATICALLY VERIFIED on `main`.
2. **There is no way to publish a selected set.** Every `status = 'active'` record is served (`discovery/service.py` `base_query`), and a catalogue refresh inserts new records as active (`venues/upsert.py` `_select`). STATICALLY VERIFIED.
3. **The area picker does not find most launch names.** See `UNSUPPORTED_LOCATION_EXPERIENCE.md` section 3. SIMULATED on VERIFIED records.

## 2. Population order

The brief's order is kept except for two moves forced by dependencies:

* **Relationships move up.** Duplicate and parent/sub-feature decisions must precede imagery and provider mapping, because content attaches to one id and each duplicate record pays its own BestTime match (`R/03-besttime/EXISTING_INTEGRATION_AUDIT.md` section 7). "Related places" needs no seeding; the server computes it (`discovery/service.py` `destination_detail`).
* **Data sources come before any content.** `destination_photos.source_id` is NOT NULL, and hours require `hours_source_id` (`discovery/models.py:136, 213`).

| Step | Content | Depends on | Exit check |
|---:|---|---|---|
| 0 | Environment: empty database, restore the canonical dump | Dump and checksum | `restore_catalogue.sh` reports identical checksums |
| 1 | Register data sources (`rova-editorial`, `rova-editorial-hours`, `rova-photography`) | Admin account, licence text | Three rows, `is_simulated = false` |
| 2 | Geographic regions: Maharashtra, Bengaluru city; excursions marked separately | Owner confirms boundary rule | Every launch row has a region |
| 3 | Clusters: the 4 wave A clusters, with a centre or polygon and search aliases | Step 2 | Each row has one `cluster_code` |
| 4 | Categories: confirm or override per record. The reference table already exists | Step 3 | No launch row with an unreviewed category |
| 5 | Canonical records: publication list; new candidates; duplicate and parent decisions | Steps 3 and 4; owner decisions on streets and religious sites | One published id per real place |
| 6 | Boundaries: check pin and polygon; record boundary class A to D (`R/04-location/DESTINATION_BOUNDARY_STRATEGY.md`) | Step 5 | Checklist section B passes |
| 7 | Imagery: at least 1 licensed photo, 3 preferred (`R/07-enrichment/PHOTO_REQUIREMENTS.md`) | Steps 1, 5; photo hosting | Licence proof and all attribution fields |
| 8 | Descriptions: 1 to 3 original sentences | Steps 1, 5 | Source recorded |
| 9 | Hours and season rules: verify, or clear to unknown | Steps 1, 5 | No unreviewed value labelled verified |
| 10 | Provider identity: BestTime validation and mapping | Steps 5, 6; founder credit approval | State recorded per destination: mapped, unmapped, unsupported |
| 11 | Crowd information | Step 10 | Nothing shown without evidence. The cache fills on demand; nothing is seeded |
| 12 | Publish | Steps 5 to 10 | Verification suite in section 5 |
| 13 | Community associations | Step 12 | Profiles and posts reference published ids only |

Steps 7, 8 and 9 can run in parallel per cluster. Publish photos for a whole cluster at once, because partial coverage changes which place Quiet Nearby features (`R/07-enrichment/PHOTO_REQUIREMENTS.md` section 5).

## 3. How each safety property is met

| Property | Rule | Basis |
|---|---|---|
| Stable identifiers | Load every environment from the same dump; key all imports on `destinations.id`. Never re-import from Geofabrik to "reset": every UUID changes | `docs/backend/DATABASE_RESTORE.md` (DOCUMENTED) |
| Secondary identity | Carry `osm_type` and `osm_id`; resolve through `destination_osm_refs` if an id is missing; abort if the two disagree | `discovery/models.py:142-156` |
| Repeatable imports | The import file is the source of truth, kept in git. Running it twice produces no change: update by id; new rows by `(source_id, source_ref)`; photos by `(destination_id, source_id, source_ref)` | `models.py:119, 218` |
| Referential integrity | One transaction; data sources first; category codes and ids checked before writing. Never `DELETE` a destination; photos cascade and other data references it | `models.py:204` |
| Duplicate prevention | Before insert, search name keys (all names) within 300 m. Do not run the Wikidata job on this catalogue: it inserts second records | `R/01-catalogue/DUPLICATION_AUDIT.md` section 5 |
| Safe updates | Write only editorial columns. `name`, `category`, location, boundary and `crowd_contribution_eligible` are rewritten when the OSM object changes; keep overrides outside them | `venues/upsert.py` `write_destinations`, `ON CONFLICT` list (STATICALLY VERIFIED) |
| Hours that stay cleared | Set `opening_hours = NULL`, `hours_verified_at = NULL` **and `hours_source_id` = the editorial hours source**. With a NULL source, the next changed refresh writes the OSM hours back | same list: `CASE WHEN d.hours_source_id IS NULL OR d.hours_source_id = excluded.source_id` |
| Source attribution | Register a source per kind; set `description_source_id`, `hours_source_id`, `destination_photos.source_id`; keep the OSM credit | `core/models.py:30-55`; `service.py` `destination_detail` |
| Geographic correctness | Point inside the region polygon (the 5 corporation polygons for Bengaluru; `relation/1950884` for Maharashtra, with a coastal tolerance: 6 records fall just outside). A person checks each pin | `R/01-catalogue/DATA_COMPLETENESS_REPORT.md` section 3 |
| Image association | One photo row per file with immutable URL, `position` 0 for the cover; the reviewer confirms the photo shows that place | `models.py:199-218` |
| Environment separation | Separate database per environment. Demo and live cannot share one (`core/mode.py:39-50`). Production never holds a simulated source. BestTime stays disabled outside the approved validation environment | STATICALLY VERIFIED; policy HYPOTHESIS |
| Incremental enrichment | Empty cells mean "leave unchanged". A separate explicit `clear` operation removes values. Re-run the same file as cells fill up | Proposed |
| Future expansion | Add a cluster and rows; no new catalogue load. See `GEOGRAPHIC_EXPANSION_PLAN.md` | |

BestTime mappings live in each database (`besttime_venue_mappings`) and are not in the dump. Copying them between environments would avoid paying twice, but retention and copying rights are unanswered (`R/03-besttime/CACHING_AND_USAGE_RIGHTS.md` section 3). Keep venue ids out of the import file. REQUIRES AUTHORISED PROVIDER VALIDATION.

## 4. Import design (not built)

No script or endpoint writes descriptions, photos, hours or names. The admin API changes only `status` and `is_hidden_gem` (`backend/app/domains/admin/router.py:288-320`), one record at a time. STATICALLY VERIFIED. The implementation phase needs one command:

| Mode | Behaviour |
|---|---|
| `--dry-run` (default) | Runs every validation and the writes inside a transaction, prints a per-row diff, rolls back |
| `--apply` | Same, then commits. Writes a pre-image file of every row it will touch first, plus a batch id |
| `--verify` | Re-reads the database and compares it with the file |
| `--rollback <batch>` | Restores the pre-image values; rows the batch created are set inactive, not deleted |

Validations (any failure aborts the whole batch):

* The id exists, its OSM ref matches, and its current name equals `expected_catalogue_name` (guards against the wrong database or a changed object).
* Category code exists; point is inside the declared region.
* No two publishable rows share a name key within 300 m; `duplicate_ids_to_review` has a recorded decision.
* Description implies `description_source_key`; hours imply source, date and evidence; every photo has author, licence, attribution and an HTTPS URL.
* `publication_status = published` requires reviewer and date and checklist sections A, B and D (`R/07-enrichment/DESTINATION_QUALITY_CHECKLIST.md`).
* The template holds no personal data and no provider venue id.

## 5. Import verification

| Check | Expected |
|---|---|
| Catalogue checksums before editorial writes | Identical to the baseline |
| Published count per cluster | Equals the file |
| Active non-published records served in the launch clusters | 0 (needs the publication filter) |
| `scripts/verify_no_demo_data.py` | `clean: true` |
| `GET /explore` and `GET /destinations` from each cluster centre | Only published ids |
| `GET /search?type=destination` by display name and each alias | Published record in the first results (aliases need a search change) |
| `GET /search?type=place` for every area name in `UNSUPPORTED_LOCATION_EXPERIENCE.md` section 3 | The supported area ranks first |
| `GET /destinations/{id}` | Description, credited photo, hours either reviewed or `unknown` |
| Crowd fields, with BestTime disabled | `unavailable`, never a level |
| Geofence cells covering the clusters | No unpublished venue |

API checks run with BestTime disabled and `fetch=cache`, so they spend nothing.

## 6. Rollback

1. Editorial batch: `--rollback <batch>` from the pre-image.
2. A wrong publication: set that record to draft or inactive; no data is lost. Note that `GET /destinations/{id}` returns 404 for an inactive record, including one a user has saved (`base_query` filters status).
3. Whole environment: drop only a disposable database and restore the dump, then re-apply the files. In production take a backup before every batch; never restore over user data.
4. Photos: remove the row and the file. Devices may keep a cached copy (`R/07-enrichment/PHOTO_REQUIREMENTS.md` section 6).

## 7. Community associations

The community workflow owns the profiles and posts. The destination side offers it this contract:

* Reference `destinations.id` of published records only. Publish the id list after step 12.
* Wave A has 54 destinations (51 with ids today) against about 100 planned profiles. Profiles for later waves stay unpublished, or the owner launches wave B's 113.
* "Nearby Favourites" counts distinct accounts that saved or posted at a place, from 3 up (`discovery/service.py` `favourite_counts`; `core/config.py:147`). Seeded accounts would manufacture that signal. Exclude them from the count or do not let them save or post as community members. **[product decision]**
* A community-visible footprint requires a location-verified check-in (`backend/app/domains/engagement/router.py`, `create_footprint`). Seeded content cannot honestly pass it.

## 8. Staged regional launch and acceptance criteria

Thresholds are proposals (HYPOTHESIS) for the product owner to fix.

| Stage | Scope | Enter when | Accept when |
|---|---|---|---|
| 0 Preconditions | None published | - | The "before seeding" list in `SEEDING_PREREQUISITES.md` is closed |
| 1 Pilot | 10 records across the 4 wave A clusters, non-production | Import command and publication filter exist | Dry run, apply, verify and rollback all pass; hours per record measured; BestTime core validation run if approved |
| 2 Wave A closed test | 54 destinations (fewer if new candidates are rejected) | Pilot accepted | 100 % of published records pass checklist A, B, D; each has a description and a credited photo; 0 duplicate identities; 0 unreviewed hours labelled verified; a BestTime state recorded for each; Explore lists destinations; the area picker passes its test names; outside-area behaviour passes `UNSUPPORTED_LOCATION_EXPERIENCE.md` section 6 |
| 3 Wave A public | Same | Stage 2 accepted; release blockers in `docs/BLOCKERS.md` closed by their owners | Every published destination has 3 published destinations within 5 km or an explicit "no similar place" state; no "quieter" wording without comparable evidence; a named owner for closures |
| 4 Wave B | +59 (Pune, Indiranagar-Ulsoor, Malleshwaram-Sankey, Lonavala-Khandala, suburbs, Elephanta) | Gates in `R/02-geography/REGIONAL_COVERAGE_STRATEGY.md` section 6 | Stage 3 criteria for the new clusters |
| 5 Wave C | +71 (11 are excursions needing approval) | Demand and crowd-coverage evidence | Same |

If crowd coverage comes back poor, wave A can still ship as discovery with honest "no crowd data", but it then cannot claim to answer "how crowded is it?". That is a product-owner decision.

## 9. Effort

`R/02-geography/LAUNCH_SCENARIOS.md` section 3 assumes 0.5 to 2 hours of content work per destination: 27 to 108 hours for wave A, 57 to 226 for A plus B, 92 to 368 for all 184. ESTIMATED; measure the first 10 in stage 1. These are people hours and exclude implementing the import, filter and UI items.
