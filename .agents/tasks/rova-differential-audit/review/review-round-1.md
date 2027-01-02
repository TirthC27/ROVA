# Independent review, round 1: ROVA_FULL_STACK_DIFFERENTIAL_AUDIT

Reviewer: fresh independent session (Phase 3). Inputs: DIFFERENTIAL_SPEC.md and ADDENDUM_1, SOURCE_RECONCILIATION.md, TASK_SPEC.md, baseline MASTER_FINDINGS.json and P0_P1_LAUNCH_BLOCKERS.md, the five differential JSON outputs, RUN_LOG.md, investigations A-F REPORT.md and testing_record.md.

Method: read-only `git show`, `git grep`, `git diff`, `git merge-base --is-ancestor` at the cited refs (63bcb0e, 21b66d1, 9302111, cab2a85, 0159176, 2d9e6a3, a3d7320, 68cbe70, b9abaf9) and the stored merge tree 30e4a3c9. I read the recorded probe and suite results and did not rerun any suite, harness, database or build. No audit output was edited and nothing was committed.

Verdict: **CHANGES_REQUESTED** (1 blocking finding, R1-01).

## Matrix integrity

| Check | Result |
|---|---|
| 130 entries, 130 unique IDs, same set as the 130 canonical baseline IDs | confirmed |
| Each entry has exactly one of the 8 classes for Baseline A and for Baseline B | confirmed |
| `counts_baseline_a/b`, `ids_baseline_a/b`, `by_baseline_severity_*`, `remaining_by_severity`, `stash_dependent_ids`, `evidence_basis_counts`, `independently_rechecked_in_this_step` recomputed from entries | all match |
| Baseline severities and `baseline_blocksLaunch` equal MASTER_FINDINGS.json; no remaining severity changed; `current_severity` is NONE exactly when ALREADY RESOLVED | confirmed |
| LAUNCH_BLOCKERS_REVALIDATION.json classifications and statuses equal the matrix (17 blockers, 6 conditional) | confirmed |
| Every evidence entry has ref, path, lines, command, result | confirmed (0 missing) |
| Baseline 17 blockers and 6 conditional blockers equal P0_P1_LAUNCH_BLOCKERS.md | confirmed |

## (a) Remaining P1 findings (no P0 exists in the baseline or the new findings)

