# Phase status

## Phase 0 (P0): complete

- Snapshot: `21b66d148f5c474e3d59be78e90ea65ceed542bf`, classified PARTIALLY COMPLETE.
- Deliverables: `docs/audit/full-stack-integration/00-preflight/` (5 files), `ID_REGISTRY.json`, `tests/P0.json`, `tools/audit_run.sh`, `P0/` (registry and snapshot generators).
- `ID_REGISTRY.json` lists `TEST-001` and `TEST-002` as issued by P0.
- Untracked build or cache outputs left in the worktree: none.

## Phase 1: complete

Checkpoint checks: every expected deliverable exists and is non-empty, and every `.json` file parses. No JSON syntax repairs were needed.

| Agent | Deliverables present | Missing | Invalid | Findings | Tests |
|---|---|---|---|---|---|
| A | 8 of 8 | none | none | 39 | 5 |
| B | 7 of 7 | none | none | 30 | 28 |
| C | 7 of 7 | none | none | 22 | 24 |
| D | 5 of 5 | none | none | 18 | 0 |

### ID issues

- No finding ID or test ID is duplicated, and no issued ID is outside its agent's range. No canonical-ownership violation.
- A, B, C and D `NEW_IDS.json` are merged into `ID_REGISTRY.json` with `issuedBy`.
- No confirmed duplicates. Apparent overlaps between D's and P0's `FEAT` IDs, recorded under `apparentDuplicates` in the registry: FEAT-2004/017, 2005/006, 2018/006, 2006/016, 2009/021, 2015/007, 2017/010.
- D renamed some P0 `FEAT` entries in `MASTER_FEATURE_INVENTORY.json`; the registry keeps the P0 names.
- Android (A) and backend (B) `DTO` IDs describe the two sides separately; agent E joins them.

### Untracked build or cache outputs

None shown by `git status` (including ignored paths). Files over 5 MB: none.

### Agent A final report (verbatim)

# Agent A: Android consumer audit (snapshot `21b66d1`, Phase 1)

## Deliverables
All files are written to `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/01-frontend/`. None are missing.

| File | Content |
|---|---|
| `FEATURE_INVENTORY.md` | Android status for `FEAT-001` to `FEAT-022`, plus capabilities that have no screen of their own |
| `SCREEN_INVENTORY.md` | `SCREEN-001` to `044`, plus sheets and dialogs `SCREEN-500` to `514` |
| `USER_INTERACTIONS.md` | What each interaction does, what survives, and where it fails silently |
| `API_REQUIREMENTS.json` | 78 Retrofit operations, 65 of them reached by the app, plus image, map package and map style requests |
| `EXPECTED_DATA_CONTRACTS.json` | 133 data objects and 75 enums, with wire names, nullability and defaults |
| `MOCK_AND_PLACEHOLDER_AUDIT.md` | Placeholders, controls that do nothing and uncalled code |
| `STATE_MANAGEMENT_AUDIT.md` | Local storage, state coverage per screen and data freshness |
| `FRONTEND_FINDINGS.json` | 39 findings with line references |

No production screen is filled from sample data. JSON naming uses explicit `@SerialName` mappings, so I filed no snake_case versus camelCase mismatch.

## Findings by severity
| Severity | Count |
|---|---|
| P0 | 0 |
| P1 | 10 |
| P2 | 18 |
| P3 | 11 |

**P1 findings** (IDs are `FINDING-…`):

| ID | Problem |
|---|---|
| 500 | Once a user picks an area, the app can never go back to device location. The choice also survives sign-out. |
| 502 | Terms and Privacy cannot be opened anywhere in the app. |
| 503 | Consents are recorded against a placeholder policy version, `pending-b13`. |
| 504 | Refer a Friend cannot be completed. Normal users get no code, and nobody can enter one. |
| 505 | Push notifications are not implemented, yet the app offers crowd alerts and a push setting. |
| 506 | ROVA Plus advertises 3D terrain, but Plus users are told it is unavailable. |
| 507 | Live builds cannot sell ROVA Plus because billing is not implemented. |
| 508 | There are no community profiles or profile posts, so the planned ~100 seeded profiles would not be visible. |
| 509 | Live configuration is empty by default. Without a Google client ID, nobody gets past sign-in. |
| 539 | Community footprints cannot be reported from the app. |

## Tests
| Test | What it covers | Status |
|---|---|---|
| `TEST-500` | Android unit tests | BLOCKED: no Android SDK, so no test ran |
| `TEST-501` | Demo and live debug builds | BLOCKED: no Android SDK |
| `TEST-502` | Lint and Gradle guard tasks | NOT EXECUTED |
| `TEST-503` | Instrumented tests | BLOCKED: no SDK or device |
| `TEST-504` | Contract hash matches the pinned value (checked by hand, not through Gradle) | PASS |

Totals: 1 PASS, 0 FAIL, 3 BLOCKED, 1 NOT EXECUTED. The records are in `.agents/tasks/rova-full-stack-audit/tests/A.json`.

## Not verified
- **Android runtime:** nothing was compiled or run, so layouts, navigation, performance and device behaviour come from reading code.
- **Server behaviour:** I did not audit it. I only read the contract and the media upload code that `FINDING-512` depends on (owners cannot load their own photos while pending review).
- **Medium-confidence findings:** `FINDING-511` (Quiet Nearby may have no main place on a fresh database) needs a server check. `FINDING-514` (expired crowd values may stay on screen) needs a device or a UI test.
- **One hypothesis, not filed:** a late "load more" response could add items from an old filter to the Local Awareness or Community Footprints list. It is noted in `STATE_MANAGEMENT_AUDIT.md`.
- **Costs:** how much on-demand crowd lookups spend in BestTime credits (`FINDING-524`) is unknown.
- **Unmerged branches:** `origin/android/initial` adds legal links that may partly resolve `FINDING-502`. I did not review that code.

Hidden Gems notes are in `TMP/hidden-gems/A.md`. Nothing was committed, and the Android, backend and contract sources still match the audited commit.

### Agent B final report (verbatim)

**Agent B (backend) audit is complete.** All seven deliverables are written, and nothing was committed.

The most serious defects:
- **Page 2 returns HTTP 500** for saved places, my footprints, notifications and creator referrals (FINDING-1000).
- **My Footprints fails permanently** for a user once any visited destination is deactivated, which a venue refresh can do (FINDING-1001).
- **No crowd source is enabled by default** (FINDING-1002). Plus crowd predictions also cannot be produced in live (FINDING-1003).

