# Independent review, round 2: ROVA_FULL_STACK_DIFFERENTIAL_AUDIT

Reviewer: fresh independent session (Phase 3, second pass after correction round 1). Inputs: DIFFERENTIAL_SPEC.md and ADDENDUM_1, SOURCE_RECONCILIATION.md, TASK_SPEC.md, setup/SOURCE_STATE.md, baseline MASTER_FINDINGS.json and P0_P1_LAUNCH_BLOCKERS.md, the five differential JSON outputs and LAUNCH_BLOCKERS_REVALIDATION.md, RUN_LOG.md (rounds 0 and 1), work/round1_diff.txt, review-round-1.md, the investigations' testing_record.md files.

Method: read-only `git show`, `git grep`, `git diff`, `git ls-tree`, `git merge-base --is-ancestor` at the cited refs (63bcb0e, 21b66d1, 9302111, cab2a85, 6a19585, 18f170a, 0159176, 2d9e6a3, a3d7320, 68cbe70, b9abaf9), plus inline Python over the output JSON. No suite, harness, probe, database or build was run. No audit output was edited and nothing was committed.

Verdict: **APPROVED**. No blocking finding remains.

## Prior blocking finding

| Item | Check | Conclusion |
|---|---|---|
| R1-01 (FINDING-1501 ancestry text) | `merge-base --is-ancestor cab2a85`: yes for 63bcb0e, 9302111, b9abaf9; no for 0159176, 2d9e6a3, a3d7320, 68cbe70, 21b66d1. cab2a85 is an ancestor of 6a19585 and 18f170a, and both are ancestors of 63bcb0e and not of 68cbe70. `async def discard`: 0 files on 63bcb0e, 9302111 and the four stack heads; 1 (media/service.py) on cab2a85, 6a19585, 18f170a, b9abaf9. `git show --stat 9302111` removes media/service.py −27, engagement/router.py 9, local_awareness.py −2 and rova-landing/ (incl. content/legal/terms.md −615); `git show --stat cab2a85 -- backend` adds the same three backend hunks. The matrix evidence entry, resolution_location, rationale, the LAUNCH_BLOCKERS JSON/MD row and reval_data.py now state this. The false phrase occurs only in the quoted reviewer position in DISPUTED_CONCLUSIONS.json reviewerFindings and in build_outputs.py, which records it as history. Classification, severity, blocker status and stash flag are unchanged | **fixed, confirmed** |
| N1 (FINDING-1002 stash note) | b9abaf9: 0 backend paths named besttime, 0 files with `besttime_`; the only `BestTime` hits are crowds/schemas.py:67 and crowds/router.py:23, 207, 228 (best-visit window); 0 `legacy_coordinate` hits; crowds/router.py:57-73 has no flag; engine.py:59-64 gates on the hash secret length. On 63bcb0e, Android has no production `submitCrowdObservations` caller (only a contract-test filter and a strings.xml comment) | confirmed |
| N2 (FINDING-7000 repository citation) | `cab2a85:rova-landing/content/legal/terms.md` header has version 2.0, effective 26 December 2026; line 70 is §2.1 (18 and over); line 76 is §2.4 (acceptance and a record of the version). The file is absent on 63bcb0e | confirmed |

## Matrix integrity (recomputed)

| Check | Result |
|---|---|
| 130 entries, 130 unique IDs, same set as MASTER_FINDINGS.json canonical IDs | confirmed |
| Exactly one of the 8 classes per entry, for Baseline A and for Baseline B | confirmed |
| counts_baseline_a/b (A: SV 120, AR 1, PR 9; B: SV 109, AR 7, PR 12, RCI 2), ids lists, by_baseline_severity, remaining_by_severity (A P1 21/P2 60/P3 48; B 20/57/46), stash_dependent_ids (1003, 1005, 1007, 1010, 1501), evidence_basis_counts (65/65), rechecked count 36 | all match the entries |
| Baseline severity and blocksLaunch equal MASTER_FINDINGS.json; current severity is NONE exactly when ALREADY RESOLVED, else unchanged | confirmed |
| Every evidence entry has ref, path, lines, command and result | confirmed (0 missing) |
| LAUNCH_BLOCKERS_REVALIDATION.json: 17 blockers and 6 conditional equal P0_P1_LAUNCH_BLOCKERS.md; classifications, resolution_location and stash flags equal the matrix | confirmed (0 mismatches) |

