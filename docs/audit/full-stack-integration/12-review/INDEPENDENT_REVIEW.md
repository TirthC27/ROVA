# Independent adversarial review (Agent J, Phase 4, round 0)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf` (branch `audit/full-stack-integration`, worktree HEAD `fa74a1d` = snapshot plus audit documents only). Spec §24. This review judges audit quality, not production readiness.

Machine-readable results: `DISPUTED_FINDINGS.json` (74 records, plus the missed findings). Missed findings: `MISSED_FINDINGS.md`. Verdict: `REVIEW_VERDICT.md`. Gate: `.agents/tasks/rova-full-stack-audit/review/review-gate.json`.

## 1. Independence and method

- **Fresh session.** J inherited no reasoning from earlier steps. It did not use `TMP/PHASE_STATUS.md` or any agent's scratch notes as evidence. It read the deliverables in `00-preflight` to `11-testing`, the findings files, `TMP/tests/*.json`, and source at the audited commit.
- **Every P1 was checked against source** (there are no P0 findings). J opened the cited files and lines, searched for callers or alternative implementations, and compared the claim with the code. The three runtime-verified backend P1 defects were **re-run by J with its own probe** (`TMP/harness/J/test_agentj_probes.py`), written from scratch rather than copied from B, C or E (TEST-5500 to TEST-5502).
- **One P2 claim was upgraded from code reading** with a middleware-level probe (TEST-5503, FINDING-1011).
- **Harness.** The Phase 0 harness has no database port for J. `TMP/harness/J/run_j.sh` copies it, gives letter `j` port 55441, moves scratch to `/tmp/rova-audit/J`, and stops it creating `TMP/J`. Before running, the wrapper checks with grep that the `env -i` provider block (`ROVA_BESTTIME_ENABLED=false`, empty keys, dead base URL) is unchanged. The disposable database `rova_audit_j` existed only inside one tool call. Afterwards no PostgreSQL process remained (count 0) and its data directory was gone.
- **No external provider was called.** No app source, schema, config or dependency was changed. Nothing was seeded.

## 2. Results at a glance

| Item | Count |
|---|---|
| Findings in the audit (agents A to I) | 146 (P0 0, P1 32, P2 61, P3 53) |
| P1 verified against source | **32 of 32** |
| P2/P3 reviewed (risk-based sample, §3) | 42 of 114 (33 P2, 9 P3) |
| Verdicts, all 74 | ACCEPTED 50, DUPLICATE 18, PARTIALLY ACCEPTED 4, RECLASSIFIED 2, REJECTED 0, NEEDS MORE EVIDENCE 0 |
| Verdicts, P1 (32) | ACCEPTED 18, DUPLICATE 10, PARTIALLY ACCEPTED 4 |
| Verdicts, P2/P3 (42) | ACCEPTED 32, DUPLICATE 8, RECLASSIFIED 2 |
| Missed findings recorded by J | 2 (FINDING-5500, FINDING-5501) |
| Routed to Phase 5 owners | 7 (504, 508 to A; 1002, 5500 to B; 1503 to C; 3500 to G; 4516 to I) |
| J test records | 4 (TEST-5500 to TEST-5503), all FAIL, meaning the defect was reproduced |

**Distinct P1 count for K.** The 32 P1 records contain 10 cross-agent duplicates, which leaves 22 distinct defects. Adding FINDING-3500 (reclassified P2 to P1) gives 23. If A's corrected FINDING-504 is merged into FINDING-2002, the count is 22.

No finding was rejected. Every P1 is backed by code that does what the finding says. The problems J found are framing, completeness of the proposed fixes, duplicates and severity, not invented defects.

## 3. P2/P3 risk-based selection

J chose P2/P3 findings where an error would most mislead K or the product owner:

| Criterion | Why it matters | Findings reviewed |
|---|---|---|
| Crowd trust (§20; §23 lists misleading crowd info as P0) | under-classification could hide a P0/P1 | 513, 514, 524, 1004, 1005, 1006, 1010, 3500, 3501, 4000, 4001, 4003 |
| Privacy, security, data loss | under-classification risk | 1008, 1009, 1011, 1509, 4500, 4506, 4516 |
| Cross-agent duplicates and severity conflicts | K's counts | 501/2012, 526/2014, 1006/1512, 1025/2009, 1026/1517, 1508/1028, 511 vs 3001, 1008 vs 1501 |
| Possible false positives (performance, contract, serializer) | §24 asks for this check | 512, 522, 1012, 2502, 1016 |
| Approved-scope interpretation (referral, Explore, demo labelling) | wrong business assumptions | 1024, 2003, 525, 2015, 3502 |
| Hidden Gems effects (§31.1) | must be handled as ordinary findings | 536 |