## Deliverables
These are in `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/02-backend/`:

| File | Status |
|---|---|
| `API_INVENTORY.md` | written |
| `API_INVENTORY.json` | written |
| `ACTUAL_DATA_CONTRACTS.json` | written |
| `BUSINESS_LOGIC_INVENTORY.md` | written |
| `EXTERNAL_DEPENDENCIES.md` | written |
| `INCOMPLETE_FEATURES.md` | written |
| `BACKEND_FINDINGS.json` | written |

Intermediate files are under `.agents/tasks/rova-full-stack-audit/`: `tests/B.json`, `B/NEW_IDS.json`, `B/crowd_evidence.md`, `hidden-gems/B.md` and `harness/B/`. The crowd notes are in `B/` because `crowd/` was outside my write scope, so the crowd report owner (Agent G) should read them there.

## Registered endpoints
- **Application routes:** 115, made up of 113 `/api/v1` operations plus `/healthz` and `/readyz`. 32 of them are admin or reviewer routes.
- **Framework routes:** 3 more (OpenAPI schema and docs).
- **Coverage:** all 115 application routes answered a real request against a disposable PostGIS database.
- **Contract:** the committed `contracts/openapi.yaml` (0.11.0) matches the schema generated from the app.

## Findings

| Severity | Count |
|---|---|
| P0 | 0 |
| P1 | 6 |
| P2 | 13 |
| P3 | 11 |

The P1 findings:

| Finding | Problem | Blocks |
|---|---|---|
| 1000 | Page 2 of the four lists returns 500 | integration, launch |
| 1001 | My Footprints fails after a destination is deactivated | launch |
| 1002 | No current crowd reading with default live settings | launch |
| 1003 | Plus sells crowd predictions that live cannot produce | launch |
| 1015 | No model for the planned seeded profiles and travel posts; community footprints are anonymous and need location verification | seeding |
| 1018 | Production is not configured or deployed (sign-in, billing, secrets, hosting) | launch |

Two product questions for the owner:
- **Local Experiences:** the audit brief lists it in the launch proposition, but `ROVA_UI/KIRO_LOCAL.md` excludes it.
- **Seeded content:** you need to decide what the initial content is, because seeding it as footprints would claim visits that never happened.

## Tests

| Status | Records |
|---|---|
| PASS | 11 |
| FAIL | 14 |
| BLOCKED | 2 |
| NOT EXECUTED | 1 |

- **Existing backend suite:** 540 passed, 5 skipped, 2 deselected, 0 failed. Lint, contract check and route-doc check pass.
- **FAIL:** these are all new audit probes that assert the expected behaviour, so each failure reproduces a defect.
- **BLOCKED:** the restored-catalogue tests, and real external providers plus Redis.
- **NOT EXECUTED:** the performance and live-provider tests.

## What I could not verify
- Real behaviour of Google sign-in, Play, Pub/Sub, Firebase, BestTime, S3/R2 and Redis.
- Anything that depends on a deployed environment or production configuration.
- Real destination coverage and data quality, because the venue catalogue dump was not available.
- The rate-limit bypass through a forged `X-Forwarded-For` header (FINDING-1011). I confirmed it by reading the uvicorn source, not against a running server.
- "Verified" opening hours that are really unchecked OpenStreetMap data (FINDING-1006), and the storage and operations findings (1016, 1017). These rest on reading the code.
- How the Android app handles any of these; I did not look at its code.

### Agent C final report (verbatim)

Agent C's database audit is complete, and all seven deliverables are written in `docs/audit/full-stack-integration/03-database/`:
- `DATABASE_INVENTORY.md`
- `DATABASE_INVENTORY.json`
- `ENTITY_RELATIONSHIPS.md`
- `FEATURE_PERSISTENCE_MATRIX.md`
- `GEOSPATIAL_AUDIT.md`
- `MIGRATION_AUDIT.md`
- `DATABASE_FINDINGS.json`

Nothing is committed, and I changed no application source. The disposable database `rova_audit_c` was dropped, and external providers stayed disabled.

**Counts**
- **Tables:** 70 application tables (66 in `public`, 4 in `sensitive`), plus `alembic_version`.
- **Migrations:** 13, with a single head at `0013`.
- **Fresh initialization:** runtime verified on PostgreSQL 16.10 with PostGIS 3.4.3. I found no material drift between the ORM models and the migrated schema.

| Findings | P0 | P1 | P2 | P3 | Total |
|---|---|---|---|---|---|
| Count | 0 | 4 | 9 | 9 | 22 |

| Tests | PASS | FAIL | BLOCKED | NOT EXECUTED | Total |
|---|---|---|---|---|---|
| Count | 10 | 12 | 1 | 1 | 24 |

A FAIL means the behaviour did not meet what a user or operator would expect. These were my own probes, not the repository's test suite.

**P1 findings**
- **FINDING-1500:** listing or editing footprints returns HTTP 500 once one of their destinations is deactivated.
- **FINDING-1501:** photos stay publicly downloadable after their footprint is deleted or sharing consent is revoked.
- **FINDING-1502 (blocks seeding):** the schema has no profile fields (avatar, bio, handle) and no way to mark an account as editorial or demo. Community footprints are anonymous, so seeded profiles would show only as authors of Local Awareness tips.
- **FINDING-1503 (blocks seeding):** a community footprint must claim a verified visit, so editorial posts cannot be seeded truthfully. Local Awareness tips expire after 30 days.

FINDING-1502 and FINDING-1503 need product-owner decisions before the seeding workflow can start.

**Not verified**
- The applied schema version and data of any shared or production database (not executed: the audit rules forbid connecting).
- Restoring the venue catalogue baseline (blocked: the dump is in a private repository), and therefore real catalogue density and query behaviour at real size.
- The venue importer's merge and deactivation paths (read in source only).
- Backup and restore.
- Android local persistence, which belongs to Agent A.
- Whether the Android app reuses the same idempotency key when a user retries a post.

Test records are in `.agents/tasks/rova-full-stack-audit/tests/C.json`, issued IDs in `C/NEW_IDS.json`, and Hidden Gems notes in `hidden-gems/C.md`.

### Agent D final report (verbatim)

**Agent D (features and journeys) is complete.** All five deliverables are written. I worked from source only: nothing was built, run or committed.

Deliverables are in `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/04-product/`:

