# Task backlog

Agent K. Base `main` at `63bcb0e`. Nothing here is implemented. **[PO]** marks a change users would see or that changes an
approved rule; it needs the product owner before work starts. Paths starting `R/` are relative to
`docs/audit/regional-destination-intelligence/`. Order is in `R/IMPLEMENTATION_ROADMAP.md` section 2.

## T01 Integrate the stacked backend branches

| | |
|---|---|
| Scope | PR #11 `fix/sprint4-5-validation-defects` (contract 0.12.0), #13 `backend/p0-connection-lifecycle`, #14 `backend/perf-batch2` (0.13.0), #15 `backend/perf-batch3` (0.14.0). Each is stacked on the previous one; none is merged |
| Why | BT-008: `main` lets anonymous callers trigger paid calls, keeps trigger limits in memory and does not hold a venue after an undetermined charge. LOC-012: consent generation. Migrations `0014` to `0017`. Later tasks edit `quiet.py`, `discovery/service.py` and `crowds/router.py`, which these branches also change |
| Evidence | STATICALLY VERIFIED (`R/00-preflight/REPOSITORY_SNAPSHOT.md` sections 2 to 4; `R/03-besttime/EXISTING_INTEGRATION_AUDIT.md` section 9) |
| Watch | The branches carry older Android code than `main`. Do not revert `android/ui-refresh` work |
| **[PO]** | #11 changes anonymous behaviour (cached data only) and lowers the per-user paid-trigger limit from 30 to 12 a day |
| Done when | Backend tests pass against PostgreSQL 16 and PostGIS, including `tests/besttime/test_service.py`; contract file and hash match; Android builds and its tests pass |
| Owner | Integration owner |

## T02 Non-production catalogue restore

| | |
|---|---|
| Scope | Restore `rova_catalogue_2026-12-26.dump` with `backend/scripts/restore_catalogue.sh` into an empty database. Register `rova-editorial`, `rova-editorial-hours`, `rova-photography` data sources |
| Done when | Checksums match the baseline; `scripts/verify_no_demo_data.py` reports clean; no re-import from Geofabrik (it would change every venue UUID) |
| Depends on | Access to the private release (`R/13-handoffs/DATABASE_SEEDING_HANDOFF.md` section 4) |

## T03 Publication allow-list, launch areas, overrides

| | |
|---|---|
| Scope | A `destination_publication` table (recommended; D1) and launch areas with centre or polygon and aliases. Filter on every read path that now filters `status = 'active'`: discovery list and search, related places, Quiet Nearby, crowd list and heatmap, geofence cells, observation attribution |
| Why | Every active record is served and each catalogue refresh adds new active ones (G2). Publishing the full catalogue also lets `main` pay for any of 5,361 records (COST-05) and shows 14 records that look like private homes or addresses (CAT-09) |
| Evidence | STATICALLY VERIFIED (`R/09-seeding/DESTINATION_SCHEMA_MAPPING.md` section 3) |
| Alternative | Set all other records inactive and repeat after every refresh. No migration, but it overloads "inactive" and the admin API works one record at a time |
| **[PO]** | Changes what every list shows, and the approved Quiet Nearby candidate set (ADR-B034) |
| Done when | With the filter on, each read path returns only published ids; a simulated refresh leaves new records unpublished; a test covers each path |
| Note | With 54 or 113 published records, the nearest-200 candidate cap no longer binds (QA-08), so reordering filters before the cap can wait |

## T04 Import command and pilot

| | |
|---|---|
| Scope | One command: `--dry-run` (default), `--apply` with a pre-image, `--verify`, `--rollback <batch>`. Input `R/09-seeding/DESTINATION_IMPORT_TEMPLATE.csv`. Validations in `R/09-seeding/DESTINATION_SEEDING_PLAN.md` section 4 |
| Why | No API or script writes descriptions, photos, hours or names; the admin API changes only status and the Hidden Gem flag |
| Done when | Pilot of 10 records across the four clusters passes dry run, apply, verify and rollback; a second apply changes nothing; hours per record are measured |

## T05 Catalogue hygiene (part of the pilot and T06)

| | |
|---|---|
| Scope | Resolve duplicates and sub-features inside the launch list (Juhu Beach has two records about 9 m apart at their edges and 2.2 km apart at their points); deactivate the CAT-09 private-home and non-visitor records before any public use; keep the Wikidata job disabled (it would create second records, CAT-06) |
| Note | Duplicate counts (about 1.6 % MH, 3 % BLR) are lower bounds (J-25) |

## T06 Wave A content (parallel track)

| | |
|---|---|
| Scope | For each of 54: reviewed English name, category, checked pin or polygon, 1 to 3 sentence original description, at least 1 licensed photo (3 preferred), reviewed hours or unknown, closure rule where relevant. Checklist `R/07-enrichment/DESTINATION_QUALITY_CHECKLIST.md` |
| Effort | 27 to 108 people-hours (ESTIMATED); 54 to 162 photos |
| Depends on | P1; photo hosting decision (R3). Writing and photography can start before T04 exists |
| Done when | Checklist sections A, B and D pass for every record to be published |
| Note | Publish photos for a whole cluster at once; partial coverage changes which place Quiet Nearby features |

## T07 Unreviewed hours are not "verified" **[PO]**

| | |
|---|---|
| Scope | Server sends `unknown` for imported hours nobody reviewed (no contract change). A third "community" state would be a contract change |
| Why | FINDING-1006: the importer stamps `hours_verified_at` on parsed OSM values, which drive "Open now" |
| Trade-off | Places OSM marks closed will no longer be excluded from alternatives until reviewed hours exist; T06 covers wave A |
| Done when | A test shows imported, unreviewed hours return `unknown`, and reviewed hours from an editorial source still return `verified` after a refresh |

