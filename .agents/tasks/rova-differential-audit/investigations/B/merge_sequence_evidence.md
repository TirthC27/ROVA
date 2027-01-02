# Merge sequence evidence: backend PR stack and android/ui-refresh

Investigation B, ROVA_FULL_STACK_DIFFERENTIAL_AUDIT. Read-only analysis. No branch was merged, pushed or fast-forwarded. Conflicts were computed with `git merge-tree --write-tree` (git 2.50.1), which writes tree objects but changes no ref. Two simulation commits were created with `git commit-tree` to model a squash merge and a merge commit of #11; they are dangling objects that no branch or ref points to. Raw outputs: `evidence/merge_tree_outputs.txt`.

## 1. Ancestry (verified with git)

| Ref | SHA | Base | Ahead of merge-base / behind main | Contract | Migrations added | Android pin |
|---|---|---|---|---|---|---|
| main | 63bcb0e | merge of 21b66d1 and 9302111 | — | 0.11.0 | head 0013 | 0.11.0, matches |
| #11 fix/sprint4-5-validation-defects | 0159176 | 21b66d1 | 20 ahead, 9 behind | 0.12.0 | 0014 (down 0013) | 0.12.0, matches |
| #13 backend/p0-connection-lifecycle | 2d9e6a3 | #11 head (ancestor) | 26 ahead, 9 behind | 0.12.0 | 0015 (down 0014) | 0.12.0, matches |
| #14 backend/perf-batch2 | a3d7320 | #13 head (ancestor) | 38 ahead, 9 behind | 0.13.0 | 0016 (down 0015) | **0.12.0, does not match** |
| #15 backend/perf-batch3 | 68cbe70 | #14 head (ancestor) | 47 ahead, 9 behind | 0.14.0 | 0017 (down 0016), and amends 0016 | **0.12.0, does not match** |
| #12 docs/backend-architecture-audit | 00106ad | 21b66d1 | 3 ahead, 9 behind | — | — | — |
| snapshot/rova-pre-integration-audit | b9abaf9 | 18f170a (android/initial lineage) | 1 ahead, 118 behind | 0.4.0 | older chain (stops at 0007) | 0.4.0 variant |

- `git merge-base --is-ancestor` confirms #11 ⊂ #13 ⊂ #14 ⊂ #15. The merge-base of every stack head with main is 21b66d1, the baseline audit snapshot. Main's 9 extra commits (android/ui-refresh) touch only `android/`.
- Merging #15 therefore merges the whole stack. Merging any head merges everything below it.
- The proposed order #11 → #13 → #14 → #15 is the only order that git ancestry allows for incremental merges. The order is correct. Whether each increment is *correct* was checked separately (REPORT.md §3): every head passes its own CI-equivalent checks here.

## 2. Textual conflicts with main and with android/ui-refresh

| Combination | `merge-tree` exit | Conflicted files | Auto-merged files touched by both sides |
|---|---|---|---|
| main + #11 | 0 | 0 | `android/core/data/src/test/kotlin/com/rova/core/data/account/AccountRepositoriesTest.kt`, `android/feature/destination/src/main/kotlin/com/rova/feature/destination/DestinationScreen.kt` |
| main + #13 | 0 | 0 | same 2 |
| main + #14 | 0 | 0 | same 2 |
| main + #15 | 0 | 0 | same 2 (result tree 30e4a3c9) |
| 9302111 (ui-refresh) + #11 / + #15 | 0 | 0 | same trees as main + #11 / main + #15 (identical tree ids) |
| main + #12 | 0 | 0 | — |
| #15 + #12 | 0 | 0 | — |
| main + b9abaf9 | 1 | 20, incl. `backend/app/domains/crowds/router.py`, `contracts/openapi.sha256`, `android/contract/CONTRACT_PIN`, `RovaBuild.kt` | — |
| #15 + b9abaf9 | 1 | 18, incl. `backend/app/domains/crowds/router.py`, `contracts/openapi.sha256` | — |