| File | State |
|---|---|
| `MASTER_FEATURE_INVENTORY.json` | Written |
| `USER_JOURNEY_MAP.md` | Written |
| `NAVIGATION_MAP.md` | Written |
| `UNFINISHED_INTERACTIONS.md` | Written |
| `PRODUCT_FINDINGS.json` | Written |

Intermediate files are under `.agents/tasks/rova-full-stack-audit/`: `D/NEW_IDS.json` (includes the `S17-nn` to `JOURNEY` mapping), `D/build.py` (generates the JSON files), `hidden-gems/D.md`, `crowd/D.md` and an empty `tests/D.json`.

**Counts**

| Item | Count |
|---|---|
| Features found in code | 37 (30 present, 5 partial, 2 declared only) |
| Launch-scope features | 35 |
| Deferred features (Hidden Gems) | 1 |
| Debug-only features | 1 |
| Recorded as not present (community profiles/posts, Local Experiences, destination filters, destination sharing) | 4 |
| Journeys | 45 (24 from spec §17, 21 found in code) |
| Orphaned screens | 3 declared routes with no screen (3D terrain and two debug routes) |
| Built screens with no way to reach them | 0 |
| Findings | P0: 0, P1: 9, P2: 6, P3: 3 |

**P1 findings**

| ID | Problem |
|---|---|
| FINDING-2000 | ROVA Plus lists "Advanced 3D terrain", but no 3D renderer exists. |
| FINDING-2001 | Plus crowd predictions need at least 6 weeks of contributor data, so they will show as unavailable at launch. |
| FINDING-2002 | No screen lets a new user enter a referral code, so verified referrals cannot happen. |
| FINDING-2004 | After choosing a manual area, the user cannot return to device location, even after logout. |
| FINDING-2005 | Terms and Privacy on sign-in do nothing, and Settings has no privacy policy link. |
| FINDING-2006 | Shared Community Footprints (photos and text) have no report button. |
| FINDING-2007 | The app offers push notifications and crowd alerts but never registers a push token. |
| FINDING-2008 | The plan to seed about 100 profiles and posts has nowhere to appear: community content is anonymous and there are no profiles or posts. |
| FINDING-2017 | A live build cannot sign anyone in until the Google OAuth client IDs exist, and there is no guest mode. |

**Decisions for the product owner**

- What should Workflow 2 seed, given there are no public profiles (FINDING-2008)?
- Should ROVA Plus be sold at launch? Terrain is missing, predictions will be empty, and Hidden Gems is deferred.
- Should Explore, onboarding and the Plus offer keep promoting Hidden Gems while it is deferred?
- Should "Refer a Friend" keep opening the Creator Programme application (FINDING-2003)?
- Does the exclusion of Local Experiences still stand? The audit brief lists it, but the approved app spec excludes it.

**Not verified**

- Android behaviour at runtime, including layout, accessibility and process recreation.
- Whether published offline map packages, a map style URL, catalogue content or store products exist in any live environment.
- Open PRs #11 to #14 and the `android/initial` commit are not in the snapshot. That commit appears to add the missing legal links.
- Whether journeys work end to end. That is Agent G's job.
- Some screens I read mainly through their view models and click handlers, not every line of layout code.

### Secret scan

AUD and TMP: 3 pattern matches, all synthetic placeholder values in the disposable-database harness under `harness/C/`. 0 real secrets, nothing redacted.

## Phase 2: complete

Checkpoint checks: every expected deliverable exists and is non-empty, and every `.json` file parses. No JSON syntax repairs were needed.

| Agent | Deliverables present | Missing | Invalid | Findings | Tests |
|---|---|---|---|---|---|
| E | 10 of 10, plus `crowd/E_CROWD_CONTRACT_NOTES.md` | none | none | 8 (P2 2, P3 6) | 10 (PASS 7, FAIL 2, BLOCKED 1) |
| F | 10 of 10 | none | none | 4 (P1 2, P2 2) | 10 (PASS 8, BLOCKED 2) |

### ID issues

- No finding ID or test ID is duplicated (121 findings, 79 tests across all agents so far), and no ID is outside its agent's range. No canonical-ownership violation.
- E (107 IDs) and F (35 IDs) `NEW_IDS.json` are merged into `ID_REGISTRY.json` with `issuedBy`.
- Apparent overlaps (not confirmed duplicates), added to `apparentDuplicates`: FINDING-2501/503; FINDING-3000/1505/1518; FINDING-3001/511.

### Secret scan

AUD and TMP: 24 pattern matches, all redaction markers or synthetic placeholder values in captures and disposable-database harnesses. 0 real secrets, nothing redacted. The pattern set is broader than Phase 1's, so it also matches Phase 1 captures.

### Untracked build or cache outputs

`TMP/harness/E/gen/__pycache__/` is left in place and not committed. Files over 5 MB: none.

### Agent E final report (verbatim)

# Agent E: API contract reconciliation (Phase 2)

At snapshot `21b66d1`, no Android request or backend response is structurally incompatible, and every one decodes or passes validation. The problems I found are about meaning and configuration, not the wire format.

## Deliverables
All ten are written to `docs/audit/full-stack-integration/05-contracts/`; none is missing:

- `API_COMPATIBILITY_MATRIX.md` and `API_COMPATIBILITY_MATRIX.json`
- `FIELD_LEVEL_MISMATCHES.json`
- `MISSING_ENDPOINTS.md`, `UNUSED_ENDPOINTS.md`
- `ERROR_CONTRACT_AUDIT.md`, `CONTRACT_DRIFT.md`, `PROPOSED_CANONICAL_CONTRACT.md`
- `CONTRACT_TEST_FIXTURES/` (23 files including a README with re-run and on-device instructions)
- `CONTRACT_FINDINGS.json`

I also wrote:
- `TMP/crowd/E_CROWD_CONTRACT_NOTES.md` for Agent G
- `TMP/hidden-gems/E.md`
- `TMP/tests/E.json`
- `TMP/E/NEW_IDS.json` (107 IDs, all in the 2500–2999 range)
- harness sources under `TMP/harness/E/`

## Counts

| Item | Count |
|---|---|
| Endpoints compared (Android operation joined with its backend route) | 78 |
| Fully compatible endpoints | 48 |
| Compatible but with a meaning-level issue | 26 |
| Compatible on page 1 only (page 2 returns HTTP 500) | 4 |
| Incompatible endpoints | 0 |
| Field records | 705, in 133 schemas |
| Compatible field records | 686 |
| Field records with a meaning-level mismatch | 19 |
| Field records with a structural mismatch | 0 |
| Field-level mismatch records | 11 (CONTRACT-2700 to 2710) |
| Android calls with no backend route | 0 |
| Data Android needs that no operation provides | 8 rows in `MISSING_ENDPOINTS.md` |
| Backend routes Android never calls | 37 (32 admin, 1 deprecated, 1 ingest, 1 webhook, 2 health) |
| Android operations with no production caller | 13 of 78 |

