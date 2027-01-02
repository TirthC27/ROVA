# Investigation C: API contract 0.11.0 compatibility verification

ROVA_FULL_STACK_DIFFERENTIAL_AUDIT, Investigation C. Audit only: no application source, schema, config, dependency or SDK setting was changed, nothing was merged, pushed or seeded, and no paid provider was reachable.

- **Baseline A** = Android main `63bcb0e` + backend main (contract 0.11.0).
- **Baseline B** = Android main `63bcb0e` + backend PR #15 `68cbe70` (0.14.0). #15 stacks #11 → #13 → #14 → #15.

Every conclusion below comes from runs or reads made in this investigation. Baseline results were used only as leads.

## 1. Conclusions

1. **The 705-field assessment still describes the current application exactly.**
   - Recomputed on main with the baseline algorithm: **705 field records in 133 schemas**, all structurally compatible.
   - Compared with the baseline's 705 records: 0 added, 0 removed, 0 changed.
   - The compiled Android descriptors at 63bcb0e are identical to 21b66d1: 78 operations, 133 classes.
   - The backend schema generated on main equals the baseline's `openapi.json` byte for byte.
   - On main, 686 records are compatible and 19 carry meaning-level mismatches. The same 19 records have the same mismatch ids, revalidated (section 5).
2. **No wire DTO changed since 21b66d1.**
   - Commit 5f7bb2b restored `ApplicationCreateDto.instagram_handle` / `x_handle` to `String? = null`. The DTO is therefore net-identical to 21b66d1.
   - What did change is the domain model and the mapper:
     - `CreatorApplicationDraft.instagramHandle` / `xHandle` went from `String?` to non-null `String` (`core/model/.../Plus.kt:133-134`).
     - `CreatorApplicationDraft.toDto()` now sends a blank handle as null, which is omitted on the wire (`BillingCreatorMappers.kt:287-288`).
   - The production mapper was recorded and replayed against the backend. Both handles → 201. A blank X handle → the field is omitted and the schema accepts the request. Both blank → 422, but the form cannot send that, because it requires both handles (NEW-C-003).
3. **Baseline A: real JSON compatibility holds.**
   - The 63bcb0e DTOs decoded and mapped **95 of 95** success responses from the main backend's real serializers. In total, 144 captures were classified: 35 error bodies mapped, 10 no-content, 2 binary, 1 not-modified (304) and 1 probe with no Android operation. There were 0 unparseable timestamps.
   - 82 of the 88 Android-encoded requests were accepted. No production-shaped request was rejected by the schema.
   - The live HTTP run with the production OkHttp/Retrofit stack (harness G) reproduced the baseline exactly: 35 of 37 checks; the 2 failures are the crowd FINDING-1004 cases, not contract cases.
4. **Baseline B: no shape-level break, but one semantic break and one build-gate break.**
   - The same 63bcb0e DTOs decode 95 of 95 success responses from each of #11, #13, #14 and #15.
   - Every replayed request is accepted on every ref in the same way as on main.
   - #15's gzip responses go through the production OkHttp stack transparently.
   - **Semantic break (NEW-C-001).** From 0.12.0 on, presence events that the 63bcb0e app sends after a location withdrawal and re-grant are answered `stale` and silently dropped.
   - **Build-gate break (NEW-C-002).** After merging #14 or #15, the Android contract gate fails, because the pin stays at 0.12.0 and `QuietAlternative.primary_photo` has no DTO field.
