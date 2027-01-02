# Destination content requirements

Agent G. Audit base `main` at `63bcb0e`; Android paths are `android/ui-refresh`, which is contained in `main`. Access date 2026-12-31 (sandbox clock). Evidence classes follow section 24 of the task brief. No code, data or configuration was changed. No provider or paid API was called.

Companion files: `PHOTO_REQUIREMENTS.md`, `CONTENT_SOURCING_STRATEGY.md`, `OPENING_HOURS_AUDIT.md`, `DESTINATION_QUALITY_CHECKLIST.md`, `ENRICHMENT_REQUIREMENTS.csv`.

Path shorthand: `feature/...` means `android/feature/<module>/src/main/kotlin/com/rova/feature/<module>/...`.

## 1. Current state

| Fact | Evidence | Class |
|---|---|---|
| Maharashtra (4,231) and Bengaluru city (1,130) records have 0 descriptions and 0 photos | `01-catalogue/DATA_COMPLETENESS_REPORT.md` section 2 | VERIFIED |
| None of the 170 shortlisted records that exist in the catalogue has a description or photo | `02-geography/PROPOSED_DESTINATION_SHORTLIST.csv`; dump rows | VERIFIED |
| The admin API can change only `status` and `is_hidden_gem`. It cannot add a description, name override, hours or photo | `backend/app/domains/admin/router.py:288-320` | STATICALLY VERIFIED |
| The only writers of `destination_photos` are the demo seed and the disabled Wikidata job, which would create duplicate records on this catalogue | `backend/app/demo/seed.py:216`; `discovery/ingestion.py:282-320`; `01-catalogue/DUPLICATION_AUDIT.md` section 5 | STATICALLY VERIFIED |

So content readiness is blocked twice: the content does not exist, and no supported path loads it. Loading it is implementation work for a later phase.

## 2. What the Android UI needs, per surface

| Surface | Fields rendered | Photo | Evidence |
|---|---|---|---|
| Explore | No destination list is rendered. The hero shows the first Hidden Gem to Plus users (deferred feature); everyone else gets artwork. The other cards are artwork | Hidden Gem photo only | `feature/explore/ExploreScreen.kt:238-260, 303-345` |
| Quiet Nearby hero | name, `place.name`, crowd badge, save | `primary_photo`, only if credited | `feature/quietnearby/QuietNearbyScreen.kt:487-500` |
| Quiet Nearby favourite and alternative tiles | name, crowd label, distance, crowd source credit | same | `QuietNearbyScreen.kt:565-583` |
| Search results | title, subtitle (place). Pin icon | none | `feature/search/SearchScreen.kt:114-130` |
| Destination details | name, region, crowd, mini map, `description` (2 to 3 lines; full text in a dialog), hours (dialog), provenance credit, related list | pager over `photos`, fallback `primary_photo`, with a credit button | `feature/destination/DestinationScreen.kt:192-460` |
| Related places on details | name, crowd level | `primary_photo` | `DestinationScreen.kt:379` |
| Map discovery card | name, crowd | `primary_photo` | `feature/destination/MapDiscoveryScreen.kt:341` |
| Wishlist | name, region, distance, crowd | `primary_photo` | `feature/wishlist/WishlistScreen.kt:220-248` |
| Map preview on details | map pin only | none | `DestinationScreen.kt` (`DestinationMap`) |

All rows STATICALLY VERIFIED. No screen was run.

Consequences:

* A first session on Explore shows no destinations from the curated set, so enrichment alone does not make Explore look populated (FINDING-510; experience and recommendation owners).
* `description`, `photos` and `opening_hours` are optional to the UI. Missing values hide the element. A record without them still renders.
* The UI has no element for street address, entry fee, season, accessibility, tags, temporary closure or content date.

## 3. Field-by-field requirements

"Launch" is the recommendation for a destination in the curated set. "Today" describes the schema and catalogue.

| Field | Today | Launch requirement | Gap |
|---|---|---|---|
| Canonical name | `name` from OSM; rewritten on refresh (`venues/upsert.py:266-292`) | Required, reviewed English display name | 82 Maharashtra records have no Latin letters (VERIFIED), including 3 of wave A's names being Devanagari or mixed script. No override column (CAT-05) |
| Local and alternative names | `alt_names`, `localized_names` stored; search reads only `name` (`discovery/service.py:480-512`) | Record common names (for example "Bull Temple") | Not searchable (CAT-04) |
| Description | column plus `description_source_id`; empty | Required: 1 to 3 sentences, about 160 to 300 characters, original text, stable facts | No write path. The detail page clamps to 2 or 3 lines, so the first sentence must stand alone |
| Category | OSM-derived; rewritten on refresh | Required, human-checked (Lalbagh Botanical Gardens is `park`; parks dominate) | Curated override needed |
| Address | No address field; `place.name` (locality or district) only. `locality` is null for 2,091 of 4,231 MH records (VERIFIED) | Area name a visitor recognises | Cluster must be assigned by id list or polygon (CAT-11). A street address is not needed because navigation hands off coordinates |
| Coordinates and boundary | point always; polygon for many | Required, checked pin; polygon or entrance note for areas | See CSV `geo_actions` |
| Opening hours | parsed OSM, unreviewed | Reviewed with source and date, or unknown | `OPENING_HOURS_AUDIT.md` |
| Entry fees | no column; OSM `fee` not stored | Not required. Do not state fees at launch | Prices change; a schema change would be needed |
| Seasonal availability | no column; seasonal OSM syntax is rejected by the parser | A rule for when to deactivate or caveat | Lonavala, Nandi Hills, ferries (`02-geography`, sources S2 to S4, S7) |
| Temporary closure | no column | Operational process: set `status = inactive`, restore afterwards | Works today: an admin-deactivated record stays inactive on refresh (`venues/upsert.py:8-9, 249`). It removes the place instead of explaining the closure |
| Accessibility | no column; OSM `wheelchair` not stored | Not required. Never imply accessibility | Schema and sourcing needed later |
| Tourist relevance | no column | The curated list is the relevance signal | Publication mechanism (G2 in `02-geography`) |
| Tags | only category, theme (`beach`, `mountain`), subcategory | Not required | none for launch |
| Photo attribution | `author`, `license_name`, `attribution_text` are NOT NULL (`discovery/models.py:199-219`) | Required, and displayed on every surface that shows the photo | List surfaces show no credit (`PHOTO_REQUIREMENTS.md` section 4) |
| Source attribution | provenance on details and lists (`VenueDataCredit`) | Keep | OSMF guideline, source S12 in `CONTENT_SOURCING_STRATEGY.md` |
| Content freshness | `source_updated_at`, `last_synced_at`, `hours_verified_at`; photo `created_at`. No description review date | Record reviewer, date and source per field outside the imported columns | Needs a curation record |
| Photo alt text | contract `Photo` has no alt text; Android sets `altText = null` | Not required | Wishlist passes null as content description (`core/network/.../CommonMappers.kt:67-78`, `WishlistScreen.kt:224`). Accessibility defect, small |