## Findings by severity

| Severity | Count | IDs |
|---|---|---|
| P0 | 0 | |
| P1 | 0 | |
| P2 | 2 | 2500, 2502 |
| P3 | 6 | 2501, 2503, 2504, 2505, 2506, 2507 |

The two P2 findings:
- **FINDING-2500:** Quiet Nearby alternatives arrive without photo attribution. Android hides those photos and fetches each destination again to find a credited one. An unmerged branch (`origin/backend/perf-batch2`) already adds the missing field.
- **FINDING-2502:** user photo and offline-map URLs are built from `ROVA_API_BASE_URL`. It defaults to `http://localhost:8000`, is not checked in live mode, and is not mentioned in the deployment docs. If it is missed, user photos and map downloads fail in production.

Phase 1 findings I checked rather than re-filed are listed under `verifiedPhase1Findings` in `CONTRACT_FINDINGS.json`. The most important: I reproduced the page-2 HTTP 500 of FINDING-1000 for wishlist, my footprints and notifications.

## Real compatibility harness: it ran
The backend side ran in a disposable `rova_audit_e` database with synthetic data, providers disabled; the database was dropped at the end of each run. The Android side was compiled on a plain JVM outside the Android build plugin, because there is no SDK.

| Status | Count | Tests |
|---|---|---|
| PASS | 7 | 2500, 2501, 2502, 2503, 2505, 2507, 2508 |
| FAIL | 2 | 2504, 2506 |
| BLOCKED | 1 | 2509 |

- **Repository's own network tests (TEST-2500):** 59 of 59 passed on the plain JVM.
- **Backend responses into Android (TEST-2503):** 144 responses captured. Of the 95 JSON success responses, all 95 decoded and passed through the app's mapping code, with 0 failures and 0 unreadable timestamps.
- **Nine crowd states (TEST-2507):** none showed an expired or unknown value as current or quiet.
- **Android requests into the backend (TEST-2504, FAIL):** of 85 Android-encoded requests, 81 were accepted and none was rejected for its shape. Three of the four refusals are intended. The fourth is a real mismatch: a placeholder disclosure version `pending-b13` returns 422 (FINDING-2501). No screen calls that code path today.
- **Contract file versus backend (TEST-2505):** `contracts/openapi.yaml` and the schema the app generates have 0 differences.
- **Pagination (TEST-2506, FAIL):** page 2 returns 500 on 3 of the 7 lists tested.

## What I could not verify
- **Android on a device (TEST-2509, BLOCKED):** there is no SDK or emulator, so I could not check how the app shows these values, and the Android build itself was not run.
- **Real BestTime data:** only synthetic cache rows were used.
- **Production values:** `ROVA_API_BASE_URL`, the disclosure version and other live settings are unknown.
- **Responses never seen at runtime:** 27 response fields never appeared in a captured response, mostly items inside empty lists (prediction windows, ledger entries, OSM references). They are compared on paper only.
- **Not re-run:** page 2 of creator referrals (Agent B reproduced it), Agent B's HTTP 500 cases for malformed cursors, and the 413 file-too-large response.
- **Branch-only material:** contracts 0.12.0 and 0.13.0 on unmerged branches were inspected from their diffs only, not built. On `origin/backend/perf-batch2`, the Android contract pin (0.12.0) does not match that branch's own 0.13.0 contract.

### Agent F final report (verbatim)

# Agent F: data seeding and content readiness audit (snapshot `21b66d1`, Phase 2)

The current schema cannot hold the planned ~100 profiles with posts and images. The first real user would see an app with no photos, no descriptions and no community content.

## Deliverables

All ten files are written to `docs/audit/full-stack-integration/06-data-readiness/`. None are missing.

| File | Content |
|---|---|
| `SEEDING_READINESS_AUDIT.md` | Main report: each §16 question answered, 100-profile sizing, insertion route, minimum prerequisites, Hidden Gems section |
| `CONTENT_DEPENDENCY_MATRIX.md` | Content dependencies `DEP-3000` to `DEP-3020`, and a matrix per app section |
| `INITIAL_CONTENT_REQUIREMENTS.md` | What Workflow 2 may and may not create per launch area, load order, verification |
| `INITIAL_PROFILE_REQUIREMENTS.md` | What a profile is today, options (a), (b) and (c), rules that apply to all of them |
| `IMAGE_STORAGE_REQUIREMENTS.md` | Destination photos versus user media, what Android needs, seeded-image requirements |
| `GEOGRAPHIC_COVERAGE.md` | Catalogue per country, Goa-only curated data, search radii and candidate caps |
| `EMPTY_EXPERIENCE_AUDIT.md` | Status of each section for the first user, and each §16 condition |
| `SEEDING_BLOCKERS.md` | Product decisions PD-1 to PD-4, prerequisites B0-1 to B0-9, and integration items that are not seeding blockers |
| `SEEDING_WORKFLOW_HANDOFF.md` | Input for Agent K's Workflow 2 handoff |
| `DATA_READINESS_FINDINGS.json` | 4 findings, all 29 schema keys |

Also written under `.agents/tasks/rova-full-stack-audit/`: `tests/F.json`, `F/NEW_IDS.json` (35 IDs), `F/` probe logs and generator, `harness/F/test_agentf_empty.py` and `hidden-gems/F.md`.

**Note for the checkpoint:** git ignores these `.agents` files, so the checkpoint has to add them explicitly.

## Can the schema hold ~100 initial profiles with posts and images?

**No.** Only bare account rows can be stored.

- **No profile fields:** `users` has only a display name, status, market, onboarding date and timestamps (TEST-3007). There is no handle, bio, avatar, account type or post entity.
- **No multiple images and no public profile** on either the backend or Android (FINDING-1502, 1015, 508, 2008).
- **Footprints are anonymous** (TEST-3003: the feed item has no author field). A shared footprint must also claim a verified visit; the database rejected an unverified one (TEST-3007).
- **Tips expire:** Local Awareness tips disappear after 30 days, and free users see only the 5 newest per area (TEST-3005).
- **Where profiles would show:** only as the author name on Local Awareness tips.
- **The 100 target does not match the screens.** Most of what a user sees is capped per area, not per profile: 5 tips, 3 Quiet Nearby alternatives, 3 carousel places, 6 related places. The Community Footprints feed shows 100 per page but can only hold real verified visits. So sizing should be per launch area, and no launch areas have been named (FINDING-3002).

