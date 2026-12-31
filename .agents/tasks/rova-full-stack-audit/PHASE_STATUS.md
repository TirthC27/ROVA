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