## 4. Useful without overstating certainty

A destination page stays useful with no crowd observation if it shows: reviewed name and area, category, a checked map point and navigation, a short original description, one credited photo, and the existing "crowd data unavailable" state. It does not need hours, fees or accessibility, and saying nothing is better than showing an unreviewed value. Three current behaviours overstate certainty:

1. Imported OSM hours are labelled `verified` and drive "Open now" (FINDING-1006, confirmed; `OPENING_HOURS_AUDIT.md`).
2. Quiet Nearby substitutes category postcard art chosen by name keywords when there is no photo. "Church Street" would get church art and "Bugle Rock Park" rocky-coast art (`feature/quietnearby/Postcard.kt:9-24`; SIMULATED against the shortlist). It is illustration, but it sits in the photo slot.
3. Parks and the catalogue's private or non-visitor records can appear beside real attractions (CAT-09). Publish an allow-list.

## 5. Minimum publication requirements

A destination should be published only when all of these hold:

1. It is on the curated list (allow-list), is a public visitor place, and is not a private home.
2. Reviewed English display name and category.
3. Checked point; polygon or entrance note for beaches, parks, lakes, forts and streets.
4. One record per place (duplicates and sub-features resolved).
5. A short original description with its source recorded.
6. At least one licensed photo with author, licence and a visible credit.
7. Hours either reviewed (source and date) or cleared to unknown.
8. A recorded crowd-source state: mapped, unmapped or unsupported. Unmapped places show "unavailable".
9. Known closure or season rules recorded, with an owner for switching the record off.

"Ready with limited information" means items 1 to 5 and 7 to 9 hold and item 6 does not (honest "photo unavailable"). Whether photo-less destinations may be published is a product-owner decision. `02-geography` gate 2 requires a photo for Scenario A; this audit recommends keeping that gate for wave A, because a premium first session with missing photos in Quiet Nearby also changes which place is featured (`PHOTO_REQUIREMENTS.md` section 5).

## 6. Readiness result

Per-record table: `ENRICHMENT_REQUIREMENTS.csv`. The published file holds the 184 shortlisted rows; the full 5,512-row
version (5,491 catalogue records plus 21 shortlist candidates) stays local (`PUBLICATION_NOTES.md`). Counts below use the full version. Script: `.agents/tasks/rova-regional-destination-audit/agent-g/build_csv.py`.

No destination is READY FOR DISCOVERY or READY WITH LIMITED INFORMATION today, because none has a reviewed description (VERIFIED). The primary category is the first blocker in the order: unpublished, geography, enrichment, crowd source.

| Primary category today | Wave A (54) | Wave B additions (59) | Wave C additions (71) | Shortlist (184) |
|---|---|---|---|---|
| READY FOR DISCOVERY | 0 | 0 | 0 | 0 |
| READY WITH LIMITED INFORMATION | 0 | 0 | 0 | 0 |
| NEEDS ENRICHMENT | 38 | 37 | 45 | 120 |
| NEEDS GEOGRAPHIC VALIDATION | 16 | 22 | 15 | 53 |
| NEEDS CROWD SOURCE VALIDATION (as primary) | 0 | 0 | 0 | 0 |
| SHOULD REMAIN UNPUBLISHED (excursions awaiting approval) | 0 | 0 | 11 | 11 |

NEEDS CROWD SOURCE VALIDATION applies to every in-region shortlist row as a secondary blocker (no BestTime mapping exists; BT-001). The CSV column `category_after_content_and_geo_work` shows it becoming the primary state once the other work is done. The column `expected_after_crowd_validation` (HYPOTHESIS, from `03-besttime/DESTINATION_TYPE_FEASIBILITY.md`) splits wave A as 20 likely READY FOR DISCOVERY, 8 likely READY WITH LIMITED INFORMATION and 26 dependent on validation.

The 5,328 records outside the shortlist are SHOULD REMAIN UNPUBLISHED: 5,136 are not in the curated set, 178 have generic or numbered names, 14 look like private residences or addresses (6 of them reclassified from "not in the curated set" in correction round 1 and 4 in correction round 2, J-33). "Not in the curated set" is a launch-scope statement, not a quality judgement.

Flags and counts are rule-based. No record was checked on the ground.