## Minimum seeding prerequisites

These are kept separate from integration work.

1. **PD-1, content form.** Choose one:
   - (a) editorial destination content only (descriptions and licensed photos);
   - (b) (a) plus clearly labelled editorial tips from editorial accounts;
   - (c) public profiles and posts, which is new scope.
2. **PD-2:** name the launch areas.
3. **B0-1:** get access to the private catalogue dump, then restore the catalogue and timezones.
4. **B0-2:** match Wikidata descriptions and Commons photos to existing OSM destinations. The current job creates duplicate destinations instead (FINDING-3000, 1507).
5. **B0-3:** stop labelling opening hours parsed from OSM as "verified" (FINDING-1006).
6. **Only for option (b):**
   - B0-4: add an account type and content provenance;
   - B0-5: allow editorial items without a verified visit, with their own validity rule;
   - B0-6: build a dedicated seed command with dry run and rollback.
7. **B0-7:** an image host, only if ROVA uses its own photos.
8. **Launch content:** B0-8 offline map packages per area, B0-9 legal documents.

Option (a) needs no schema change and is the smallest truthful route. Inserting content through the current public APIs is not possible: they need a Google sign-in and a real device location next to the place. The admin API has no route to create content.

## Counts

**Content dependencies (21 in total):**
- Missing on a freshly deployed live database: **17**.
- Still missing after the catalogue is restored: **15**.
- Of those 15, 5 can only come from real users or providers and must never be seeded: crowd data, prediction history, the favourites signal, verified footprints and community summaries.
- 1 cannot be represented without new scope: profiles.
- 9 can be supplied as clearly identified editorial, legal or operator content.

**Sections empty to the first real user** (catalogue restored, no other content, location granted):
- **10 content sections are empty:**
  - the Quiet Nearby hero (needs 3 distinct users to save a place, FINDING-3001);
  - crowd levels and crowd predictions;
  - destination photos and descriptions;
  - the community summary on destination detail;
  - Local Awareness and Community Footprints;
  - Offline Maps (FINDING-3003);
  - help topic answers.
- **2 are partly filled:** Quiet Nearby alternatives (unverified, no photos) and opening hours.
- **1 is closed:** the Creator programme, until its terms are published.
- **5 personal sections** are empty, as for any new account.

On a database with nothing loaded, every discovery surface is empty (TEST-3000).

## Findings by severity

| Severity | Count | IDs |
|---|---|---|
| P0 | 0 | |
| P1 | 2 | 3000 (no photos or descriptions in the catalogue; blocks seeding and launch), 3001 (community-signal sections stay empty and cannot be seeded truthfully) |
| P2 | 2 | 3002 (launch areas not defined; blocks seeding), 3003 (Offline Maps empty until packages are built per area) |
| P3 | 0 | |

## Tests

| Status | Tests |
|---|---|
| PASS | 8 (TEST-3000 to 3007) |
| BLOCKED | 2 (TEST-3008, TEST-3009) |

- The 8 probes ran on a disposable `rova_audit_f` database with synthetic rows. The database and its data were thrown away when the run ended. A PASS means the server behaved as the code reading predicted; it does not mean the experience is acceptable.
- Two earlier runs failed because of mistakes in my own probe code. I fixed the probes and re-ran them, and the record says so.

## Not verified

- **Real coverage per launch area:** catalogue density, photo and opening-hours coverage. The catalogue dump is in a private repository (TEST-3008 BLOCKED), so I used the repository's own documented counts, including 0 photos.
- **Android empty and editorial states:** not run, because there is no Android SDK here (TEST-3009 BLOCKED). Android behaviour comes from reading code.
- **Loading Wikimedia photos directly in the app:** whether this is acceptable at production volume is a hypothesis I did not check.
- **Shared or production databases:** not contacted.

Nothing was seeded or committed. No paid provider was called, and the Android, backend and contract sources are unchanged from the audited commit. The secret scan found 0 matches. Hidden Gems seeding needs are recorded separately in section 9 of the main report and in `hidden-gems/F.md`, and are left out of every count above.

## Phase 3: complete (integration, performance, reliability), plus testing consolidation

Checkpoint checks (Agent T): every expected deliverable of G, H and I exists and is non-empty, and every `.json` file under AUD and TMP parses. No JSON syntax repairs were needed. No audit finding was changed.

| Agent | Status | Deliverables present | Missing | Invalid | Findings | Tests |
|---|---|---|---|---|---|---|
| G | complete | 10 of 10 (6 in `07-integration/`, 4 in `10-crowd-intelligence/`) | none | none | 4 (1 integration, 3 crowd; P2 3, P3 1) | 17 (PASS 11, FAIL 5, BLOCKED 1) |
| H | complete | 8 of 8 | none | none | 4 (P2 2, P3 2) | 17 (PASS 12, FAIL 1, BLOCKED 3, NOT EXECUTED 1) |
| I | complete | 5 of 5 | none | none | 17 (P1 1, P2 6, P3 10) | 19 (PASS 10, FAIL 6, BLOCKED 1, NOT EXECUTED 2) |

### ID issues

- No finding ID or test ID is duplicated (146 findings, 135 test records across all agents), and no issued ID is outside its agent's range. Every finding and test record has its required keys.
- G (21), H (21), I (36) and T (3) `NEW_IDS.json` are merged into `ID_REGISTRY.json` with `issuedBy`; no clash.
- Open lead with no finding: TEST-4011 (FAIL). H passed it to G, which ran in parallel; neither findings file records it. For J.

### Isolation note

G reports that one search command also matched a file in `09-reliability/` and showed it the title of FINDING-4508 while G and I ran in parallel. G states it read nothing else and was not influenced.

### Testing consolidation (T)