## (a) Remaining P1 findings (no P0 exists in the baseline or among the new findings)

| Item | A / B | Evidence checked at the cited ref | Conclusion |
|---|---|---|---|
| FINDING-500 | SV / SV | 63bcb0e: only production `setManualArea(` call is SearchViewModel.kt:143 with a selected area | confirmed |
| FINDING-503 | SV / SV | 'pending-b13' in 4 production files + 1 test on 63bcb0e; C TEST-C-010 replay recorded | confirmed |
| FINDING-505 (cond.) | SV / SV | No FirebaseMessagingService or firebase dependency in android/; SetupPermissionsScreen.kt:58-60 checks POST_NOTIFICATIONS | confirmed |
| FINDING-506 | SV / SV | PlusViewModels.kt:36 lists TERRAIN_3D; plus strings.xml:7 'Advanced 3D terrain' | confirmed |
| FINDING-507 (cond.) | SV / SV | billing build.gradle.kts:10 play.billing.ktx; 0 BillingClient/launchBillingFlow | confirmed |
| FINDING-508 (cond.) | SV / SV | 0 profile/post paths in contracts on 63bcb0e, 68cbe70, b9abaf9 | confirmed |
| FINDING-509 | SV / SV | app/build.gradle.kts:23-29 `rovaConfig` falls back to ""; 111-117 live keys | confirmed |
| FINDING-539 | SV / SV | Services.kt:434-435 `flagFootprint`; no production caller | confirmed |
| FINDING-1000 | SV / AR (PR #11) | 63bcb0e compares raw `c["t"]` (engagement 89-90, 295-296; notifications 83-84; creators 309-310); 0159176 core/schemas.py:102/113 `cursor_time`/`cursor_uuid` used in all four handlers; B TEST-B-007 p01-p04 pass on #11 | confirmed |
| FINDING-1001 | SV / SV | engagement/router.py:182 `sums[r.destination_id]`; discovery/service.py:134 (main) and :139 (#15) `status == "active"`; C TEST-C-012 500 on all 5 refs | confirmed |
| FINDING-1002 | SV / SV | config.py:107 (main) / :125 (#15) `besttime_enabled = False`; stash note per N1 | confirmed |
| FINDING-1003 | SV / SV, stash true | config.py:79 / :97; setting absent on b9abaf9 (0 hits); p21 errored there (TEST-B-011), so stash behaviour is unmeasured and the true flag is justified | confirmed |
| FINDING-1018 | SV / SV | docs/BLOCKERS.md: empty `diff --numstat` from 63bcb0e to every stack head | confirmed |
| FINDING-1501 | SV / SV, stash true | see R1-01; probes p22 (B, F) and D media probes recorded 200 after delete and revoke on main/#11-#15; b9abaf9 404 after delete, 200 after revoke | confirmed |
| FINDING-1502 (cond.) | SV / SV | 63bcb0e..68cbe70 users/models.py adds only `generation`; no profile fields | confirmed |
| FINDING-1503 (cond.) | SV / SV | engagement/models.py:69 `community_requires_verified` on 68cbe70 and b9abaf9; no content-provenance column (only external-record provenance in core/models.py) | confirmed |
| FINDING-2002 | SV / SV | `applyReferralCode` only in PlusRepositories.kt:174-177, Repositories.kt:417, Services.kt:542; Routes.kt identical to 21b66d1 | confirmed |
| FINDING-3000 | SV / SV | config.py:156 / :186 / b9abaf9 :88 `wikidata_ingestion_enabled = False`; catalogue restore TEST-D-014 BLOCKED and not counted as a pass | confirmed |
| FINDING-3001 (cond.) | SV / SV | config.py:147 / :177 / b9abaf9 :79 `community_min_cohort = 3` | confirmed |
| FINDING-3500 | SV / SV | QuietNearbyScreen.kt:455 `distanceMeters ?: distanceFromReferenceMeters`; `qn_distance_from` only in strings.xml:32; crowds/quiet.py:157 (main), :216 (#15), :109 (b9abaf9) `distance_m=round(dist, 1)` | confirmed |
| FINDING-4501 | SV / SV | core/location AndroidManifest.xml:11 ACCESS_BACKGROUND_LOCATION; no `tools:node="remove"` | confirmed |
| FINDING-7000 (new P1, blocker, A and B) | n/a | Account.kt:64-77 ConsentPurpose has 4 purposes, none for Terms; users/schemas.py:80 (main) / :85 (#15) `age_18_or_over` only in location authorization; Terms-version fields only in creators/admin/demo on 63bcb0e, 68cbe70, b9abaf9; Terms §2.1/§2.4 text in cab2a85 terms.md:70, 76; stash false follows | confirmed |

## (b) Resolution claims on baseline P1 findings

| Item | Claim | Check | Conclusion |
|---|---|---|---|
| FINDING-502 (A and B) | ALREADY RESOLVED on main | LegalLinks.kt:7-15; SignInScreen.kt:135-140 Terms/Privacy links; SettingsScreen.kt:151-158 Legal section; cab2a85 ancestor of 63bcb0e. Meets the AC 'Both documents open from sign-in and Settings'; no device tap test, missing page sources and consent-prompt links are disclosed | confirmed |
| FINDING-1000 (B) | ALREADY RESOLVED by PR #11, inherited by #13-#15 | as in (a); C TEST-C-029 (creator referrals page 2) NOT EXECUTED and disclosed; B/F probes cover it | confirmed |

No OUTDATED SNAPSHOT or SUPERSEDED class is used.

## (c) Disputed conclusions

| Item | Check | Conclusion |
|---|---|---|
| DC-01 (512 PR) | ContributionCard(…, local: Boolean, …) at ContributionCards.kt:111-112; tip call at :201 passes `true`; :141 loads the raw URL when `local`; LocalAwarenessTipDialog.kt:199 `AsyncImage(model = photo)` | confirmed |
| DC-02 (2010 SV), DC-03 (3002 SV), DC-04 (4508 SV) | F's INSUFFICIENT EVIDENCE entries are scope hand-offs with no contrary observation; owner investigations' static evidence stands | confirmed |
| DC-05 (4503 B SV) | AC (valid refresh after 60 invalid from the same IP) fails at runtime on #15 per B and E; the forged-header fix is credited under 1011 | confirmed |
| DC-06 (4506 B AR) | `hide_parameters=True`: 0 on 63bcb0e, present on 0159176 and 68cbe70; i10 log clean (TEST-B-007) | confirmed |
| DC-07 (526 stash false) | local-awareness/{report_id} DELETE only and footprints/{footprint_id} PATCH, DELETE only on b9abaf9, 63bcb0e, 68cbe70 | confirmed |
| DC-08 (1520 B PR #14) | accepted from round 1; no new evidence | confirmed |
| DC-09 (0 textual conflicts) | merge_tree_main_vs_68cbe70.txt holds only tree id 30e4a3c9 | confirmed |
| DC-10 (21 conflicts) | merge_tree_main_vs_b9abaf9.txt has 21 CONFLICT lines | confirmed |
| DC-11 (NEW-A-004 into 1501), DC-12 (NEW-F-002 into 1009) | same defect and AC; no double count | confirmed |
| DC-13 (7004 P2, B only) | 0159176 presence.py:84 `(event.consent_generation or 1) != authorization.consent_generation`; 0 consent_generation hits in android/ on 63bcb0e | confirmed |
| DC-14 (7003 P2) | CreatorViewModels.kt:138 requires both handles; creators/router.py:51-54 needs at least one | confirmed |
| DC-15 (PostgreSQL available), DC-16 (owner Android facts kept external) | testing records list disposable clusters; build and 1,001 tests recorded as external evidence, Android runs BLOCKED in A, C, E, F | confirmed |

## (d) Launch blockers

- Baseline A: 16 of 17 still blocking, 502 resolved, plus FINDING-7000 = 17. Baseline B: 15 still blocking, 502 and 1000 resolved, plus FINDING-7000 = 16. The 6 conditional blockers stay open on both baselines. FINDING-2015 stays blocking with the brand gate not run and not counted as a pass. Stash-dependent blockers 1003 and 1501 are marked. Confirmed.
- FINDING-7000 is the only new P1 and the only new blocker. The other new findings (7001-7010; P2/P3) carry no launch-blocking impact. 7004 and 7005 block integration only, and that is marked.

## Hygiene

Read-only checkouts diffaudit-ro-{pr11,pr13,pr14,pr15,snapshot} sit at their refs with 0 status lines. The audit worktree HEAD is 810564e, its stash list is empty, and the only untracked files are the OUT files.