Not reviewed: the remaining 72 P2/P3 findings. These are mostly single-screen UX, documentation drift and low-impact backend edge cases (for example 527 to 535, 1013, 1020 to 1023, 1027, 1510, 1511, 1513 to 1516, 1519, 1520, 2010, 2011, 2013, 2016, 2501, 2503 to 2507, 3003, 4502 to 4515 except 4506). They keep the owners' classification.

## 4. P1 verification

Canonical IDs are in bold; duplicates point to them. Line references are in `DISPUTED_FINDINGS.json`.

| Finding | Owner | Verdict | Basis |
|---|---|---|---|
| **500** / 2004 | A / D | ACCEPTED / DUPLICATE | `setManualArea` has one caller, always with a non-null area (`SearchViewModel.kt:143`); sign-out keeps preferences (`DataCleanup.kt:37-49`) |
| **502** / 2005 | A / D | ACCEPTED / DUPLICATE | Plain `Text` loop, no click handler (`SignInScreen.kt:127-130`); `settings_privacy_policy` unused |
| **503** | A | ACCEPTED | Four `"pending-b13"` constants; the backend stores any string (`users/service.py:83-95`) |
| 504 | A | **PARTIALLY ACCEPTED** | Code-entry gap confirmed. "No code for normal users" is the approved creator-only model (`ROVA_UI/KIRO_LOCAL.md:24,50`; `docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:22-28`), and "build a user referral flow" is unapproved scope. Misses two other blocks on the same journey (FINDING-1024 and FINDING-5500) |
| **2002** | D | ACCEPTED | Canonical code-entry finding; correctly framed |
| **505** / 2007 | A / D | ACCEPTED / DUPLICATE | No push artifact in Gradle; `registerPushToken` has no caller; the app still requests POST_NOTIFICATIONS |
| **506** / 2000 | A / D | ACCEPTED / DUPLICATE | Entitled users get "3D terrain is unavailable…" (`OfflineViewer.kt:143`); `feature/terrain` has no source files |
| **507** | A | ACCEPTED | Live binds `LiveUnconfiguredBillingChannel` unconditionally. The Play Billing library is declared (`libs.versions.toml:119`) but has no implementation |
| 508 / 2008 | A / D | **PARTIALLY ACCEPTED** / DUPLICATE | Gap confirmed. The option "seed clearly labelled editorial footprints/tips within today's model" cannot be done: community footprints must be location-verified (`engagement/models.py:69`) and Android hard-codes "Anonymous traveller" / "Visited %s" (`footprints/.../strings.xml:18-19`). Following it would show editorial content as traveller visits (§4) |
| **509** / 2017 | A / D | ACCEPTED / DUPLICATE | Empty `rovaConfig` defaults; `StartGate` forces sign-in; empty client id returns NotConfigured |
| **539** / 2006 | A / D | ACCEPTED / DUPLICATE | `flagFootprint` is declared (`Services.kt:434-438`) and never called |
| **1000** | B | ACCEPTED, **re-run** | TEST-5500/5501: page 2 = 500 `internal_error`. The cause is consistent with SQLAlchemy binding a `str` compared to `DateTime` as VARCHAR. Android pages at 100, so page 2 needs more than 100 items; the wishlist full sync then fails as a whole (`OfflineFirstWishlistRepository.kt:210-224`) |
| **1001** / 1500 | B / C | ACCEPTED, **re-run** / DUPLICATE | TEST-5501: list 200 → 500 after deactivation; PATCH 500 |
| **1501** / 1008 | C / B | ACCEPTED, **re-run** / DUPLICATE (P2 → canonical P1) | TEST-5502: after DELETE, anonymous GET 200 with `public, max-age=86400`; row still `approved` |
| 1002 | B | **PARTIALLY ACCEPTED** | Core claim holds. "Lists only read caches, so BestTime data appears only after someone opens a destination" is wrong: `GET /quiet-nearby?destination_id&fetch=demand` looks up the origin and up to 3 alternatives, at most 12 credits per origin per local hour (`crowds/router.py:470-505`). Without a hero, Quiet Nearby never looks up |
| **1003** / 2001 | B / D | ACCEPTED / DUPLICATE | Training reads only `crowd_aggregates`; only the disabled legacy route feeds it; Plus grants `crowd_predictions` |
| 1015 → **1502** | B → C | DUPLICATE / ACCEPTED | `users` has no profile fields; provider `google|demo`; media purpose has no avatar. C's runtime-verified record is canonical |
| 1503 | C | **PARTIALLY ACCEPTED** | Facts confirmed. The resolution (a provenance column allowing `verified=false` community items) omits API exposure and the Android label, so editorial items would still read "Anonymous traveller · Visited <date>" |
| **1018** | B | ACCEPTED | B-01 to B-07 OPEN (`docs/BLOCKERS.md:10-16`); documentation is the right evidence for this claim |
| **3000** | F | ACCEPTED | `destination_photos = 0` (`DATABASE_RESTORE.md:18,50`; rebuild JSON); the OSM export excludes photos and descriptions; Wikidata off by default |
| **3001** / 511 | F / A | ACCEPTED / DUPLICATE | Hero only from Nearby Favourites with cohort 3. Fix risks in §6 |
| **4501** | I | ACCEPTED | Manifest line 11 in every variant; B-36/B-38 OPEN; `Location.kt:7` comment contradicts it |