- Deliverables in `AUD/11-testing/`: `TEST_EXECUTION_REPORT.md`, `TEST_RESULTS.json`, `MISSING_TEST_COVERAGE.md`, `ANDROID_LOCAL_TEST_HANDOFF.md`, `CONTRACT_TEST_PLAN.md`, `CONTINUOUS_INTEGRATION_RECOMMENDATIONS.md`.
- 135 records: 113 executed (73 PASS, 40 FAIL), 16 BLOCKED, 6 NOT EXECUTED, 0 NOT APPLICABLE.
- T ran the two suites or checks no agent had run: the CI dependency audit (TEST-5000, PASS) and `scripts/smoke_demo_http.sh` (TEST-5002, BLOCKED: 9 of 10 checks ok, the map check needs `pmtiles`). The `docker-timezones` workflow is recorded as BLOCKED (TEST-5001). The disposable `rova_audit_t` database was dropped.

### Secret scan

AUD and TMP, 287 files: 3 pattern matches, all synthetic placeholder values in `harness/C/run.sh` (the same three reported in Phase 1). 0 real secrets, nothing redacted. The patterns cover private key blocks, provider and cloud API keys, GitHub tokens, three-part JWTs, bearer headers, token fields, password assignments, credentialed connection strings and `ROVA_*` secret assignments.

### Untracked build or cache outputs

`TMP/harness/E/gen/__pycache__/` is left in place and not committed. No other untracked build or cache output, including ignored paths. Files over 5 MB: none.

### Agent G final report (verbatim)

# Agent G: end-to-end integration and crowd intelligence (Phase 3)

All 10 deliverables are written. I traced the 24 §17 journeys against the audited snapshot (`21b66d1`), but **no journey is verified end to end at runtime**: with no Android SDK, emulator or device, the screens, ViewModels and on-device storage were checked by reading code only.

## Deliverables
None are missing.

| Folder | File |
|---|---|
| `07-integration/` | `END_TO_END_JOURNEYS.md` |
| | `INTEGRATION_TRACE_MATRIX.json` |
| | `BROKEN_CONNECTIONS.md` |
| | `MISSING_FUNCTIONALITY.md` |
| | `RUNTIME_TEST_RESULTS.md` |
| | `INTEGRATION_FINDINGS.json` |
| `10-crowd-intelligence/` | `CROWD_DATA_TRACE.md` |
| | `CROWD_TRUSTWORTHINESS_AUDIT.md` |
| | `QUIET_ALTERNATIVE_AUDIT.md` |
| | `CROWD_FINDINGS.json` |

In TMP I also wrote `tests/G.json`, `G/NEW_IDS.json` (21 IDs), `hidden-gems/G.md`, the run captures in `G/`, and the harness in `harness/G/`.

**How the runtime checks worked:**
- **Backend:** the audited FastAPI app ran on 127.0.0.1, driven over real HTTP with the request sequences the Android code sends.
- **Database:** `rova_audit_g`, created fresh for each run and dropped afterwards. The live-mode runs used it empty and then with synthetic `TEST AuditG` rows; the demo-mode runs used the repository's own demo seed.
- **Android:** the real Android network code (token refresh, Retrofit, JSON decoding and the mapping into app models) was compiled on a plain JVM and called the same server.
- **Providers:** BestTime stayed disabled and Google sign-in used a synthetic key, so no paid call was made.

## Journeys
| Verification | Count | Journeys |
|---|---|---|
| Fully verified at runtime end to end | 0 | |
| Server plus Android network code at runtime | 12 | 03, 06, 07, 08, 09, 10, 11, 13, 14, 21, 22, 24 |
| Server only at runtime | 8 | 01, 02, 04, 12, 16, 17, 18, 23 |
| Feature absent, confirmed by a 404 | 2 | 05, 15 |
| Code reading only | 2 | 19, 20 |
| On-device steps blocked | all 24 | TEST-3516 |

| Outcome | Count | Journeys |
|---|---|---|
| Works | 2 | 09, 17 |
| Works with defects | 17 | |
| Broken | 1 | 16 (Refer a Friend) |
| Not present | 2 | 05 (Local Experiences), 15 (community profiles and posts) |
| Deferred | 1 | 04 (Hidden Gems) |
| Not determined | 1 | 19 (tab switching needs a device) |

## Findings
I filed four new findings: P0 0, P1 0, P2 3, P3 1. Findings from other agents that my runs reproduced are cited by ID, not filed again; for example, wishlist page 2 returns HTTP 500, so a user with more than 100 saves never gets them on a new device (FINDING-1000).

| ID | Severity | Crowd | Problem |
|---|---|---|---|
| FINDING-3500 | P2 | yes | Quiet Nearby shows each alternative's distance from the hero place as if it were the user's. In the demo, Cola Beach shows "2.3 km" but is 7.9 km from the user. |
| FINDING-3501 | P2 | yes | Duplicate records for one place are offered as separate alternatives, twice among the three cards shown. |
| FINDING-3502 | P2 | no | A chosen area is searched as a 25 km circle around one point, not the area itself. "South Goa" returned North Goa places and none of its southern beaches. |
| FINDING-3503 | P3 | yes | Onboarding and Quiet Nearby promise live, real-time crowd insight, but the default live setup has no crowd source. The product owner has to decide. |

Crowd findings by severity: P2 2, P3 1. No unknown, missing or expired crowd value appeared as "low", zero or "live" in any run. The main crowd risk remains FINDING-1002: no live crowd source is switched on by default.

## Tests
17 records: 11 PASS, 5 FAIL, 1 BLOCKED.

| Status | Tests |
|---|---|
| PASS | TEST-3500, 3501, 3503, 3504, 3505, 3506, 3507, 3508, 3509, 3510, 3515 |
| FAIL | TEST-3502, 3511, 3512, 3513, 3514 |
| BLOCKED | TEST-3516 (device-level steps) |

- **What a FAIL means:** each one is an audit probe written for this phase, and it reproduces a filed finding.
- **Repeated runs:** the live run was done twice (one dry run without the Android step) and the demo run twice (the first had a bug in my harness). Only the second run of each is recorded.

## What I could not verify
- **On screen:** anything drawn on the device, plus navigation, tab switching, backgrounding, process death, and the behaviour of the app's local storage and background sync.
- **External providers:** real BestTime, Google, Play, FCM and storage behaviour, including real crowd responses and credit use.
- **Real catalogue:** behaviour on the real venue catalogue, whose dump is in a private repository.
- **Performance:** latency and frame timing.

## Scope notes
- **Phase 3 isolation:** one search command I ran across the audit folders also matched a file in `09-reliability/` and showed me the title of FINDING-4508. I read nothing else from 08 or 09, and it did not influence my findings.
- **Source and commits:** the application source is unchanged from the audited commit, and nothing was committed.
- **Secret scan:** 0 real secrets. The only matches were pagination cursors, capture redaction markers and one synthetic e-mail address.