| Item | Audit classification A / B | Reviewer check at the cited refs | Conclusion |
|---|---|---|---|
| FINDING-500 | SV / SV | Only production `setManualArea` caller is SearchViewModel.kt:143 with a non-null area; ExploreViewModel uses `deviceArea()` only for `AreaSelection.None` | confirmed |
| FINDING-503 | SV / SV | 'pending-b13' in 4 production files + 1 test on 63bcb0e; C replay 200 on main and #15 (TEST-C-010) | confirmed |
| FINDING-505 (conditional) | SV / SV | No FCM client in android/; SetupPermissionsScreen.kt:58-60 always checks POST_NOTIFICATIONS (minSdk 33) | confirmed |
| FINDING-506 | SV / SV | PlusViewModels.kt:36 lists TERRAIN_3D; plus strings.xml:7 'Advanced 3D terrain'; OfflineViewer.kt:143 'unavailable' | confirmed |
| FINDING-507 (conditional) | SV / SV | play-billing-ktx declared; no BillingClient/launchBillingFlow use | confirmed |
| FINDING-508 (conditional) | SV / SV | 0 profile/post paths in contracts on 63bcb0e, 68cbe70, b9abaf9; Routes.kt unchanged | confirmed |
| FINDING-509 | SV / SV | app/build.gradle.kts:23-29 `rovaConfig` defaults to ""; 111-117 live keys | confirmed |
| FINDING-539 | SV / SV | Services.kt:434-435 `flagFootprint`, 0 production callers; route present on main, #15, b9abaf9 | confirmed |
| FINDING-1000 | SV / AR (PR #11) | Main compares raw `c["t"]` (engagement 89-90, 295-296; notifications 83-84; creators 309-310); probes 500 on main | confirmed (A) |
| FINDING-1001 | SV / SV | `_footprint_out` indexes `sums[r.destination_id]`; `base_query` keeps `status == 'active'` (service.py:134 main, :139 #15); probe p07 500 on all heads and snap | confirmed |
| FINDING-1002 | SV / SV | `besttime_enabled = False` (config.py:107 main, :125 #15) | confirmed; see note N1 on the stash note |
| FINDING-1003 | SV / SV, stash true | `legacy_coordinate_observations_enabled = False` (config.py:79 / :97); p21 is an observation probe; setting absent on b9abaf9 | confirmed; note N1 |
| FINDING-1018 | SV / SV | docs/BLOCKERS.md identical on all four stack heads (`diff --numstat` empty) | confirmed |
| FINDING-1501 | SV / SV, stash true | `async def discard` count 0 on main and #11-#15, 1 on cab2a85 and b9abaf9; p22 200 after delete and revoke on main and stack, 404 after delete on snap | classification confirmed; **correction needed (R1-01)** |
| FINDING-1502 (conditional) | SV / SV | Stack adds only TriggerCounter and `user_consents.generation`; media purpose and provider CHECKs reject avatar/editorial (D probes) | confirmed |
| FINDING-1503 (conditional) | SV / SV | `community_requires_verified` CHECK at engagement/models.py:69 on 68cbe70 and b9abaf9; no provenance column | confirmed |
| FINDING-2002 | SV / SV | `applyReferralCode` only in core/data and Services.kt; 0 feature/app callers | confirmed |
| FINDING-3000 | SV / SV | `wikidata_ingestion_enabled = False` (config.py:156 / :186; b9abaf9 :88); catalogue restore BLOCKED (TEST-D-014) and not counted as a pass; baseline used committed reports the same way | confirmed |
| FINDING-3001 (conditional) | SV / SV | `community_min_cohort = 3` (config.py:147 / :177; b9abaf9 :79) | confirmed |
| FINDING-3500 | SV / SV | QuietNearbyScreen.kt:455 passes `distanceMeters ?: distanceFromReferenceMeters`; `qn_distance_from` unused; quiet.py:157 main / 216-217 #15 / 109-110 b9abaf9 same semantics | confirmed |
| FINDING-4501 | SV / SV | core/location AndroidManifest.xml:11; no `tools:node="remove"` in any manifest | confirmed |
| FINDING-7000 (new P1, blocker) | applies A and B | ConsentPurpose (Account.kt:64-77) has 4 purposes, none for Terms; backend age field only in location authorization (users/schemas.py:80 main, :85 #15); `accepted_terms_version` only in creators; no acceptance step in auth/setup strings. Terms text quoted from the web fetch also appears in the repository copy `cab2a85:rova-landing/content/legal/terms.md` lines 70 and 76 (v2.0). b9abaf9 has no Terms field either, so stash false is right | confirmed (P1, blocks launch) |

## (b) Resolution claims on baseline P1 findings

| Item | Claim | Reviewer check | Conclusion |
|---|---|---|---|
| FINDING-502 (A and B) | ALREADY RESOLVED on main | LegalLinks.kt:7-15; SignInScreen.kt:137-139 clickable Terms/Privacy; SettingsScreen.kt:152-158 Legal section; cab2a85 is an ancestor of 63bcb0e. Meets the AC 'Both documents open from sign-in and Settings'. The residuals (no consent-prompt links, page sources not on main, no device tap) are disclosed | confirmed |
| FINDING-1000 (B) | ALREADY RESOLVED by PR #11, inherited by #13-#15 | `cursor_time`/`cursor_uuid` at core/schemas.py:102-125 used in all four handlers on 0159176 and 68cbe70; order_by matches keyset comparisons, so pages neither skip nor repeat; probes p01-p04 PASS on #11-#15, FAIL on main and snap; C pages 200 on #11-#15. Creator referrals rely on B and F probes (C TEST-C-029 NOT EXECUTED, disclosed) | confirmed |

No OUTDATED SNAPSHOT or SUPERSEDED class is used.

## (c) Disputed conclusions

| Item | Reviewer check | Conclusion |
|---|---|---|
| DC-01 (512 PARTIALLY RESOLVED) | ContributionCards.kt:201 passes `local = true` for tips, so line 141 loads the raw URL; RovaApplication loads raw URLs via `@BaseOkHttpClient` without the token; LocalAwarenessTipDialog.kt:199 same; `photo_url` returns the URL to the owner for pending media | confirmed |
| DC-02 (2010 SV) | ExploreScreen.kt:127-130: `areaRequired` shows NoAreaState; search icon inside ExploreContent | confirmed |
| DC-03 (3002 SV) | Only 'the first market is India' (INFRASTRUCTURE_COST_POLICY.md:140) on main and 68cbe70 | confirmed |
| DC-04 (4508 SV) | `deviceArea()` maps every non-Available fix to null in Explore (265-269), LocalAwareness (124-127), QuietNearby (352-355) | confirmed |
| DC-05 (4503 B SV) | AC fails at runtime on #15: i11 valid refresh 429 (TEST-E-07, B probes) | confirmed |
| DC-06 (4506 B AR) | `hide_parameters=True` in core/db.py on 0159176 and 68cbe70; i10 runtime log clean on #11-#15; AC met | confirmed |
| DC-07 (526 stash false) | b9abaf9, main and 68cbe70 contracts: local-awareness/{report_id} DELETE only; footprints/{footprint_id} PATCH and DELETE only | confirmed |
| DC-08 (1520 B PR #14) | DATABASE_SCHEMA.md: no BestTime/reward table on main or #11; `besttime_venues.week_hours` row first on a3d7320:157, 68cbe70:158 | confirmed |
| DC-09 (0 textual conflicts) | Stored merge tree 30e4a3c9 (main + #15): minSdk 33 kept, CONTRACT_PIN 0.12.0 vs contract 0.14.0 | confirmed |
| DC-10 (21 conflicts main vs b9abaf9) | 21 CONFLICT lines and 21 paths in both the revalidation file and B's raw output | confirmed |
| DC-11 (NEW-A-004 merged into 1501) | 1501's resolution and AC cover deletion and detachment; no double count | confirmed; its merged evidence text needs R1-01 |
| DC-12 (NEW-F-002 into 1009) | Same allow-list root cause and AC | confirmed |
| DC-13 (7004 P2, B only) | presence.py (0159176) treats omitted `consent_generation` as 1 and answers `stale`; 63bcb0e Android sends no `consent_generation` | confirmed |
| DC-14 (7003 P2) | CreatorViewModels.kt:138 requires both handles; backend model_validator needs at least one (creators/router.py:51-54) | confirmed |
| DC-15 (PostgreSQL available) | Testing records list disposable clusters on ports 55441-55446 | confirmed |
| DC-16 (owner Android facts) | settings.gradle.kts: 38 `include` + `includeBuild("build-logic")`; `RovaSdk.MIN = 33`; build PASS and 1,001 tests kept as external evidence | confirmed |

## (d) Launch blockers

- Baseline A: 16 of 17 still blocking, 502 resolved, plus FINDING-7000, 17 in total. Baseline B: 15 still blocking, 502 and 1000 resolved, plus FINDING-7000, 16 in total. The 6 conditional blockers stay open on both baselines. FINDING-2015 stays blocking; the brand gate was not executed and is not counted as a pass. Confirmed, apart from the evidence correction R1-01 on FINDING-1501.
- No other new finding warrants blocker status. I checked FINDING-7001 (crowd levels keep their own expiry, QuietNearbyScreen.kt:451), 7002, 7004 and 7005 (blocks integration only).

## Blocking finding

### R1-01: FINDING-1501 evidence records a false git ancestry result

- **Where:** FINDING_RECONCILIATION_MATRIX.json line 5234, in the FINDING-1501 evidence entry with source "investigation A (candidate NEW-A-004, merged)". The generator input `revalidation/work/reval_data.py` line 257 carries the same text.
- **Problem:** the entry says "cab2a85 not an ancestor of main or any stack head". `git merge-base --is-ancestor cab2a85 63bcb0e` succeeds, and so does the check against 9302111 and b9abaf9. cab2a85 is not an ancestor of 0159176, 2d9e6a3, a3d7320 or 68cbe70. The entry also contradicts investigation F's entry in the same record ("cab2a85 is an ancestor of main but its backend hunks are reverted on main"). `git show --stat 9302111` confirms the revert: it removes exactly cab2a85's hunks in media/service.py (−27), engagement/router.py and discovery/local_awareness.py.
- **Consequence:** this is a P1 launch blocker, and the record gives two contradictory ancestry facts. Read as written, it points remediation toward "merge cab2a85". That would be a no-op, because the fix has to restore the reverted hunks (revert or cherry-pick) on main or a PR. The audit rule is that results are never misreported.
- **Required correction:** change the result to "cab2a85 is an ancestor of 63bcb0e and 9302111, but 9302111 removed its backend hunks; it is not an ancestor of #11-#15 (0159176, 2d9e6a3, a3d7320, 68cbe70); discard() count 0 on main and every stack head, 1 on cab2a85 and b9abaf9". Fix the generator data too, so a regeneration does not bring the error back. Optionally, reword FINDING-1501's `resolution_location` (matrix and LAUNCH_BLOCKERS_REVALIDATION.json/.md) to say the partial fix sits in commits already in main's history whose backend hunks 9302111 reverted. The classification, severity, blocker status and stash flag stay unchanged.

## Non-blocking notes (no change required for approval)

- **N1 (stash notes for 1002 and 1003).** FINDING-1002 has the generic note "investigations' b9abaf9 checks, or the cited code is ... identical there". Neither half is true: no investigation checked 1002 on b9abaf9, and b9abaf9 has no BestTime module. Its `POST /crowds/observations` has no legacy disable flag either (crowds/router.py:57-73; engine.py:59-64 gates only on the contributor hash secret). The flag value is still correct. Android main sends no coordinate observations (no `submitCrowdObservations` in android/ on 63bcb0e), so under b9abaf9's backend the app would still produce no current reading. A specific note would be more accurate. The same reasoning suggests FINDING-1003's `stash_dependent: true` is cautious rather than necessary. Over-marking hides nothing.
- **N2.** For FINDING-7000, the published-Terms quotes can also be cited from `cab2a85:rova-landing/content/legal/terms.md` lines 70 and 76 (v2.0). That gives a repository source next to the web fetch.