## 5. P2/P3 results that change the record

| Finding | Owner | Verdict | Reason |
|---|---|---|---|
| 3500 | G | **RECLASSIFIED P2 → P1** | §23 P1 includes "incorrect destination info"; §20 asks whether a distant destination can appear nearby. Whenever a hero exists, every alternative's distance is measured from the hero but printed as a bare "X km" (`QuietNearbyScreen.kt:517-520`). G measured 10/10 and 542/542. The recommended fix for FINDING-3001 (a fallback hero) would make every Quiet Nearby view affected. The fix is Android-only and small |
| 4516 | I | **RECLASSIFIED P3 → P2** | Logout and session expiry delete `pending_mutations` without a sync attempt or warning (`CacheDatabaseCleaner.kt:19-27`). This silently loses user changes, and FINDING-1019 / FINDING-4514 can trigger it without user action. Not P0, because it is limited to unsynced wishlist changes |
| 1008, 511, 1512, 2014, 2012, 2009, 1517, 1028 | B, A, C, D, D, D, C, B | DUPLICATE | Of 1501, 3001, 1006, 526, 501, 1025, 1026 and 1508 respectively. K must use the canonical severity: 1008 becomes P1 with 1501, and 511 becomes P1 with 3001 |

The other 32 sampled P2/P3 findings are ACCEPTED with source checks recorded per finding. Notes for K:
- **1010** is correctly not P0: spending is capped by the PostgreSQL credit ledger, so the risk is exhaustion, not uncontrolled spend.
- **1004** is correctly P2 because the path is off by default; B's escalation rule (P0-class if the pipeline is enabled) should be kept.
- **522** is a real gap rather than a false positive. The perf batches from the brief are absent from the snapshot and may already address it.
- **1011** is now reproduced at middleware level (TEST-5503).

## 6. Do the proposed fixes cause harm? (§24)

Only risks found are listed. "None found" means none of these were found: compatibility break, Android performance regression, more backend requests, more paid-provider calls, extra maintenance, destructive database change, blocked data population, misleading crowd information.