### Agent H final report (verbatim)

# Agent H: performance, networking, caching and cost audit (Phase 3)

All eight deliverables are written. The backend held up well: SQL statement counts stay the same as lists grow, and no path spends paid credits without limit. The main problems are on the Android side: the Quiet Nearby tab waits for paid-provider calls before it shows anything, and the default BestTime limits run out after about 16 new lookups a day.

## Deliverables
All are in `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/08-performance/`. None is missing.

- `NETWORK_REQUEST_MATRIX.md`
- `CACHE_COHERENCE_AUDIT.md`
- `DATA_FRESHNESS_AUDIT.md`
- `PREFETCH_AUDIT.md`
- `PAID_API_CONSUMPTION_AUDIT.md`
- `PERFORMANCE_REGRESSION_RISKS.md`
- `DEVICE_TEST_REQUIREMENTS.md`
- `PERFORMANCE_FINDINGS.json`: 4 findings with all 29 schema keys, plus the 14 earlier findings I re-checked and cite instead of filing again.

Other files I wrote:
- `TMP/tests/H.json`
- `TMP/H/NEW_IDS.json` (21 IDs, all in the 4000–4499 range)
- `TMP/H/measurements.jsonl` (raw measurements), plus the harness logs and `perf-results.json`
- `TMP/H/crowd_notes_for_G.md`
- `TMP/hidden-gems/H.md`
- `TMP/harness/H/` (`test_agenth_perf.py`, `run.sh`)

## Freshness values

All four values exist on the server only. The contract defines the `Freshness` object but none of these durations, and the Android app does not use any of them to reuse a response or skip a request.

| Value as referenced | What it actually is | Source |
|---|---|---|
| Explore reuse 300 s | `DISCOVERY_MAX_AGE = 300`; the response says "fresh for 300 s" and gives no observation time. Also used by hidden gems and `/destinations` | `discovery/service.py:44-51`; measured in TEST-4008 |
| Crowd reuse 120 s | `CROWD_MAX_AGE = 120` for crowd conditions, heatmap and Quiet Nearby; Local Awareness and Community Footprints also use 120 s | `crowds/router.py:58-65`; measured |
| Estimated crowd about 60 min | Contributor estimates last 60 min after their 15-minute window ends. BestTime live readings last until the end of the venue's local clock hour, at most 60 min | `config.py:75,120`, `engine.py:185,256`, `besttime/service.py:504-505`; measured (60.0 min) |
| Source-dependent 5–240 min | `valid_for_minutes` must be between 5 and 240 (also in the contract) | `crowds/schemas.py:300`, `openapi.yaml:11053-11057`; measured: 4 and 241 rejected |

The only "300 s" in Android is the Map discovery crowd poll, which is a background refresh interval.

**Is stale crowd data shown as live?**
- The server never sends an expired crowd level; expired rows come back as `unavailable/stale`.
- Android hides a level once its `valid_until` passes, but only when the screen is redrawn. A screen left open can keep showing an expired level (FINDING-514, already filed).
- BestTime readings are labelled "Live" for the whole provider hour, so a reading from hh:05 still says "Live" at hh:59. That is how BestTime's hourly product works; whether the UI should show its age is a UI decision.

The six freshness concepts are kept apart in `DATA_FRESHNESS_AUDIT.md` §2. One measured example of why they matter: an Explore response marked fresh for 300 s carried a crowd item that expired after 60 s.

## Paid API consumption
There are **5 risks**:
- **FINDING-1010** (anonymous callers can trigger paid lookups): already filed.
- **FINDING-1011** (forged `X-Forwarded-For` bypasses the per-IP limit): already filed.
- **FINDING-524** (Android asks for a paid lookup on routine opens): already filed.
- **FINDING-4002**, new: every repeat request counts toward a venue's "hot" status, which drives paid refreshes. It costs nothing with the current app and default settings.
- **FINDING-4001**, new: the default limits run out early. This is a budget risk rather than overspending.

**No uncontrolled consumption was found**: every path stops at the PostgreSQL credit budget. With the provider enabled through the fake client:
- **Prefetching, lists, maps and search:** 0 paid calls across 15 reads.
- **Recomposition:** 0 calls.
- **Duplicates and resends:** 1 forecast plus 1 live call.
- **Simultaneous users on one venue:** 1 forecast plus 1 live call.
- **Refreshes within the same hour:** 0 calls.
- **Failed requests:** one call per venue, then a 30-minute backoff; the circuit breaker opened after 5 failures.
- **Photo enrichment:** no paid provider is involved.

## Journeys that could make navigation slow
- **First open of the Quiet Nearby tab (FINDING-4000, P2):**
  - The tab waits for `/explore`, then for a paid lookup that can make up to 8 provider calls in a row, before it shows anything.
  - The order of the calls was measured with the fake provider. How long they take with the real provider is an estimate from the repository's own BestTime figures: about 5–7 s typically, about 79 s at the worst documented latency.
  - The Android read timeout is 30 s, so in the worst case the alternatives show as "unavailable" on a working connection.
- **Explore and Quiet Nearby wait for the network** even when a valid saved copy exists, and both request `/explore` (FINDING-522).
- **Quiet Nearby makes up to about 13 requests per load** (FINDING-523, FINDING-2500).
- **The splash screen can wait up to about 4 s** for session restore and two 2-second profile timeouts. This is a bound read from the code, not a measurement.
- **Switching tabs after the first visit sends no requests.**

## Findings by severity

| Severity | Count | Findings |
|---|---|---|
| P0 | 0 | |
| P1 | 0 | |
| P2 | 2 | 4000 (Quiet Nearby blocks on paid calls), 4001 (default limits run out after about 15–16 first-time lookups) |
| P3 | 2 | 4002 (hot-status counter), 4003 (README says 20 s provider timeout, code says 40 s) |

FINDING-4001 needs a product-owner decision: the launch BestTime budget and the per-user and per-IP limits.

## Measured and estimated figures
- **Measured**, backend only, in the sandbox, with synthetic data and the fake provider:
  - SQL statements per endpoint: identical at 20 and 200 destinations, so no N+1 pattern was found.
  - Response sizes, for example hidden gems at 50 items is 19,964 bytes against 1,470 bytes for 1 item.
  - Paid-provider call counts and credits. One user is cut off after 15 new venues; the shared daily budget runs out at the 17th new venue.
  - 4 concurrent provider calls at most per process, and database connections are not held while waiting for the provider.
  - The repository benchmark with 50,000 destinations: p95 under 8 ms. These are sandbox timings, not production figures.