## T08 Explore shows destinations **[PO]**

| | |
|---|---|
| Scope | Render the `discover` section the server already returns; render `no_destinations_in_area` |
| Why | FINDING-510 (UX-01): no user sees any destination on Explore. STATICALLY VERIFIED |
| Depends on | T03, so the list is curated |
| Cost | List reads are cache-only and spend no credits |

## T09 Quiet Nearby correctness

| Part | Change | Finding | Contract | **[PO]** |
|---|---|---|---|---|
| a | Never offer the origin's duplicate, sub-feature or same-name neighbour | 3501, QA-05 | none | no |
| b | Name the distance reference ("from you", "from Juhu Beach") | 3500; LOC-010 for approximate fixes | none (Android) | wording |
| c | `verified_quieter` only for absolute, same-kind evidence on both sides | 1004, CI-05 (contributor and mixed bases) | none | no |
| d | "Low for this place right now" instead of "Quieter than usual", or use the stored live-versus-forecast delta | CI-06, QA-03 | none | yes |
| e | Visible "no crowd data" banner and "Typically …" on tiles | UX-05 | none | yes |
| f | Experience-compatibility and quality gates (religious sites stop matching forts; non-substitutable sites offer a better time) | QA-06, QA-09 | none | yes (ADR-B034) |

Done when the tests listed in `R/06-recommendations/RANKING_RECOMMENDATIONS.md` section 8 pass.

## T10 Supported areas and search

| | |
|---|---|
| Scope | Picker lists supported areas first and matches aliases; search reads `alt_names` and `localized_names`; outside-area state. Android first with a fixed list, then `availability.reason = "area_not_supported"` (a free string, so no schema change) |
| Why | "Bangalore" and "Bombay" find unrelated places; the first "Bengaluru" result is a district point 35 km away with no launch destination in range (SIMULATED); no screen knows which areas are supported |
| **[PO]** | Wording |
| Done when | Tests 1 to 8 in `R/09-seeding/UNSUPPORTED_LOCATION_EXPERIENCE.md` section 6 pass |

## T11 Paid-call readiness

| Part | Change | Finding |
|---|---|---|
| a | Paid calls only for published destinations (follows from T03 if the filter covers the demand routes) | COST-05 |
| b | Scheduled typical-week refresh every 14 days for mapped venues, through the existing single flight | BT-002, CI-09 |
| c | Ledger limits set from `R/08-costs/calculator/` after the owner picks a budget. Current caps (50 a day, 100 a month forecast bucket, 200 total) are below the need of 10 daily users (ESTIMATED) | COST-03 |
| d | Do not retry a rejected match with the same query | BT-011 |
| e | Say "temporarily unavailable" only for mapped venues | UX-07 |
| f | Followers do not inherit the leader's `request_limited` | `R/08-costs/PAID_REQUEST_OPTIMISATION.md` section 1 |
| g | Distinct-venue counter with a stop, if a Pro Venues plan is chosen; alerts that reach a person | COST-06, COST-08 |

Done when the limits match an approved budget, a published-only test passes and a restored database has the current
month's balance checked before the first paid call.

## T12 Controlled BestTime validation (paid, approval required)

| | |
|---|---|
| Scope | `R/03-besttime/CONTROLLED_VALIDATION_PLAN.md`: 12 real records, at most 36 forecast credits, 0 query credits, stop rules S1 to S8 |
| Depends on | P19, T02. Does not depend on T01 |
| Done when | Match state per record, live availability and reconciled credits are written down; venue ids are kept or destroyed as the owner decided |
| Then | Choose the plan; update type ratings; decide P9 |

## T13 Crowd-state screens **[PO]**

| Part | Change | Finding |
|---|---|---|
| a | Featured place from curation or distance when there are no community favourites, never labelled a favourite | UX-02 |
| b | "Quieter nearby" entry on the destination page (contract already accepts `destination_id`) | UX-03 |
| c | Destination page fetches or offers "Check now" | UX-06 |
| d | Fallback messages: everything known is busy (needs a new response field), all closed, no similar place | `R/06-recommendations/FALLBACK_STRATEGY.md` |
| e | Do not sell Plus forecasts for places with no history | `R/10-experience/EMPTY_STATE_MATRIX.md` section 3 |

Parts a to c add paid triggers, so T09 and T11 come first.

## T14 Location release scope **[PO]**

| Part | Change | Finding |
|---|---|---|
| a | If venue detection is off at launch, remove `ACCESS_BACKGROUND_LOCATION` from the release manifest and hide its settings row | LOC-001, LOC-005 |
| b | Align onboarding, notification settings and alert copy with what the app does ("Turn one on from a place's crowd details" names a control that does not exist) | UX-09, LOC-013 |
| c | Footprint verification uses the polygon when one exists (326 MH and 119 BLR polygons reach beyond the default radius) | LOC-007 |
| d | File the fine-location declaration, or use coarse location for discovery | LOC-005 |

## T15 Device and database verification (Local Kiro)

See `R/13-handoffs/LOCAL_KIRO_HANDOFF.md`. Run after T08 to T10 so the screens under test are the launch screens.

## T16 Cache-first Android loading **[PO]**

| | |
|---|---|
| Scope | First load and reconnect read the cache; `fetch=demand` only on an explicit action; render the cached answer before any provider wait |
| Why | FINDING-524 and FINDING-4000 |
| Effect | Users see cached data until they ask. Saves little at scale; reduces budget burn during cold start |