| Finding | Risk in the proposed resolution | What to do instead or in addition |
|---|---|---|
| 3001 | **More paid-provider calls and wider exposure to 3500.** A non-community fallback hero switches Android from the lat/lon request (never looks up) to the `destination_id` request, which starts BestTime lookups on every first Quiet Nearby open: up to 12 credits per hero per local hour (`crowds/router.py:470-505`). With the default 200-credit monthly budget, a few heroes exhaust it. Every view also inherits the 3500 distance error | Load a fallback hero with `fetch=cache` until a launch budget is approved; fix 3500 first |
| 508, 1503, 2008 | **Misleading content (§4).** Editorial items stored as community footprints with `verified=false` would still render as "Anonymous traveller · Visited <date>". F requires an Android label for editorial *authors* (`SEEDING_BLOCKERS.md:36`), which covers tips but not footprints | Expose provenance in `CommunityFootprint` / `LocalAwarenessItem` (additive) and change the Android labels before any editorial row is community-visible |
| 503 | "Block grants until then" also blocks community sharing, so no user can publish footprints or tips at launch | State it as a product decision |
| 504 | "Build a user referral flow" adds unapproved scope (creator-only referrals in `KIRO_LOCAL.md`) | Keep it as a product-owner option only |
| 1001 | B's alternative "re-point footprints and wishlist items on merge" rewrites data and can collide with the wishlist (user, destination) key and the one-footprint-per-destination points key | Prefer C's read-side fix (owner's own rows load unfiltered summaries); keep community feeds filtered |
| 1501 | Copies cached under `public, max-age=86400` outlive the fix by up to a day | Shorten max-age for user media or purge on removal; reuse the existing `media.hide_for_review` |
| 509 | A build check that fails on empty keys would break debug, demo and CI builds if applied everywhere | Limit it to release/live variants |
| 1006 | Adding a status value changes the hours contract | Additive: Android `WireEnum` maps unknown values to UNKNOWN, so ship the Android mapping first |
| 1002, 4001 | Raising the BestTime budget increases spend by design | Size it from Quiet Nearby hero lookups as well as destination opens (the 1002 correction) |
| 500, 502, 505, 506, 507, 539, 1000, 1003, 1018, 1502, 2002, 3000, 3500, 4501, 4516 | None found | |

No proposal recommends new infrastructure. Every Redis mention refers to the existing optional `ROVA_REDIS_URL` rate-limit store (H, 08-performance), which matches §3 ("evaluate existing architecture first"). No destructive migration is proposed: the schema prerequisites (`account_type`, provenance columns) are additive.

## 7. §24 audit-quality challenges

| Challenge | Result |
|---|---|
| Missed features, endpoints, navigation | All 44 `*Route` classes in `Routes.kt` appear in `SCREEN_INVENTORY.md`; D's navigation graph was spot-checked against `RovaAppShell.kt` and the feature entries, with no discrepancy found. Endpoints: E's request replay covers all 78 app-facing operations (TEST-2504). New: FINDING-5500 and FINDING-5501 (§8) |
| Incorrect JSON mismatch reports; serializer mappings | None. E compiled the real DTOs with the real `RovaJson` (`ignoreUnknownKeys`, `explicitNulls`, no coercion, `WireEnum` → UNKNOWN) and decoded 95 real backend payloads with 0 failures (TEST-2503). All 19 SEMANTIC_MISMATCH matrix rows map to findings |
| Wrong assumptions about optional values or requirements | FINDING-504 (referrals are creator-only by approved scope). Local Experiences correctly treated as a product decision (1025/2009) |
| Freshness interpretation | Checked 514, 2503, 4000 and E's TEST-2507 (no expired value stays current server-side). `DATA_FRESHNESS_AUDIT.md` was not re-reviewed in depth |
| Mock vs production confusion | None. Demo-only behaviour (ribbon, simulated crowd, demo seed refusing live) and the live billing placeholder are correctly separated |
| False claims of missing database support | None. 1502/1503 match the models; F correctly says destination photos with licence fields are supported |
| Implementation overlooked on another path | FINDING-1002 (Quiet Nearby lookup path); FINDING-507 nuance (billing library declared, not implemented) |
| False-positive performance problems | None. 522 and 4000 confirmed; 523 is a code-derived count and labelled as such |
| Unsupported infrastructure recommendations | None (§6) |
| Unnecessary API/UI changes | 504's user referral flow. 1010's sign-in requirement is correctly routed to the product owner |
| Missing seeding requirements | Android labelling of editorial footprints (508, 1503) |
| Unverified readiness claims | None blocking. G labels each journey's verification class and marks only 09 and 17 as "Works". FINDING-3001 mixes backend runtime with Android static evidence; K should report component-level status |
| Findings without evidence | None. All 146 have paths and line numbers, all in range (§9) |
| Duplicates | 18 marked (10 among P1) |
| Contradictions | Severity and flag conflicts inside duplicate pairs: 1008 P2 vs 1501 P1; 511 P2 vs 3001 P1; 1512 MEDIUM vs 1006 HIGH; 506 `blocksLaunch` UNKNOWN vs 2000 true. `07-integration/END_TO_END_JOURNEYS.md:51` repeats 504's "no code for normal users" framing; D's `USER_JOURNEY_MAP.md:47` states it correctly |
| Incorrect severity | 3500 (up to P1) and 4516 (up to P2). Also considered and kept: 1000 P1, 1010 P2, 1004 P2, 513 P2, 3001 P1 |

## 8. Missed findings

- **FINDING-5500** (P2, routed to B). A verified referral converts only on a verified paid Play purchase (`creators/service.py:170-224`; called from `billing/service.py:398, 429`), which live cannot make (FINDING-507). Fixing code entry (FINDING-2002) alone will not make referrals work.
- **FINDING-5501** (P2, routed to K, product decision). Both non-deferred Plus benefits, 3D terrain (506) and crowd predictions (1003), are unavailable in live. Hidden Gems stays deferred under §31.1 and is not assessed as a defect. Selling Plus at launch would deliver none of the two.

Details and candidates examined but not filed: `MISSED_FINDINGS.md`.

## 9. Artifact consistency (machine checks by J)

- **Findings files.** 146 findings across 10 files. No duplicate IDs. Every finding has all 31 keys of the shared schema. All enum values are valid. Every ID is inside its agent's range.
- **Cited paths and lines.** Every path in `paths` and `lineNumbers` exists at the audited commit, except one audit-document path in FINDING-3003 (`docs/audit/.../ENVIRONMENT_CAPABILITIES.md`, a cross-reference rather than snapshot source). Every line range is within its file's length.
- **Cross-references.** No dangling `FINDING-`, `TEST-`, `FEAT-`, `JOURNEY-`, `DEP-` or `CONTRACT-` references.
- **Confidence vs verification.** Three findings pair CONFIRMED with DOCUMENTATION ONLY (1018, 1025, 2009). This is acceptable, because each claim is about what documents say.
- **Test records.** 135 records (PASS 73, FAIL 40, BLOCKED 16, NOT EXECUTED 6) before J. They reconcile with `11-testing/TEST_RESULTS.json` totals. J adds 4.
- **Test status semantics are mixed.** B, C, E and G record a reproduced defect as FAIL (for example TEST-1010 to TEST-1015, TEST-2506). Some probes record weak behaviour as PASS (TEST-1024, TEST-3500, explained in `TEST_EXECUTION_REPORT.md` §2). K must not present the 73 PASS records as 73 healthy behaviours. J's records use FAIL for a reproduced defect.

## 10. Hidden Gems (§31.1)

Compliant. No finding treats missing Hidden Gems functionality as a defect or blocker. The only Hidden Gems-tagged finding (536) is an ordinary performance effect of its code on Explore, filed with `launchScope: LAUNCH` and `blocksLaunch: false`. F documents Hidden Gems seeding needs separately (`SEEDING_READINESS_AUDIT.md` §9), and FEAT-011 is DEFERRED in D's inventory. G's observation that Quiet Nearby and search show gem names to free users is left for the product owner (`TMP/hidden-gems/G.md`), not filed as a defect; J agrees. FINDING-5501 mentions Hidden Gems only to exclude it.

## 11. Items for K

1. Merge the 18 duplicates into their canonical IDs, using the canonical severity (§4, §5). Expected distinct P1 count is 23 (22 if 504 merges into 2002).
2. Apply the Phase 5 outcomes for the 7 routed items.
3. Carry the fix risks in §6 into the roadmap, especially the order 3500 → 3001 fallback hero with `fetch=cache`, and editorial labelling before any editorial seeding.
4. Put FINDING-5501 (Plus at launch), the minSdk question (`REPOSITORY_SNAPSHOT.md:93`: snapshot is 26, brief says 33) and Local Experiences (1025) in `UNRESOLVED_DECISIONS.md`.
5. Report test outcomes with the mixed PASS/FAIL semantics in mind (§9).

## 12. Limitations of this review

- Android was reviewed statically only: no SDK or device, as for every agent.
- Not every P2/P3 finding was reviewed (§3).
- `DATA_FRESHNESS_AUDIT.md`, `PREFETCH_AUDIT.md` and the contract fixtures were not re-reviewed in depth.
- J re-ran only the backend P1 runtime claims and one middleware claim. Other runtime results (for example C's TEST-1510, H's TEST-4002/4003, G's TEST-3510/3512) were accepted on the owners' records after source checks.
- During analysis, J wrote two short-lived scratch files directly under `/tmp` (a route-name list and a dry-run copy of the wrapper) instead of `/tmp/rova-audit/J/`. `/tmp` is private to each tool call, so both disappeared when the call ended; nothing persisted outside J's scope.