- **Estimated or static:**
  - All Android request counts and their order.
  - Real BestTime latency, taken from `SPRINT2_REPORT.md`.
  - The splash bound.
  - Monthly budget arithmetic (about 33 new venues per month).
- **Not given at all:** device latency, frame rate, memory or cost figures.

## Tests
17 records: **12 PASS, 1 FAIL, 3 BLOCKED, 1 NOT EXECUTED**.
- **PASS:** TEST-4000 to TEST-4010 (my harness), and TEST-4012, the repository perf benchmark, which had not been run before.
- **FAIL:** TEST-4011. The shared-venue rule treats places with names that differ only by a number, such as "Bastion 1" and "Bastion 2", as the same place. I passed this to Agent G as an unconfirmed lead and did not file it.
- **BLOCKED:** TEST-4013 to TEST-4015 (device timing, Android request counts, image sizes).
- **NOT EXECUTED:** TEST-4016 (real BestTime, which the audit rules forbid).

My harness took three runs to get right. The first run had a sign-in rate-limit problem in my own probe, and the second measured the 20-destination case after seeding 200. Both were mistakes in my harness code, not in the app, and every recorded number comes from the final run (12 passed).

## What I could not verify
- **Android at runtime:** startup, frame timing, memory, request counts, how long stale values stay on screen, and process recreation. There is no SDK or device. Steps for the Nothing Phone (3a) are in `DEVICE_TEST_REQUIREMENTS.md`.
- **Image sizes and cache hit rates:** the catalogue has no photos, and I did not fetch any from Wikimedia.
- **Real BestTime:** latency, credit charges and live availability.
- **Several API processes:** the per-user and per-IP limits are kept in each process's memory unless Redis is configured. Only one process ran here.
- **Production:** network conditions and deployed configuration.

No paid provider was called. The disposable `rova_audit_h` database was dropped after each run. The secret scan of my files found 0 matches. The Android, backend and contract sources are unchanged, and nothing was committed.

### Agent I final report (verbatim)

The Agent I audit is finished and all five deliverables are written. It found 17 issues: 1 P1 that blocks launch, 6 P2 and 10 P3, none P0. The backend checks ran against a test database I created and dropped. Every Android finding comes from reading the code, because there is no Android SDK or device here.

## Deliverables
All five are in `docs/audit/full-stack-integration/09-reliability/`; none is missing:
- `AUTHENTICATION_AUDIT.md`
- `PRIVACY_AND_LOCATION_AUDIT.md`
- `ERROR_HANDLING_MATRIX.md` covers all 17 failure types against the seven §19 expectations.
- `RELIABILITY_AUDIT.md`
- `RELIABILITY_FINDINGS.json` holds FINDING-4500 to FINDING-4516. All 29 schema fields are present, and every cited path and line range exists in the snapshot.

## Issue counts
- **Auth issues: 5 new.**
  - FINDING-4502: when only the token refresh fails temporarily (rate limit, server error, network), every screen says "session expired", including public screens that have cached data.
  - FINDING-4503: the sign-in and refresh rate limits are per IP address, so other clients on the same network blocked a valid user's refresh (shown in a test).
  - FINDING-4504: if the response to "delete account" is lost and the user retries, the app says deletion failed, the "cancel your Google Play subscription" notice is never shown, and the on-device data that deletion should wipe is kept.
  - FINDING-4507: a suspended account can still sign in.
  - FINDING-4514: the Android network client can silently resend refresh and delete requests after a connection failure.
- **Privacy and location issues: 7 new.**
  - FINDING-4501 (P1, blocks launch): every build declares background location while the Google Play declaration and the owner's approval are still open.
  - FINDING-4500: the app shows a disclosure text built into the app but records consent under whatever version the server names.
  - FINDING-4506: server errors write user ids, tip text and approximate location into the logs.
  - FINDING-4508 and FINDING-4509: discovery answers location off or a GPS timeout with "Choose area" without saying why; with approximate location, footprints and tips say "try again", which cannot succeed.
  - FINDING-4510: the personal data export file stays on the phone after logout and deletion.
  - FINDING-4515: Settings calls crowd contribution "anonymous" when it is linked to the account.
- **Other reliability: 5.**
  - FINDING-4505: footprint and tip retries resend with a new location fix, so the server rejects them, and editing after that creates a duplicate.
  - FINDING-4511: a database outage returns a generic 500 error instead of 503.
  - FINDING-4512: captive-portal and malformed responses hide cached content.
  - FINDING-4513: an interrupted submission stays blocked for up to 48 hours.
  - FINDING-4516: wishlist changes queued offline are deleted unsent at logout.

None of the 17 blocks seeding or integration, and none is a Hidden Gems defect.

I did not re-file issues other agents already reported (for example FINDING-1019, 1011, 1008, 1509 and 2504); the reports cross-reference them.

## Tests
There are 19 records in `TMP/tests/I.json`: 16 executed, 10 PASS, 6 FAIL, 1 BLOCKED, 2 NOT EXECUTED. A FAIL means the expected behaviour was not met, and each one backs a finding.

On the first run, two of my own probes had mistakes: a wrong expected error code and a helper argument clash. I fixed them and re-ran those two once; both passed. I did not re-run the full backend suite because Agent B already ran it on this commit.

Providers stayed off, and no repository or environment database URL was used. The secret scan of my files found 0 matches. Nothing was committed.

## What I could not verify
- **All Android behaviour at runtime:** the refresh and cache fallback, the deletion flow, the location modes (approximate, denied, GPS off) and background-location prompts. There is no Android SDK or device, and Gradle was excluded for this phase. The device checks are listed in `ERROR_HANDLING_MATRIX.md`.
- **OkHttp's retry rules (FINDING-4514):** taken from the library's documented behaviour; I did not inspect or run its source.
- **Google Play's handling of the declared permission (FINDING-4501):** based on Play policy documentation, not an upload.
- **Production:** proxy, Redis, multiple servers and log retention. Nothing is deployed.
- **Real Google sign-in, Play billing, push notifications, object storage and BestTime:** only the test stand-ins were exercised.
- **Whether the consent texts are legally adequate:** that is a decision for you and legal review.

Notes for the Hidden Gems handoff are in `TMP/hidden-gems/I.md`, and the issued IDs are in `TMP/I/NEW_IDS.json`.