Why the stack does not conflict with ui-refresh, contrary to the expectation in SOURCE_RECONCILIATION.md:
- **minSdk.** The stack never edits `RovaBuild.kt`; it only carries the old value 26 from 21b66d1. Main changed it to 33. A 3-way merge keeps 33. Verified: `const val MIN = 33` in the merged tree 30e4a3c9.
- **Contract pin.** Main never edited `android/contract/CONTRACT_PIN` after 21b66d1, so the stack's edit (to 0.12.0) applies cleanly.
- **DTOs.** ui-refresh did not touch `PresenceDtos.kt` or `AccountDtos.kt`; #11's additions (`consent_generation`) apply cleanly.
- **The 14 android/ files #11 touches.** 12 are untouched by main and apply as-is. The 2 touched by both sides auto-merge: DestinationScreen.kt (#11 replaces `stringArrayDays()` to read the locale from `LocalConfiguration`; main restyled other parts of the file) and AccountRepositoriesTest.kt (#11 adds a queued withdrawal response and assertion; main added other tests). The merged hunks were read and look coherent. They were not compiled: core:data and feature modules need the Android SDK.

## 3. Semantic conflicts that a clean textual merge does not show

| # | Combination | Evidence | Effect |
|---|---|---|---|
| S1 | main + #14 or #15 | Merged tree pins 0.12.0 (sha 4a1a37e3) while `contracts/openapi.yaml` is 0.13.0/0.14.0 (sha a12f1bb1/a7aabd87). | `verifyContractPin` fails, and `check` plus every core:network Test task depend on it (`android/core/network/build.gradle.kts:35-47`). The stack's own heads #14/#15 are in the same state. Documented in `docs/backend/PR_STACK_REVIEW_2026-12-30.md:17-26` (on #15). |
| S2 | main + #14 or #15 | Baseline Kotlin harness on the merged Android sources: 62 tests, **2 failures**: `ContractConformanceTest.pinnedContractIsCanonical060` (expected 0.12.0, was 0.13.0/0.14.0) and `requestAndResponseDtosMatchTheirSchemas` ("QuietAlternative.primary_photo: schema property missing from DTO"). main + #11: 62 tests, 0 failures. | Not covered by the stack's plan, which mentions only a one-file pin update. Recorded as NEW-B-001. |
| S3 | Android main build + backend ≥ 0.12.0 (Baseline B without #11's Android commits) | Server treats an omitted `consent_generation` as 1 (`crowds/presence.py:82-86` on #11); Android main has no `consent_generation` (0 hits). | Contributions from accounts that ever withdrew are answered `stale` and dropped. The textual merge includes #11's Android fix (c1483b4); a separately built Android main APK does not. Recorded as NEW-B-002. |
| S4 | #14 deployed alone, then #15 | #15 rewrites migration 0016 (`CREATE OR REPLACE`, `IF NOT EXISTS`) after #14 published it. | Safe for databases where 0016 completed (the edits only make it re-runnable). Risk only if #14 is deployed and interrupted mid-backfill before #15. Ownership: D. |
| S5 | Runtime wire compatibility | 144 real responses captured from 68cbe70 decode with main's Android DTOs with the same outcomes as 144 captures from main's backend (95 decoded and mapped, 35 error-mapped, 10 no-content, 2 binary, 1 handled 304, 1 unknown route). Field diff of the captures: only additions (`consent_generation` on 10 operations, `alternatives[].primary_photo` on Quiet Nearby) and `cache-control`/`etag` headers on 8 captures. | The running app keeps working with 0.14.0 responses. Android main sets no HTTP cache and no `If-None-Match`, so ETag/304 gives it no benefit; OkHttp's transparent gzip applies. |

## 4. Squash merge versus merge commit

Simulation: `git commit-tree 117da944 -p 63bcb0e` (a squash of #11 onto main) and `git commit-tree 117da944 -p 63bcb0e -p 0159176` (a merge commit of #11).

| Next merge | After a merge commit of #11 | After a squash of #11 |
|---|---|---|
| + #13 | exit 0, no conflicts, tree 125e6a1f (same as main + #13) | exit 1, **8 conflicted files**: core/db.py, core/errors.py, besttime/credits.py, besttime/service.py, 3 test files, docs/backend/besttime/README.md |
| + #14 | (not simulated separately) | exit 1, **14 conflicted files** (adds crowds/router.py, main.py, contracts/openapi.yaml/.sha256, 2 docs) |
| + #15 | exit 0, tree 30e4a3c9 (same as main + #15) | exit 1, **15 conflicted files** (adds discovery/router.py) |

Squash-merging any PR in the stack forces a rebase of every PR above it. The stack's review document says the same; this simulation gives the file lists.

## 5. Candidate merge orders

All candidates assume merge commits (no squash) and no change to the PR contents except where noted. "Android re-pin change" means: pin 0.14.0 (a7aabd87…), update `ContractConformanceTest`'s version assertion, add `primary_photo` to `QuietAlternativeDto` (NEW-B-001).

**Candidate 1 (recommended): #11 → #13, then #14 + #15 together with the Android re-pin change, then #12 at any time.**
1. Merge #11 into main. Textually clean. Pin and contract are consistent (0.12.0). Harness: Android core:network tests 62/62 pass. Brings migration 0014 and #11's Android presence changes (removes S3). Fixes FINDING-1000, 1010, 1011, 4506, 4511 and the cursor half of 1013 on main.
2. Merge #13. No contract change; migration 0015.
3. Merge #14 and #15 back to back with the Android re-pin change in the same integration. Migrations 0016 (amended by #15) and 0017. Without the Android change, S1 and S2 break the Android build and unit tests.
4. #12 (docs only) is independent and merges cleanly before or after.
5. Deploy order once a host exists: migrations, then server, then app (stack review §1). Set `FORWARDED_ALLOW_IPS` to the proxy address (FINDING-1011 notes).
- Risks: Android Gradle build of the merged tree was not run (no SDK). #11's core:data presence changes were not compiled against ui-refresh. The 1,001-test Android result is external evidence for main only.

**Candidate 2: stop after #13 (Baseline "0.12.0").** Lowest Android risk: no Android change beyond what #11 already carries. Leaves #14/#15 performance work (Quiet Nearby photo with attribution, search KNN, gzip, ETag) unmerged. Findings resolved are the same as Candidate 1, because #14/#15 resolve no baseline finding in B's scope.

**Candidate 3: merge #15 alone (the whole stack in one merge).** Same final tree as Candidate 1 (30e4a3c9) but S1 and S2 appear in one step and the Android re-pin change must be part of the same merge. Larger review surface (93 + 23 + 47 + 30 files). Acceptable only if the Android lane is ready at the same time.

**Not recommended:**
- Squash-merging #11 or #13 (forces rebases, §4).
- Merging #14 without #15 and deploying it (S4, and the pin breaks twice instead of once).
- Merging anything from b9abaf9 (20 conflicts with main; its backend is an older lineage, its contract is 0.4.0, and its required creator handles contradict main's Android, which sends them as optional per contract 0.11.0). Only the cab2a85 photo-deletion hunks are worth carrying forward, re-applied onto the stack (FINDING-1501).

## 6. What each candidate changes for the baselines

| | Baseline A (main + main backend 0.11.0) | Baseline B (main Android + 68cbe70, 0.14.0) |
|---|---|---|
| Backend tests (this run) | 540 passed, 5 skipped | 685 passed, 5 skipped |
| Android core:network JVM tests via harness | 62/62 (Android main sources) | 60/62 on the merged tree (S2) until the re-pin change |
| Baseline findings in B's scope resolved | 0 of 38 | 5 resolved, 1 partially (all by #11) |
| New candidates | — | NEW-B-001 (P2), NEW-B-002 (P3) |