5. **Merging is textually clean, contrary to the reconciliation note.** `git merge-tree --write-tree` of main with each PR head reports **0 conflicted files**. The merged trees keep minSdk 33 and bring along the PR #11 Android consent_generation DTO changes. The break is semantic (NEW-C-002), not textual.
6. **Findings in scope: 28.**
   - Baseline A: 26 STILL VALID, 1 ALREADY RESOLVED (FINDING-512, main), 1 PARTIALLY RESOLVED (FINDING-514, main).
   - Baseline B: 21 STILL VALID, 3 ALREADY RESOLVED (FINDING-1000 and FINDING-2507 in PR #11; FINDING-512 on main), 2 PARTIALLY RESOLVED (FINDING-1013 in PR #11, FINDING-514), 2 REQUIRES COMBINED IMPLEMENTATION (FINDING-2500 and FINDING-523: #14 sends `primary_photo`, Android must consume it).
   - No conclusion depends on an unavailable stash.
7. **New candidates: 3** (NEW-C-001 P2, NEW-C-002 P2, NEW-C-003 P3).

## 2. Field counts (TEST-C-020)

| Backend ref | Contract | Field records | Schemas | Structural | Field status with the 63bcb0e app |
|---|---|---|---|---|---|
| baseline 21b66d1 (historical) | 0.11.0 | 705 | 133 | 705 compatible | 686 compatible, 19 semantic |
| main 63bcb0e | 0.11.0 | **705** | 133 | 705 compatible | 686 compatible, 19 semantic |
| #11 0159176 / #13 2d9e6a3 | 0.12.0 | 708 | 133 | 705 + 3 backend-only | 690 compatible, 18 semantic |
| #14 a3d7320 / #15 68cbe70 | 0.13.0 / 0.14.0 | 709 | 133 | 705 + 4 backend-only | 690 compatible, 19 semantic |

- **Formula.** A field record is one property in the union of (a) the component schemas reachable from the request bodies and 2xx JSON responses of the 78 Android operations, plus ErrorResponse and FieldError, and (b) the compiled Android descriptor of the same serial name, joined by wire name.
- **Backend-only fields on the stack:**
  - `LocationAuthorization.consent_generation`, `PresenceEventResult.consent_generation` and `PresenceEventIn.consent_generation` (0.12.0).
  - `QuietAlternative.primary_photo` (0.13.0).
- **Why the semantic counts move:**
  - The 4 cursor records of CONTRACT-2703 (WishlistPage, FootprintPage, NotificationPage and ReferralStats `next_cursor`) are fixed by #11.
  - The 3 consent_generation records (CONTRACT-C-01) are new semantic mismatches from 0.12.0.
  - The primary_photo record (CONTRACT-C-02) is a new semantic mismatch from 0.13.0.

## 3. Contract drift 0.11.0 → 0.12.0 → 0.13.0 → 0.14.0 (static diff + runtime)

Each ref's `contracts/openapi.yaml` equals the schema its backend generates (0 differences on all five refs, TEST-C-001/002). #13 has the same contract as #11.

| Step | Change | Effect on the 63bcb0e app | Class |
|---|---|---|---|
| 0.11→0.12 (#11) | `consent_generation` added to LocationAuthorization (int, default 1) and PresenceEventResult (int, default 1), both responses | Ignored (`ignoreUnknownKeys=true`); decode 95/95 | compatible (shape) |
| 0.11→0.12 | `PresenceEventIn.consent_generation` (optional, nullable, ≥1); an omitted value counts as 1 | The app does not send it. A re-granting account's events come back `stale` (TEST-C-011). An app that does send it gets 422 extra_forbidden from a 0.11.0 backend, so Android must not ship it before the backend | **breaking (semantic)**, NEW-C-001 |
| 0.11→0.12 | `security: [{BearerAuth: []}, {}]` on 10 optional-sign-in operations | Documentation of existing behaviour | compatible (fixes FINDING-2507) |
| 0.11→0.12 | `fetch=demand` from an anonymous caller returns cached data; quiet-nearby is bounded to about 18 s; `stale` also covers an earlier consent generation | Same response schema. The app's read timeout of 30 s exceeds 18 s (`RovaHttpClients.kt:28`) | compatible (behaviour) |
| 0.11→0.12 (runtime, not in schema) | 400 `invalid_cursor` on malformed cursors; new 503 codes `database_unavailable` / `service_busy` with Retry-After | `errorFrom` → `Validation(400)` / `Server(503)` with the code kept; 5xx is served from cache | compatible; the codes are undeclared (FINDING-1020) |
| 0.12→0.13 (#14) | 3 internal admin operations + `HoldResolution` | No Android consumer | compatible |
| 0.12→0.13 | `QuietAlternative.primary_photo` (nullable Photo with attribution) | Ignored; Quiet Nearby still shows 0 credited alternative photos (decode, pr15). The repository's own `ContractConformanceTest` requires every schema property in the DTO | compatible (shape); **build-gate break** NEW-C-002; FINDING-2500 needs Android |
| 0.13→0.14 (#15) | `Cache-Control` + weak `ETag` + 304 on destination detail and boundary | The app has no HTTP cache and never sends If-None-Match, so it always gets 200. Shown by wire replay (TEST-C-019): an unexpected 304 would map to `Server(304)` | compatible |
| 0.13→0.14 (runtime) | gzip level 1 for JSON ≥ 1,024 bytes when `Accept-Encoding: gzip` | OkHttp sends `Accept-Encoding: gzip` on 87/88 requests (not with Range) and decompresses transparently. Detail: 1,425 wire bytes → 5,478 chars, decoded and mapped through Retrofit + safeApiCall | compatible |

**Shape-breaking changes for the 63bcb0e app: none.** Breaking in meaning or for the build gate: consent_generation (NEW-C-001) and the pin/DTO gate after #14/#15 (NEW-C-002).

## 4. Merge conflicts and merge order (contract view)

- **Ancestry.** 21b66d1 → #11 → #13 → #14 → #15: each is an ancestor of the next (`git merge-base --is-ancestor`). None contains 63bcb0e, and the merge-base with main is 21b66d1 for all four. The proposed order #11 → #13 → #14 → #15 is the only order the ancestry allows; merging #15 brings in all four.
- **Textual conflicts.** `git merge-tree --write-tree --name-only 63bcb0e <head>` exits 0 with 0 conflicted files for #11, #13, #14 and #15 (TEST-C-021). The SOURCE_RECONCILIATION expectation ("combining them with main will conflict in android/ (contract pin, DTOs)") is not borne out textually. The ui-refresh files and the PR Android files do not overlap in conflicting hunks.
- **Semantic state of the merged trees** (TEST-C-022, plain-JVM harness on the merge-tree result):
  - **main+#11 (and #13):** contract 0.12.0, CONTRACT_PIN 0.12.0 (sha matches), the consent_generation DTO fields from c1483b4 present, minSdk 33. The 59 repository :core:network tests pass, and the merged DTOs decode every capture set. :core:data (PresenceEngine) of that combination was not compiled (no Android SDK).
  - **main+#14 / main+#15:** contract 0.13.0 / 0.14.0, but CONTRACT_PIN is still 0.12.0 (4a1a37e3…). `pinnedContractIsCanonical060` and `requestAndResponseDtosMatchTheirSchemas` fail (QuietAlternative.primary_photo missing). `verifyContractPin`, which every :core:network test task depends on, would fail on the sha mismatch. That last point is static: the Gradle task needs the Android build.
- **Recommended safe sequence (contract view).**
  1. Merge #11. Build and test Android on the merged tree on a machine with the SDK, because the c1483b4 presence code meets ui-refresh code for the first time there.
  2. Merge #13 (no contract change).
  3. Merge #14 and #15 together with one Android change: re-pin to 0.14.0, add `QuietAlternativeDto.primary_photo` and its mapping, and update the version in ContractConformanceTest.
  4. Do not release a backend at 0.12.0+ to users of a build without consent_generation support.
- **Hand-off.** Investigation B owns the backend-wide merge analysis and migrations 0016/0017. Investigation D owns database ordering. C did not evaluate those.

## 5. Revalidated findings (finding_evidence.json)

| Finding | Sev | Baseline A | Baseline B | Key evidence |
|---|---|---|---|---|
| FINDING-1000 | P1 | STILL VALID | ALREADY RESOLVED (PR #11) | page 2 → 500 on 3 lists on main; 200 on #11-#15. Referrals: static |
| FINDING-1001 | P1 | STILL VALID | STILL VALID | GET /footprints 500 after deactivation on all refs |
| FINDING-3500 | P1 | STILL VALID | STILL VALID | 5/5 alternatives with distance_m == distance_from_origin_m on main and #15; the redesigned tile still shows "X km" |
| FINDING-503 | P1 | STILL VALID | STILL VALID | 'pending-b13' is still sent and accepted (200) |
| FINDING-508 | P1 | STILL VALID | STILL VALID | no profile or post fields or operations in 0.11-0.14 (contract view only) |
| FINDING-512 | P2 | ALREADY RESOLVED (main) | ALREADY RESOLVED (main) | OwnerMediaFetcherFactory (0bd07ed) + authenticated getPhoto 200; device rendering not run |
| FINDING-514 | P2 | PARTIALLY RESOLVED (main) | PARTIALLY RESOLVED (main) | `currentLevelAt` treats a null valid_until as not current, but `displayState` still treats it as current. Lifecycle part left to A |
| FINDING-523 | P2 | STILL VALID | REQUIRES COMBINED IMPLEMENTATION | cold-cache worst case unchanged; primary_photo is ignored |
| FINDING-526 | P2 | STILL VALID | STILL VALID | no GET by id for tips or community footprints |
| FINDING-1012 | P2 | STILL VALID | STILL VALID | 3/5 (main) and 4/5 (#15) trials repeat or miss results |
| FINDING-1019 | P2 | STILL VALID | STILL VALID | reuse → 401 refresh_token_reused, then session_revoked |
| FINDING-2500 | P2 | STILL VALID | REQUIRES COMBINED IMPLEMENTATION | 0 credited alternative photos; #14 sends primary_photo with attribution |
| FINDING-2502 | P2 | STILL VALID | STILL VALID | `api_base_url` default localhost, no validation (config.py:27) |
| FINDING-3502 | P2 | STILL VALID | STILL VALID | `_resolve_origin` → `place_center`, static |
| FINDING-4500 | P2 | STILL VALID | STILL VALID | the bundled disclosure text is unchanged; the server-chosen version is sent |
| FINDING-528 | P3 | STILL VALID | STILL VALID | 81 chars → 422; the app allows 100 |
| FINDING-1013 | P3 | STILL VALID | PARTIALLY RESOLVED (PR #11) | cursors 400 on #11+; 500s still lack X-ROVA-Mode and X-Request-Id |
| FINDING-1014 | P3 | STILL VALID | STILL VALID | 3/3 → 500 on all refs |
| FINDING-1020 | P3 | STILL VALID | STILL VALID | 6 HTTPValidationError operations; 400 invalid_cursor undeclared |
| FINDING-1021 | P3 | STILL VALID | STILL VALID | review limits 100 versus 200 |
| FINDING-1023 | P3 | STILL VALID | STILL VALID | no truncation field in LocalAwarenessFeed |
| FINDING-1029 | P3 | STILL VALID | STILL VALID | detail distance_m is null; no lat/lon parameter |
| FINDING-2501 | P3 | STILL VALID | STILL VALID | 422 disclosure_version_outdated; still uncalled |
| FINDING-2503 | P3 | STILL VALID | STILL VALID | CrowdCondition unchanged on 0.11-0.14 |
| FINDING-2504 | P3 | STILL VALID | STILL VALID | invalid_referral_code → NotFound (code dropped) |
| FINDING-2505 | P3 | STILL VALID | STILL VALID | Android docs still quote 0.7.0 |
| FINDING-2506 | P3 | STILL VALID | STILL VALID | contractVersion is never compared |
| FINDING-2507 | P3 | STILL VALID | ALREADY RESOLVED (PR #11) | 0 → 10 operations declare `{}` |

- **Scope.** C covered the 8 findings of 05-contracts/ (FINDING-2500 to FINDING-2507), the MASTER_FINDINGS findings with a contract layer, and the "runtime contract failures" listed in API_CONTRACT_MISMATCHES.md, plus FINDING-514 (CONTRACT-2705, the null valid_until half only).
- **Not covered here:** FINDING-533, FINDING-537 and FINDING-1018 are linked to mismatch records but are Android-UX or production-configuration findings, owned by A, B and E.
- **Launch blockers among them:** FINDING-1000 (blocker in Baseline A only), FINDING-1001, FINDING-3500 and FINDING-503 remain blockers in both baselines, as the baseline classified them (blocksLaunch true).

## 6. Required work (contract-related; recommendations only)

- **Android, for Baseline B:**
  - consent_generation support: c1483b4 merges cleanly with #11 but is untested on the ui-refresh code.
  - Re-pin to 0.14.0 and update ContractConformanceTest.
  - Map `QuietAlternative.primary_photo` and drop the detail fan-out (FINDING-2500, FINDING-523).
- **Android, for both baselines:**
  - Show distance from origin on alternatives (FINDING-3500).
  - Set MAX_QUERY to 80 (FINDING-528).
  - Keep the server code on NotFound and SessionExpired (FINDING-2504).
  - Compare contract_version at start-up (FINDING-2506).
  - Treat a null valid_until as unavailable in `displayState` (FINDING-514).
  - Update the Android contract documents (FINDING-2505).
- **Backend, for both baselines:**
  - FINDING-1001 (deactivated destination).
  - FINDING-1012 (search paging).
  - FINDING-1013, headers on 500 responses.
  - FINDING-1014.
  - FINDING-1020: responses= declarations, including 400 invalid_cursor.
  - FINDING-2502: validate api_base_url in live mode.
  - Contract additions for FINDING-526, FINDING-1023, FINDING-1029 and FINDING-1021.
- **Product owner:** consent and disclosure versions and texts (FINDING-503, FINDING-2501, FINDING-4500); creator handle rule (NEW-C-003).

## 7. The b9abaf9 backend (historical "stash", Addendum 1)

No conclusion here depends on an unavailable stash. Per Addendum 1, the stash is the backend of `b9abaf9` (contract 0.4.0), which is historical only. It was compared statically (TEST-C-025, `E/snapshot_b9abaf9_contract_vs_android.json`):

- Its contract lacks **5 operations the 63bcb0e app calls**: GET/POST /crowds/presence, GET /crowds/typical-week, GET /destinations/{id}/boundary, GET /geofences.
- Its `ApplicationCreate` requires both handles. That is the only scoped conclusion that would differ (NEW-C-003).
- It has the same cursor comparison (FINDING-1000), the same `sums[r.destination_id]` lookup (FINDING-1001), the same bare `primary_photo_url` (FINDING-2500) and the same `api_base_url` default (FINDING-2502).

## 8. Blocked and not executed

- **BLOCKED: anything needing the Android SDK** (none in the sandbox, rechecked):
  - the AGP build and module unit tests including :app;
  - reproduction of the owner-reported build PASS and 1,001 tests, which remain external evidence;
  - instrumentation and UI rendering;
  - Coil's OwnerMediaFetcher on a device;
  - the `verifyContractPin` Gradle task (checked statically);
  - compiling :core:data on the merged trees.
  
  The plain-JVM harness compiles only :core:model, :core:common and :core:network, excluding `di/NetworkModule.kt` and `ConnectivityMonitor.kt`. Android unit tests, run or not, do not prove integration.
- **Not blocked: PostgreSQL 16 + PostGIS 3.4 and JDK 21.** They were re-created through the adapted runner (micromamba). This corrects SOURCE_STATE, which reported PostgreSQL absent.
- **NOT EXECUTED:**
  - demo-mode live run (`run_demo.py`), outside contract scope;
  - b9abaf9 backend runtime (historical);
  - creator-referrals page 2 at runtime (the replay user is not a creator; checked statically);
  - FINDING-3502 runtime (checked statically).

## 9. Method and harness

- **Harness copies.** `harness/E`, `harness/G` and `tools/audit_run.sh` were copied into `investigations/C/harness/` and only the copies were adapted. The originals' combined checksum is `d85fa183…ef58` both before and after the work. The adaptations:
  - The runner takes a label, exports `git archive HEAD` of the own detached worktree `.worktrees/diffaudit-c-<label>`, uses port 55443 with the data directory under scratch/C, caches the binaries under scratch/C and writes per-ref outputs.
  - Decode runs over several capture sets.
  - Wire replay was added.
  - The recorder gained 3 production-mapper creator cases.
  - Merge-tree trees can be compiled.
  - G always compiles Android main, so the label pr15 means Baseline B.
- **New scripts:**
  - `E/backend/test_c_drift_probes.py`: P-CG, P-1001, P-1013, P-1014, P-1012, P-528, P-1019.
  - `E/backend/test_c_wire_capture.py`.
  - `E/gen/recount.py`, `E/gen/build_matrix.py` (writes `api_compatibility_matrix.json`) and `E/gen/gen_findings.py`.
- **Raw outputs:**
  - `E/<label>/`: captures, generated schema, pages, replay, probes, wire captures, pytest logs.
  - `E/kotlin_out*/`: descriptors, requests, decode results per ref, wire replay, JUnit XML.
  - `E/recount/`, `E/merge_tree/`, and `G/<label>/` (live runs).
- **Re-running the harness.** The own worktrees and scratch/C have been removed. To re-run, recreate them first: `git -C /projects/sandbox/ROVA worktree add --detach .worktrees/diffaudit-c-<label> <sha>`. The runner reinstalls PostgreSQL and the virtualenv into scratch/C on first use.
- **Providers.** BestTime was disabled, with empty keys and a dead base URL, and every proxy pointed to a closed port. No provider request is possible in this setup.

## 10. Secret scan and clean-up

- **Secret scan** (counts only) over the 194 files in investigations/C:
  - JWT, PEM private key, AWS key, Google API key, bearer value and unredacted token field: 0 matches each.
  - 2 pattern hits, both false positives:
    - The empty `ROVA_BESTTIME_API_KEY_PRIVATE=` assignment in `harness/audit_run.sh`, where the pattern ran into the next variable name.
    - The synthetic fixture address at `audit-g-synthetic.org` in the copied `harness/G/run_live.py`.
  - **Secret values found: 0.**
- **Clean-up** (TEST-C-031):
  - scratch/C (2.0 G) was deleted, including the database binaries, the virtualenv, the uv and Gradle caches and the data directory.
  - The own worktrees `.worktrees/diffaudit-c-{main,pr11,pr13,pr14,pr15}` were removed with `git worktree remove`; each had 0 `git status` lines beforehand.
  - `pgrep -c postgres` returns 0.
  - The read-only checkouts `diffaudit-ro-*` and the baseline worktree have 0 status lines.
  - `git merge-tree --write-tree` left unreferenced tree objects in the object database. No ref or branch changed.
  - Nothing was committed: `.agents/` is ignored by the global git ignore, and the brief says not to commit.
