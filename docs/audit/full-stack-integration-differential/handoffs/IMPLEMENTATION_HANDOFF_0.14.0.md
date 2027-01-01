# Implementation handoff: integrate backend contract 0.14.0 and clear the intended-baseline launch blockers

Status: handoff only. Nothing here has been implemented, merged, seeded or deployed.

| Item | Value |
|---|---|
| Android base | `main` @ `63bcb0e` (contract 0.11.0, minSdk 33) |
| Intended backend | PR #11 → #13 → #14 → #15, head `backend/perf-batch3` @ `68cbe70` (contract 0.14.0, sha256 `a7aabd87540275596d8b60636cb31f600ff5d1ebe98bcba6134e1b30fa43cb8b`) |
| Evidence | `../DIFFERENTIAL_AUDIT_REPORT.md`, `../FINDING_RECONCILIATION_MATRIX.json`, `../NEW_FINDINGS.json`, `../LAUNCH_BLOCKERS_REVALIDATION.json`, `../MERGE_SEQUENCE.json`; full 29-field records for baseline findings are in `docs/audit/full-stack-integration/MASTER_FINDINGS.json` (draft PR #16) |
| Scope | FINDING-7004, 7005, 7010, 1501, 7000, and the 16 launch blockers on Baseline B |

**Line numbers.** Android references are at `63bcb0e`. Backend references marked `main` are at `63bcb0e` (backend there is byte-identical to `21b66d1`); re-locate them by symbol on the integration branch, because #11–#15 change some of these files. References marked with another SHA are at that SHA.

**Verification status.** The findings were verified statically, with backend runtime probes on disposable databases. Nothing was built with the Android SDK, and no end-to-end journey was run. Every acceptance test below must pass on a machine with the Android SDK.

## 1. Rules for the whole change

- **Merge strategy:** use merge commits for #11, #13, #14 and #15, in that order. Squashing #11 causes conflicts in 8, 14 and 15 files for #13, #14 and #15 (`../MERGE_SEQUENCE.json`).
- **No partial deploys:** never deploy #14 without #15 (FINDING-7010). Never serve a 0.12.0+ backend to an app build that lacks `consent_generation` (FINDING-7004).
- **Never merge** `origin/snapshot/rova-pre-integration-audit` (`b9abaf9`). Its backend is historical (contract 0.4.0, migrations stop at 0007).
- **Protected decisions:**
  - Hidden Gems stays UNDER DEVELOPMENT — INTENTIONALLY DEFERRED.
  - minSdk stays 33.
  - The FastAPI + PostgreSQL/PostGIS architecture stays.
  - No new infrastructure.
- **Paid-API safeguards:** no paid provider calls in tests. BestTime stays mocked. Keep the existing PostgreSQL credit ledger, the in-flight cap and the shared circuit breaker from #13/#14.
- **Deploy order:** migrations → server → app. Set `FORWARDED_ALLOW_IPS` for the production proxy (#11, DEF-03).
- **Seeding:** data seeding (Workflow 2) stays a separate workflow. It must happen before general integration work on features, but after the schema prerequisites in section 6.

## 2. Schema migrations 0014–0017 (accounted for)

I checked the revision chain on `68cbe70`. `main` ends at `0013` (`20261228_0013_contributor_secret_epoch.py`). The stack adds exactly four revisions, in a linear chain:

| Rev | File (`backend/migrations/versions/`) | down_revision | Added by | Purpose | Notes |
|---|---|---|---|---|---|
| 0014 | `20261229_0014_consent_generation.py` | 0013 | #11 | `user_consents.generation` | Required by FINDING-7004. The server treats a missing `consent_generation` as 1. |
| 0015 | `20261229_0015_trigger_counters.py` | 0014 | #13 | `trigger_counters`: paid-provider trigger counts shared across workers | — |
| 0016 | `20261229_0016_besttime_week_hours.py` | 0015 | #14, **edited by #15** (+10 −7) | `besttime_venues.week_hours`, a trigger function and a backfill | FINDING-7010: the #14 version cannot be re-run after an interrupted backfill. #15 fixes it in the same revision. Only #15's version may reach a shared database. |
| 0017 | `20261230_0017_destination_name_gist.py` | 0016 | #15 | Destination-name index for search KNN | Deploy together with 0016. |

Migration requirements:
- **M-1:** run `alembic upgrade head` from 0013 to 0017 on a copy of a populated database before production. Record the duration (never measured at production scale).
- **M-2:** the FINDING-7010 acceptance test, in section 3.
- **M-3:** downgrading below 0002 fails on a populated database (FINDING-1514, P3). Rollback plans must stop at 0013 or restore a backup.
- **M-4:** new schema work in this handoff starts at **0018** with `down_revision = "0017"`. This covers FINDING-7000 and, if chosen, the consent-revocation link for FINDING-1501. Create it only on a branch that already contains the full stack, so the chain stays linear.

## 3. Integration findings (must land with the stack)

### FINDING-7004 (P2): `consent_generation` compatibility. Lands in step S1.
- **Problem:** from 0.12.0, an event without `consent_generation` counts as generation 1. After a location withdrawal and re-grant, the `63bcb0e` app's presence events are answered `stale` and silently dropped.
- **Files:**
  - `android/core/data/src/main/kotlin/com/rova/core/data/presence/PresenceEngine.kt:685-695, 735-742` (`QueuedEvent.toDto`) @63bcb0e
  - `android/core/network/src/main/kotlin/com/rova/core/network/dto/PresenceDtos.kt` (`PresenceEventInDto`)
  - `backend/app/domains/crowds/presence.py:82-86` @0159176
  - `backend/app/domains/users/location.py:246-252` @0159176 (`set_authorization`, generation +1 on withdrawal)
  - `backend/app/domains/crowds/schemas.py`
  - migration 0014
- **Fix:** the Android support already exists as commit `c1483b4` on the #11 branch, across 12 files:
  - `ConsentWithdrawals.kt`, `PresenceEngine.kt`, `PresenceModels.kt`, `PresencePorts.kt`, `VenuePresence.kt` in `core/data/.../presence/`
  - `AccountDtos.kt`, `PresenceDtos.kt` in `core/network/.../dto/`
  - `ContractConformanceTest.kt`
  - 4 test files

  `git merge-tree` reports 0 textual conflicts between main and #11. However, this code was never compiled together with the UI refresh. **Required work:** compile and test it on the merged tree, and fix anything the merge broke semantically. No new design is needed.
- **Dependencies:** S1. Shares a release with FINDING-4501, since presence is the background-location feature.
- **Acceptance tests:**
  1. Android unit test: a queued event carries the generation it was observed under.
  2. After withdraw and re-grant, a queued old event is dropped, and new events carry the new generation.
  3. Against a backend at 0014+, events after a re-grant are `accepted`, and events made before the withdrawal are `stale`.
  4. No event from the integrated build is `stale` only because the field is missing.

### FINDING-7005 (P2): Android contract pin and `primary_photo`. Lands in step S3, in the same change as #14+#15.
- **Problem:** after #14, `verifyContractPin` and `ContractConformanceTest` fail. The pin is still 0.12.0, and `QuietAlternativeDto` has no `primary_photo`.
- **Files:**
  - `android/contract/CONTRACT_PIN` (0.12.0 on 68cbe70, lines 5-6)
  - `android/core/network/src/test/kotlin/com/rova/core/network/contract/ContractConformanceTest.kt`: version assertion at lines 32-33 on the merged tree; `requestAndResponseDtosMatchTheirSchemas` about line 91
  - `android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/VerifyContractPinTask.kt:55-73`
  - `android/core/network/build.gradle.kts:35-47`
  - `android/core/network/src/main/kotlin/com/rova/core/network/dto/CrowdDtos.kt:137` (`QuietAlternativeDto`; line 148 already has `primary_photo_url`)
- **Fix:**
  1. Re-pin to `version=0.14.0`, `sha256=a7aabd87…cb8b`.
  2. Set the test's version assertion to `"0.14.0"`.
  3. Add `@SerialName("primary_photo") val primaryPhoto: PhotoDto? = null` to `QuietAlternativeDto`.
  4. Optional, resolves FINDING-2500/523: map it to the alternative card so each card stops needing a detail read for its photo.
- **Dependencies:** S3. FINDING-7004 must already be in.
- **Acceptance tests:**
  1. `./gradlew :core:network:verifyContractPin :core:network:testDebugUnitTest` passes on the integrated tree.
  2. `ResponseDecodingTest` passes with a real 0.14.0 Quiet Nearby response that includes `primary_photo`.
  3. The 0.14.0 gzip and ETag/304 responses for destination detail and boundary decode through OkHttp, and a 304 reuses the cached body.

### FINDING-7010 (P3): migration 0016 correction. Lands in step S3.
- **Problem:** `20261229_0016_besttime_week_hours.py` uses `CREATE FUNCTION`, `ADD COLUMN` and `CREATE TRIGGER` without guards in #14 (`a3d7320:76-95`). #15 fixes this by editing the same revision (`68cbe70:76-98`).
- **Fix:** merge and deploy #14 and #15 together. Never run #14's 0016 on a non-empty shared database. No new migration is needed if that rule holds.
- **Acceptance test:** after a completed 0016, stamp 0015 and upgrade to 0016 again; the exit code is 0. Then `upgrade head` to 0017 succeeds on a populated copy.

## 4. Launch blockers on Baseline B (16)

Resolved on Baseline B, so out of scope here: FINDING-502 (on main) and FINDING-1000 (PR #11, verified when S1 lands: follow `next_cursor` to the end on wishlist, my footprints, notifications and creator referrals; every page returns 200).

| # | Finding | Sev | Owner | Decision needed | Step |
|---|---|---|---|---|---|
| 1 | 7000 Terms acceptance and 18+ | P1 | product/legal → backend + Android | Yes (D-T) | S5 |
| 2 | 1501 Photo deletion and consent revocation | P1 | backend | No | S4 |
| 3 | 1001 `GET /footprints` 500 after deactivation | P1 | backend | No | S4 |
| 4 | 500 Manual area cannot be cleared | P1 | android | Sign-out behaviour | S6 |
| 5 | 539 Footprints cannot be reported | P1 | android | No | S6 |
| 6 | 2002 No referral-code entry | P1 | android | Entry point | S6 |
| 7 | 3500 Quiet Nearby distance from hero | P1 | android | No | S6 |
| 8 | 503 Consent version `pending-b13` | P1 | product → android | Yes (policy text) | S6 |
| 9 | 506 3D terrain advertised | P1 | product → android | Yes | S6 |
| 10 | 4501 Background location declared | P1 | product → android | Yes | S6 |
| 11 | 509 Live build configuration empty | P1 | product | Yes (values) | S7 |
| 12 | 1018 Production not configured | P1 | product/ops | Yes | S7 |
| 13 | 2015 Placeholder launcher icon | P2 | product | Brand masters | S7 |
| 14 | 1002 No current crowd reading | P1 | product | Yes (source, budget) | S7 |
| 15 | 1003 Predictions sold but not producible | P1 | product | Yes | S7 |
| 16 | 3000 Catalogue lacks photos and descriptions | P1 | backend (seeding prerequisite) | Launch areas | S8 |

FINDING-1003 and 1501 are marked stash-dependent in the revalidation. They would differ under `b9abaf9`'s historical backend, which is not authoritative.

### 4.1 FINDING-1501 (P1): photo deletion and consent revocation. Step S4.
- **Problem:** `GET /media/{id}` stays publicly readable (200, `Cache-Control: public, max-age=86400`) after the footprint is deleted, and after consent is revoked. Runtime probe `test_p22` confirmed this on both `main` and `68cbe70`.
- **Files (main):**
  - `backend/app/domains/media/service.py:109-115` (`photo_url`)
  - `backend/app/domains/media/router.py:81-89` (`get_photo`)
  - `backend/app/domains/engagement/router.py:347-355` (`delete_footprint`)
  - `backend/app/domains/discovery/local_awareness.py:370-376`
  - `backend/app/domains/users/service.py:99-110` (`set_consent`; line 82 on 68cbe70)
- **Part 1, deletion and detachment:** restore `cab2a85`'s backend hunks: `media.discard()` and `media.remove_file()` in `media/service.py` (+27), their calls in `engagement/router.py` and `local_awareness.py` (+11). Commit `9302111` removed them. **I checked that they apply cleanly to `68cbe70`** (`git apply --check`). Use a cherry-pick of those hunks, or a revert of `9302111`'s backend hunks; merging `cab2a85` changes nothing because it is already an ancestor.
- **Part 2, revocation (new work):** when photo-sharing consent is revoked in `set_consent`, mark the user's linked media `removed`, or make `get_photo` serve only media referenced by a visible item. Add a purge of never-attached uploads after a grace period. A schema change, if any, goes in 0018.
- **Dependencies:** S3 complete. Shares `engagement/router.py` with FINDING-1001, so do the two in sequence, not in parallel.
- **Acceptance tests:**
  1. Delete a footprint, then an anonymous `GET /media/{id}` returns 404.
  2. Same for a tip.
  3. Replace a footprint photo: the old photo returns 404.
  4. Revoke consent: the photo returns 404.
  5. An owner-private footprint photo is not public.
  6. The shared-photo case: a photo still used by another post stays available.
- **Rollback:** a code-only revert, unless 0018 is added.

### 4.2 FINDING-1001 (P1): footprints fail after destination deactivation. Step S4.
- **Problem:** runtime probe `test_p07` returns 500 on both `main` and `68cbe70`.
- **Files (main):**
  - `backend/app/domains/engagement/router.py:62-67` (`_summaries` returns active destinations only) and `:182` (`_footprint_out` indexes without a fallback)
  - `backend/app/domains/discovery/venues/upsert.py:378-388` (deactivation and merge)
- **Fix:** return summaries regardless of destination status, or a minimal archived summary. On a venue merge, re-point footprints and wishlist items to the surviving destination. No contract change.
- **Acceptance tests:**
  1. List footprints after deactivating a visited destination: 200 with all entries.
  2. After a venue merge, user items remain visible under the survivor.

### 4.3 FINDING-7000 (P1, new): Terms acceptance and 18+ confirmation. Step S5.
- **Problem:** the published Terms require a recorded Terms acceptance and an 18+ confirmation at account creation. Neither the app nor the API has them.
- **Files:**
  - `android/feature/auth/src/main/kotlin/com/rova/feature/auth/SignInScreen.kt:113-150`
  - `android/core/model/src/main/kotlin/com/rova/core/model/Account.kt:64-77`
  - `android/core/data/src/main/kotlin/com/rova/core/data/presence/VenuePresence.kt:134`
  - backend `users/service.py` consent model
- **Decision D-T (product/legal):** confirm the requirement and choose where the step sits (before or after Google sign-in). The alternative is to change the published Terms.
- **Fix:**
  1. Backend: store the accepted Terms version, time and 18+ confirmation, either as a new consent purpose or as account fields (migration 0018). Expose it on `GET /me`, and make the required Terms version server-supplied, as location authorization already does.
  2. This is a contract change, so publish 0.15.0 and re-pin Android in the same change.
  3. Android: an accept-and-confirm step that blocks setup completion until accepted.
- **Dependencies:** S3, FINDING-503 (the same versioning mechanism), and published legal page sources (`rova-landing/` is not on main).
- **Acceptance tests:**
  1. A new account cannot finish setup without accepting the current version and confirming 18+.
  2. `GET /me` returns the accepted version and time.
  3. An outdated accepted version prompts re-acceptance.
  4. `ContractConformanceTest` passes with the new contract.

### 4.4 Android blockers. Step S6 (after S3, on the integrated branch).

| Finding | Files @63bcb0e | Fix | Acceptance test |
|---|---|---|---|
| 500 | `feature/search/.../SearchViewModel.kt:143` (`onResultSelected`, the only `setManualArea` caller); `core/data/.../preferences/DataStoreUserPreferencesRepository.kt` (`setManualArea`); `core/data/.../cleanup/DataCleanup.kt:45-53` (`onSignedOut` does not clear the saved area) | Add a "Use current location" row in the area search (`SearchPurpose.AREA`) that calls `setManualArea(null)` and requests location permission if missing. Product decides whether sign-out clears the area. | ViewModel test: choose an area, then current location; the next load sends lat/lon. Device test: back to device location in 2 taps or fewer. |
| 539 | `core/network/.../service/Services.kt:434` (`flagFootprint`, no caller); `core/data/.../repository/Repositories.kt:211-249` (`FootprintRepository` has no flag method); `feature/footprints/.../FootprintViewModels.kt` | Add a repository method and a Report action on the community footprint detail, calling `POST /api/v1/footprints/{id}/flags` | ViewModel test: the flag sends its reason; success and failure notices show. Every user item shown to others can be reported. |
| 2002 | `core/data/.../plus/PlusRepositories.kt:174` (`applyReferralCode`, no UI caller); `core/navigation/.../DeepLinks.kt:20-49` (no referral link) | Add a referral-code entry (setup step or Settings/Plus dialog) calling the existing method (`POST /api/v1/creators/referrals`). Conversion also needs FINDING-1024 (creator terms) and FINDING-507 (billing). | UI test: the entry calls the endpoint and shows the invalid, late and self errors. A new account applies a code, and the dashboard reflects it (needs S1 for page 2). |
| 3500 | `feature/quietnearby/.../QuietNearbyScreen.kt:455, 578` (bare km); `feature/quietnearby/src/main/res/values/strings.xml:32` (`qn_distance_from`, unused); `core/network/.../mapper/CrowdMappers.kt` (`QuietAlternativeDto.toDomainOrNull`); `core/data/.../crowd/CrowdRepositories.kt` | Android only, no contract change. When the request used `destination_id`, render `distance_from_origin_m` with `qn_distance_from` ("2.3 km from Agonda Beach") and do not map `distance_m` to the user distance. Keep "X km" for lat/lon requests. Ship before any FINDING-3001 hero fallback. Touches the same screen as the optional `primary_photo` mapping in 7005, so coordinate. | Unit test: a `destination_id` response labels "from <hero>". No card shows a bare distance not measured from the user. |
| 503 | `feature/settings/.../PrivacyViewModel.kt:145, 231` (`PENDING_POLICY_VERSION`); `feature/setup/.../SetupPermissionsViewModel.kt:29`; `feature/localawareness/.../PostTipViewModel.kt:213`; `feature/footprints/.../FootprintViewModels.kt:59` | After the policy text is published, send the server-supplied version. Block grants until one exists. Same mechanism as 7000. | No build intended for users sends `pending-b13`. A consent grant sends the server-supplied version. |
| 506 | `feature/offlinemaps/.../OfflineViewer.kt:143`; `feature/plus/src/main/res/values/strings.xml:7, 10` (`plus_feature_terrain_3d`); `android/feature/terrain` holds only `build.gradle.kts` | Remove 3D terrain from the Plus copy and the 3D control until it is built (product decision) | The Plus dialog lists only features the build delivers. |
| 4501 | `core/location/src/main/AndroidManifest.xml:11` (`ACCESS_BACKGROUND_LOCATION`); `feature/settings/.../PrivacyScreen.kt` (`requestBackground`) | Decide whether venue presence ships. If not, remove the permission from the launch variant (`tools:node="remove"` in a launch flavour). If yes, complete the Play declaration, the disclosure text and the Data safety answers. This decides whether FINDING-7004's presence path ships. | The merged manifest of the release variant matches the approved permission list (Gradle check). |

S6 parallel safety: 500 (search, preferences), 539 (footprints, repository), 2002 (plus, setup or settings) and 3500 (quietnearby) touch disjoint modules and can run in parallel. One exception: 539 and 503 both touch `FootprintViewModels.kt`, so run 503 after 539. 503, 506 and 4501 wait for their decisions.

### 4.5 Configuration, product and content blockers. Steps S7 and S8.

| Finding | Files | Required action | Acceptance test |
|---|---|---|---|
| 509 | `android/app/build.gradle.kts:111, 155, 165, 173` (`rovaConfig(...)` with no defaults); `app/.../ui/AppShellViewModel.kt` | Supply the live values: Google OAuth client, production API host, map tile provider, final application ID. Add a release-build check that fails on empty required keys. | A release build signs in and loads Explore against the production API. |
| 1018 | `backend/app/core/config.py` (`Settings.missing_dependencies`); `docs/BLOCKERS.md` | Deploy and configure production: sign-in, billing, push, secrets, disclosure version, `FORWARDED_ALLOW_IPS` | `GET /internal/admin/diagnostics` shows an empty `missing_configuration` for launch features in a staging environment running in live mode. |
| 2015 | `android/app/src/main/res/mipmap-anydpi/ic_launcher.xml:4-5`; brand gate at `android/app/build.gradle.kts:202-204` | Supply the brand masters and replace the drawable | The brand gate passes `assembleLiveRelease`; the icon is checked visually on a device. |
| 1002 | `backend/app/core/config.py` (`besttime_enabled`, `legacy_coordinate_observations_enabled`, `presence_public_enabled`); `crowds/besttime/service.py` | Choose the launch crowd source and budget. Size it from destination opens plus Quiet Nearby hero lookups (FINDING-4000, 4001). No paid calls until a budget is approved. | A stated share of launch-area destinations shows a reading or a labelled typical week, in staging with a fake provider. The existing zero-credit regression tests still pass. |
| 1003 | `backend/app/workers/tasks.py:52-63`; `crowds/engine.py:60-104`; `billing/service.py:147` (`entitlements_view`) | Remove predictions from Plus entitlements and copy, or approve a history source | The entitlement list matches the features live configuration can produce. |
| 3000 | `backend/app/domains/discovery/ingestion.py`; `discovery/venues/open_data.py`, `venues/upsert.py`; `destination_photos` table | A seeding prerequisite (roadmap B0-2): for launch areas only, enrich existing OSM destinations with Wikidata descriptions and Commons photos, matched on the OSM `wikidata=` tag. Never insert destinations from Wikidata. Dry run and per-area counts. Runs in or just before Workflow 2. | 0 duplicate destinations. Every photo has an author, licence and source. A re-run is idempotent. Coverage is reported before and after, per area. |

## 5. Implementation order

| Step | Content | Depends on | Migrations | Gate |
|---|---|---|---|---|
| S0 | Product decisions: D-T (7000), policy text (503), 506, 4501, 1002, 1003, launch areas (3000), config values (509) | — | — | Decisions recorded |
| S1 | On an integration branch off `main`: merge #11 (merge commit). It brings 7004's Android code and resolves 1000, 1010, 1011, 4506, 4511, 2507. | — | 0014 | Android `assembleDebug testDebugUnitTest :app:testDemoDebugUnitTest` plus FINDING-7004 tests; backend `pytest` (609 passed on #11 in the audit) |
| S2 | Merge #13 | S1 | 0015 | Backend pytest; paid-call ledger tests |
| S3 | Merge #14 and #15 together, plus the FINDING-7005 Android change in the same merge | S2 | 0016 (#15 version), 0017 | 7005 and 7010 tests; Android contract tests; backend pytest (685 passed on #15 in the audit); M-1 |
| S4 | Backend fixes on top of S3: 1501 part 1, then part 2, then 1001 (sequential, shared file) | S3 | 0018 only if 1501 part 2 needs it | 1501 and 1001 acceptance tests |
| S5 | 7000: backend, contract 0.15.0, Android | S0 (D-T), S3; before or with 503 | 0018 (or 0019 if S4 used 0018) | 7000 tests |
| S6 | Android blockers 500, 539, 2002, 3500 in parallel; then 503, 506, 4501 once decided | S3 (3500 also after 7005's optional photo mapping) | — | Per-finding tests plus a full Android unit run |
| S7 | Configuration and production: 509, 1018, 2015, 1002, 1003 | S0 | — | Staging diagnostics |
| S8 | 3000 enrichment as part of the Workflow 2 seeding prerequisites (B0-1 to B0-3) | S3, launch areas | — | Dry-run counts |
| S9 | Workflow 4 validation: end-to-end journeys and device testing (Nothing Phone (3a)) | all | — | `docs/audit/full-stack-integration/14-handoffs/WORKFLOW_4_FINAL_VALIDATION.md` |

S1–S3 produce one integration branch. Merge it to `main` only after the S3 gate passes. S4–S6 are ordinary PRs against that result.

## 6. Interaction with database seeding (Workflow 2)

- **Seeding schema:** seeding needs profile fields, an account type, provenance and licence records (FINDING-1502, 1503, 1504, 1505). None of them are on any PR. Their migrations must follow the stack, at 0018 or later, in the same chain as S4/S5, so plan the revision numbers together.
- **Target database:** seed against a database already at the head of the merged stack, not at main's 0013.
- **No seeding workarounds:** FINDING-7000 and FINDING-503 define account-creation records. Seeded editorial accounts must not fake Terms acceptance or age confirmation. Mark them with the account type from FINDING-1502.

## 7. Open points

- **D-T (FINDING-7000):** the legal wording and where the step sits.
- **FINDING-500:** whether sign-out clears the saved area.
- **FINDING-2002:** where the referral entry sits (setup step, Settings, or the Plus dialog).
- **FINDING-1501 part 2:** whether revocation marks media `removed` or visibility is checked when the photo is served.
- **Contract 0.15.0:** who publishes it (FINDING-7000). Backend owns `contracts/`; Android only re-pins.
