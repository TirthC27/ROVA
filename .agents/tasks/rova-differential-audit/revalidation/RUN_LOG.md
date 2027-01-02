# Revalidation run log

Workflow `ROVA_FULL_STACK_DIFFERENTIAL_AUDIT`, step: revalidation of the 130 baseline findings and the 17 launch blockers. Append-only; one section per round.

## Round 0: full revalidation (2027-01-01)

`review/review.json` did not exist (only `.gitkeep`), so this was the full revalidation, not a correction round.

### Inputs read
- DIFFERENTIAL_SPEC.md, DIFFERENTIAL_SPEC_ADDENDUM_1.md (two baselines; stash = b9abaf9's backend), SOURCE_RECONCILIATION.md, TASK_SPEC.md, setup/SOURCE_STATE.md.
- Baseline (read-only): MASTER_FINDINGS.json (130 canonical, 19 duplicates), MASTER_FEATURE_MATRIX.json (41 rows), P0_P1_LAUNCH_BLOCKERS.md, LAUNCH_READINESS_REPORT.md coverage table, K/COUNTS.json and K/model.py (coverage formulas), 06-data-readiness/CONTENT_DEPENDENCY_MATRIX.md, 07-integration/INTEGRATION_TRACE_MATRIX.json (journey IDs), 01-frontend/API_REQUIREMENTS.json, 00-preflight/SHARED_AUDIT_SPECIFICATION.md (ID ranges, 29-field schema).
- Investigations A-F: REPORT.md, finding_evidence.json, new_findings_candidates.json, testing_record.md (A, B, C, D, E, F), A matrix_android.json, B merge_sequence_evidence.md and evidence/merge_tree_outputs.txt, C api_compatibility_matrix.json, F community_status.json.

### Coverage of the 130 findings by investigations
- Every one of the 130 findings had at least one investigation entry (A 51, B 38, C 28, D 34, E 22, F 50; 71 findings had 2-4 entries). No finding was uncovered.
- Classification disagreements between investigations: FINDING-512 (A PR / C AR / F RRV), 2010 (A SV / F IE), 3002 (D SV / F IE), 4508 (A SV / F IE), 4503 Baseline B (B SV / E PR), 4506 Baseline B (B AR / F SV). All resolved with own checks; recorded in OUT/DISPUTED_CONCLUSIONS.json DC-01..DC-06.
- Evidence completeness: all investigation evidence entries carry ref, path, lines, command and result.

### Commands run in this step (all read-only; no build, no test suite, no database, no provider call)
1. `git rev-parse` of origin/main, 63bcb0e, 21b66d1, 9302111, 0159176, 2d9e6a3, a3d7320, 68cbe70, b9abaf9 → all equal SOURCE_STATE.md.
2. `git ls-remote origin` for main, android/ui-refresh, the four stack branches and the snapshot branch → unchanged since setup (no drift). No fetch, pull or merge.
3. `git diff --stat 21b66d1 63bcb0e -- . ':!android'` → empty (backend, contracts, deploy, validation byte-identical).
4. `git merge-base --is-ancestor` chain 21b66d1 → 0159176 → 2d9e6a3 → a3d7320 → 68cbe70 → linear; none of the four heads is an ancestor of 63bcb0e.
5. `git merge-tree --write-tree --name-only 63bcb0e 68cbe70` → exit 0, tree id only (0 conflicted files); `git merge-tree --write-tree --name-only 63bcb0e b9abaf9` → exit 1, 21 conflicted files. Outputs: work/merge_tree_main_vs_68cbe70.txt, work/merge_tree_main_vs_b9abaf9.txt. (merge-tree writes tree objects only; no ref changed.)
6. Static checks with `git grep`, `git show <ref>:<path> | sed/grep/awk`, `git diff` at the named refs, for: FINDING-500, 502, 503, 505, 506, 507, 508, 509, 510, 512, 513, 524, 526, 536, 539, 1000, 1001, 1002, 1003, 1004, 1006, 1010, 1011, 1018, 1501, 1502, 1503, 1520, 2002, 3000, 3001, 3500, 3501, 4000, 4501, 4506 (36 findings; every priority finding and every P1). Each command and result is recorded as an evidence entry with `"source": "revalidation (this step)"` in OUT/FINDING_RECONCILIATION_MATRIX.json.
7. Candidate verification: UiStateContent diff 21b66d1..63bcb0e (FINDING-7001), ContributionCards.kt:158 and demo seed names (7002), Terms acceptance/age fields in backend and android auth/setup/onboarding on 63bcb0e and 68cbe70 (7000), RovaBuild.kt and docs minSdk statements plus `git cat-file -e` of MINSDK33_ADR_AMENDMENT.md on 63bcb0e and b9abaf9 (7006), consent_generation occurrences on 63bcb0e and 0159176 plus presence.py:84 (7004), CONTRACT_PIN and contract versions/sha on all heads (7005).
8. `web_fetch https://its-rova.app/terms` (public, read-only) → page served; sections 2.1, 2.4 and 13.6 read; version 2.1 effective 31 December 2026 (FINDING-502, FINDING-7000, FINDING-1501).
9. Android test annotation recount with the baseline formula over `git show` of every Kotlin file under android/{app,core/*,feature/*}/src/{test,testDebug,testDemo,androidTest}: 21b66d1 = 796 (reproduces the baseline), 63bcb0e = 967 unit-source-set annotations (952 excluding :app), androidTest 13 → 21; 0 @ParameterizedTest. `android/settings.gradle.kts`: 38 included modules plus the build-logic included build.
10. Missing frontend integrations: mapped the baseline's 13 unreached Retrofit operations to methods on 63bcb0e and searched feature/app callers of their repository methods → GET /api/v1/media/{media_id} now reached (ContributionMedia.kt:247); 12 still unreached. Services.kt unchanged since 21b66d1.
11. Generator `work/build_outputs.py` (with `work/reval_data.py`, `work/new_findings_spec.py`) → writes the OUT files below. It asserts: 130 findings, one classification per baseline per finding, counts sum to 130, every disagreement has an explicit decision, every priority finding has own evidence, new IDs do not collide with the 149 baseline IDs, and the coverage formulas reproduce the published baseline values (7/35, 18/32, 29/30, 34/35, connectedInCode 3, wiredAllLayers 26, uiOnly 4, launchBackendMissing 1) before computing current values. Run result: rc 0.
12. Consistency check script: JSON parses; every FINDING id referenced in OUT exists among the 130 canonical, 19 duplicate or 11 new IDs; blocker table classifications equal the matrix; summary counts equal entry counts → all OK.
13. Secret scan, counts only: investigations/D/harness/secret_scan_counts.py over OUT and revalidation/ → private_key 0, aws_access_key 0, google_api_key 0, jwt 0, bearer_literal 0, rova_secret_assignment 0, password_in_url 0 (total 0 in both); extra patterns (GitHub, Slack, Stripe live, password/secret assignments, e-mail addresses) → 0 in both.
14. Hygiene: `git status --short` in the audit worktree shows only the 7 new OUT files (untracked); read-only checkouts diffaudit-ro-{pr11,pr13,pr14,pr15,snapshot} and the baseline worktree have 0 status lines. Nothing committed, staged, stashed, merged or pushed. No environment variable, command line or secret was printed.

### Not run (and why)
- Android build, unit, instrumentation and device tests: no Android SDK (rechecked by investigations A, C, E). Owner-reported build PASS and 1,001 tests remain external evidence.
- No backend suite, probe or database was run in this step: the investigations' runtime results (B, C, D, E, F on disposable PostgreSQL 16 + PostGIS 3.4, providers disabled, synthetic fixtures, dropped afterwards) were used; this step re-checked their conclusions statically.

### Outcomes
- Baseline A: STILL VALID 120, ALREADY RESOLVED 1, PARTIALLY RESOLVED 9, other classes 0 (sum 130).
- Baseline B: STILL VALID 109, ALREADY RESOLVED 7, PARTIALLY RESOLVED 12, REQUIRES COMBINED IMPLEMENTATION 2, other classes 0 (sum 130).
- New findings: 17 candidates → 11 final (FINDING-7000..7010: 1 P1, 5 P2, 5 P3; 7 apply to both baselines, 4 to Baseline B only); 4 candidates merged into new findings, 2 merged into baseline findings (NEW-A-004 → FINDING-1501, NEW-F-002 → FINDING-1009), 0 rejected.
- Launch blockers: Baseline A 16 of 17 still blocking, 1 resolved (502); Baseline B 15 still blocking, 2 resolved (502, 1000); 1 new blocker (FINDING-7000) on both; current totals A 17, B 16; 6 conditional blockers all still open.
- Disputed conclusions recorded: 16 (DC-01..DC-16).
- stash_dependent true: FINDING-1003, 1005, 1007, 1010, 1501 (and new 7003, 7008).

### Items changed relative to investigation proposals
- FINDING-512: A PARTIALLY RESOLVED kept; C's ALREADY RESOLVED and F's REQUIRES RUNTIME VERIFICATION not adopted (DC-01).
- FINDING-2010, 3002, 4508: F's INSUFFICIENT EVIDENCE not adopted; owner investigations' STILL VALID kept (DC-02..04).
- FINDING-4503 Baseline B: E's PARTIALLY RESOLVED not adopted; STILL VALID (DC-05).
- FINDING-4506 Baseline B: F's STILL VALID not adopted; ALREADY RESOLVED in PR #11 (DC-06).
- FINDING-526: A's stash_dependent true changed to false after checking b9abaf9's contract (DC-07).
- FINDING-1520 Baseline B resolution location set to PR #14 (DC-08).
- Merge conflicts main vs b9abaf9: 21 files, not 20 (DC-10).
- Candidate severities: consent_generation finding P2 (B had P3), creator-handle finding P2 (C had P3) (DC-13, DC-14).

### Outputs
- OUT = docs/audit/full-stack-integration-differential/: FINDING_RECONCILIATION_MATRIX.json, NEW_FINDINGS.json, LAUNCH_BLOCKERS_REVALIDATION.json, LAUNCH_BLOCKERS_REVALIDATION.md, COVERAGE_RECALCULATION.json, COVERAGE_RECALCULATION.md, DISPUTED_CONCLUSIONS.json.
- INT = .agents/tasks/rova-differential-audit/revalidation/: this RUN_LOG.md and work/ (generator, data, merge-tree outputs, generator stdout run_out.json).

## Round 1: correction round (review/review.json verdict CHANGES_REQUESTED, 1 blocking finding)

Inputs: `review/review.json` (R1-01) and `review/review-round-1.md` (R1-01 plus non-blocking notes N1 and N2). Only the named items were changed.

### Commands run (all read-only git at the cited refs; no build, test suite, database, probe or provider call)
1. `git merge-base --is-ancestor cab2a85 <ref>` → ancestor of 63bcb0e, 9302111, b9abaf9; not an ancestor of 0159176, 2d9e6a3, a3d7320, 68cbe70, 21b66d1 (rc 1). Same check for 6a19585 and 18f170a → ancestors of 63bcb0e, 9302111, b9abaf9; not of 68cbe70.
2. `git show --stat 9302111` → 20 files, 1 insertion, 2177 deletions; backend part: discovery/local_awareness.py −2, engagement/router.py 9 lines changed, media/service.py −27, which equals `git show --stat cab2a85 -- backend` (+2, 9 changed, +27). `git log --oneline 21b66d1..9302111`: 6a19585, 18f170a, 0bd07ed, d8bb68b, 5f7bb2b, ef9b865, 9302111.
3. `git grep -c 'async def discard' <ref> -- backend` → 0 on 63bcb0e, 9302111, 0159176, 2d9e6a3, a3d7320, 68cbe70; 1 on cab2a85, 6a19585, 18f170a, b9abaf9.
4. N1 checks on b9abaf9: `git ls-tree -r --name-only b9abaf9 -- backend | grep -ic besttime` → 0; `git grep -c 'besttime_' b9abaf9 -- backend` → 0 files; `git grep -in besttime b9abaf9 -- backend` → only the best-visit-window schema class (crowds/schemas.py:67, crowds/router.py:23, 207, 228), no provider; `git grep -n legacy_coordinate b9abaf9 -- backend` → 0; crowds/router.py:57-73 (POST /crowds/observations, no flag) and engine.py:59-64 (gate on contributor hash secret length). On 63bcb0e, `git grep -n 'observations\|Observation'` in android main sources → a KDoc comment (CommonMappers.kt:183) and a string (setup strings.xml:51); no submitCrowdObservations operation.
5. N2 check: `git show cab2a85:rova-landing/content/legal/terms.md | grep -n` → version 2.0 header line 5, section 2.1 at line 70, section 2.4 at line 76; `git cat-file -e 63bcb0e:rova-landing/content/legal/terms.md` → absent.
6. Edited generator inputs: `work/reval_data.py` (FINDING-1501 merged-evidence entry, RES_LOC and rationale; new STASH entry for FINDING-1002), `work/new_findings_spec.py` (FINDING-7000 addObserved and a round-1 revision entry), `work/build_outputs.py` (step labels, top-level revisionHistory in the matrix and launch-blocker JSON, reviewerFindings in DISPUTED_CONCLUSIONS.json, launch-blocker .md header, support for extraRevisions). Ran `python3 build_outputs.py > work/run_out.json` → rc 0, all internal assertions passed; stdout byte-identical to round 0's run_out.json.
7. Diff: round 0 was rebuilt from a reversed copy of the generator in `scratch/round0_regen` (all seven files had the round-0 byte sizes, and the wrong text sat at matrix line 5234 as the reviewer cited), then compared with the round-1 OUT files. Full diff: `work/round1_diff.txt`. The scratch copy was deleted afterwards. (A first backup to /tmp was lost because /tmp does not persist between tool calls; the comparison against it was discarded.)
8. Consistency check (inline Python): 130 entries, 130 unique IDs; Baseline A STILL VALID 120, ALREADY RESOLVED 1, PARTIALLY RESOLVED 9 (sum 130); Baseline B STILL VALID 109, ALREADY RESOLVED 7, PARTIALLY RESOLVED 12, REQUIRES COMBINED IMPLEMENTATION 2 (sum 130); stash_dependent ids equal the summary (1003, 1005, 1007, 1010, 1501); launch-blocker classifications and resolution_location equal the matrix (0 mismatches); the false ancestry text no longer occurs anywhere in OUT.
9. Secret scan, counts only (`investigations/D/harness/secret_scan_counts.py` plus the extra patterns) over OUT, revalidation/ and review/ → 0 in all. A first pass found 1 e-mail-pattern hit in `work/__pycache__/reval_data.cpython-311.pyc`, a bytecode cache created by this round's generator run; the cache was removed and the rescan is 0.
10. Hygiene: `git status --short` in the audit worktree shows only the 7 untracked OUT files; diffaudit-ro-{pr11,pr13,pr14,pr15,snapshot} and the baseline worktree have 0 status lines; HEAD still 810564e; stash list empty. Nothing committed, staged, merged or pushed.

### Items changed
- **R1-01, FINDING-1501 (FIXED).** The evidence entry merged from NEW-A-004 now reads "cab2a85 is an ancestor of 63bcb0e and 9302111, but 9302111 removed its backend hunks; it is not an ancestor of #11-#15 (0159176, 2d9e6a3, a3d7320, 68cbe70); discard() count 0 on main and every stack head, 1 on cab2a85 and b9abaf9". Its ref list now includes 9302111 and cab2a85, and its source notes the round-1 correction. resolution_location (matrix, LAUNCH_BLOCKERS_REVALIDATION.json and .md) now says the partial fix sits in commits already in main's history (cab2a85, 6a19585, 18f170a) whose backend hunks 9302111 removed, so it must be restored by reverting those hunks or cherry-picking (merging cab2a85 would change nothing). The rationale was aligned. Fixed in `work/reval_data.py` as well. Unchanged: STILL VALID on both baselines, P1, STILL BLOCKING on both baselines, stash_dependent true.
- **N1 (non-blocking).** FINDING-1002: the generic stash_note was replaced by a specific one for b9abaf9 (no BestTime provider; observations accepted without a legacy flag; Android main sends none; conclusion unchanged); stash_dependent stays false. FINDING-1003: stash_dependent kept true. Both positions are recorded in DISPUTED_CONCLUSIONS.json `reviewerFindings`: the flag the finding cites does not exist on b9abaf9 and B's probe p21 could not run there, so stash behaviour is unmeasured.
- **N2 (non-blocking).** FINDING-7000: added the repository citation cab2a85:rova-landing/content/legal/terms.md lines 70 and 76 (version 2.0) to observedBehaviour, plus a round-1 revisionHistory entry. Severity, blocker status and stash flag unchanged.
- DISPUTED_CONCLUSIONS.json: `reviewerFindings` lists R1-01 (FIXED), N1 (1002 adopted, 1003 kept) and N2 (adopted). Disputed-conclusion count unchanged (16).
- COVERAGE_RECALCULATION.json and .md: byte-identical to round 0.

### Outcomes (unchanged from round 0)
- Baseline A: STILL VALID 120, ALREADY RESOLVED 1, PARTIALLY RESOLVED 9 (sum 130). Baseline B: STILL VALID 109, ALREADY RESOLVED 7, PARTIALLY RESOLVED 12, REQUIRES COMBINED IMPLEMENTATION 2 (sum 130).
- New findings: 11 (1 P1, 5 P2, 5 P3).
- Launch blockers: A 16 of 17 still blocking, 1 resolved (502), +1 new (7000) = 17; B 15 still blocking, 2 resolved (502, 1000), +1 new = 16; 6 conditional blockers still open on both.
