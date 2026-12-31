# Phase 5 reinvestigation, round 1 (Agent R)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. Gate input: `TMP/review/review-gate.json` (verdict CHANGES_REQUESTED, 7 routed findings). Review: `AUD/12-review/INDEPENDENT_REVIEW.md` and `AUD/12-review/DISPUTED_FINDINGS.json`. `TMP/review/correction_rounds.json` now reads round 1.

## How this round ran

- One fresh session acted for the owning investigators A, B, C, G and I, as `00-preflight/KNOWN_LIMITATIONS.md` records. Nothing ran in parallel, and no original investigator session was re-spawned.
- Only the routed findings were changed, plus FINDING-1024, because the routed correction for FINDING-5500 asks for a dependency to be added to it. `AUD/12-review/` and the gate file were not edited.
- Each revised finding keeps its ID. Its `revisionHistory` has a new entry with `round: 1`, `by: "R (acting for <letter>)"`, the change, the reason, the reviewer's verdict and required correction, and `previous`, which holds the old value of every changed field. Nothing was deleted.
- The edits were applied by `TMP/R/apply_round1.py`, which refuses to run twice.
- Tests: one harness call (`TMP/harness/R/run_r.sh`, a copy of the Phase 0 harness with the scratch root moved to `/tmp/rova-audit/R`). It used the disposable database `rova_audit_r` on port 55439, which was destroyed with `/tmp` when the call ended. BestTime was disabled in the environment (empty keys, dead base URL). BestTime was enabled only inside the test process, through the suite's `FakeClient`; Play was unconfigured. The call ran 18 existing repository tests and 3 new probe functions (`TMP/harness/R/test_agentr_probes.py`), and all 21 passed (the probes record observations and do not assert the defects). There are 6 records: `TMP/tests/R.json`, appended to `AUD/11-testing/TEST_RESULTS.json` (now 141 records), with a revision note in `AUD/11-testing/TEST_EXECUTION_REPORT.md` section 8. No provider was called and nothing was seeded.

Command (TEST-6000 to TEST-6004):

```
bash .agents/tasks/rova-full-stack-audit/harness/R/run_r.sh R -- bash -c 'cp "$AUDIT_TMP/harness/R/test_agentr_probes.py" tests/ && pytest -p no:cacheprovider -q -rfEs --junitxml="$AUDIT_TMP/R/pytest_junit.xml" tests/besttime/test_service.py tests/test_sprint4_regressions.py tests/test_billing_creators.py tests/test_agentr_probes.py -k "quiet_nearby or explore_and_map_browsing or referral or test_r0"'
```

Result: `21 passed, 71 deselected in 11.90s` (`TMP/R/run.log`, `TMP/R/pytest_junit.xml`, observations in `TMP/R/r_probe_results.json`).

## Outcomes

| Finding | Owner | Reviewer verdict | Outcome |
|---|---|---|---|
| FINDING-504 | A | PARTIALLY ACCEPTED | **Revised** |
| FINDING-508 | A | PARTIALLY ACCEPTED | **Revised** |
| FINDING-1002 | B | PARTIALLY ACCEPTED | **Revised** |
| FINDING-1503 | C | PARTIALLY ACCEPTED | **Revised** |
| FINDING-3500 | G | RECLASSIFIED P2 → P1 | **Revised** (P1, `blocksLaunch: true`) |
| FINDING-4516 | I | RECLASSIFIED P3 → P2 | **Revised** (P2) |
| FINDING-5500 | B | MISSED | **Revised**: recorded in `BACKEND_FINDINGS.json` with J's ID, kept separate from FINDING-1024 |

## FINDING-504 (A): Refer a Friend

**Required.** Retitle it to the code-entry and card-audience gap. Move "user-to-user referral flow" to `alternativeResolution` as unapproved scope. Add FINDING-2002, 1024, 507 and 5500 as dependencies.

**Evidence (source at the snapshot, static).**
- Approved scope: referral codes and points belong to approved creators. See `ROVA_UI/KIRO_LOCAL.md:24` (Creator Programme owns verified referrals), `:50` (10 points per verified referral), `:104` (Explore shows the "creator/referral entry where approved") and `docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:22` (a creator's personal code), `:26-27`.
- The Explore card is rendered for every user with no audience condition (`android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt:296-304`). Its copy is "Refer a Friend" / "10 ROVA Points per verified referral." (`android/feature/explore/src/main/res/values/strings.xml:13-14`). It opens `CreatorProgramRoute` (`ExploreFeatureEntry.kt:37`).
- `applyReferralCode` appears only in `PlusRepositories.kt:174-178`, its interface (`Repositories.kt:391`), `Services.kt:542` and tests. Nothing under `android/feature/*/src/main` calls it (`git grep` at the snapshot).

**Revision.**
- New title: "Refer a Friend cannot be completed: the Explore card promises creator-only referral points to every user, and no screen lets a referred user enter a creator's code".
- The expected and observed behaviour, root cause and user impact are reframed to the approved creator-only model. The observed behaviour now names the two other blocks on the journey: FINDING-1024 (terms) and FINDING-507 / FINDING-5500 (paid conversion).
- `recommendedResolution`: code entry (FINDING-2002), plus a card limited to, or worded for, its audience (FINDING-2003). K may merge this finding into FINDING-2002.
- `alternativeResolution`: user-to-user referral flow, marked as unapproved new scope for the product owner.
- Dependencies are FINDING-2002, 2003, 1024, 507 and 5500. FINDING-2003 goes beyond the requirement: it is D's record of the card-audience half.
- Regression tests and acceptance criteria were rewritten to match. Complexity changed from L to M, because the L came from the removed user-referral build.
- Severity stays P1 and `blocksLaunch` stays true.

**Still unobtainable.** Android UI behaviour (TEST-6005 BLOCKED: no SDK or device).

## FINDING-508 (A): community profiles and posts

**Required.** Rewrite option (a): editorial footprints or tips need at least an API provenance field (B0-4) and an Android label that replaces "Anonymous traveller" / "Visited" before any is shown. Link FINDING-1503 and `06-data-readiness/SEEDING_BLOCKERS.md:21-22`, `:36`.

**Evidence.**
- Labels: `FootprintScreens.kt:375-377` prints `fp_anonymous` "Anonymous traveller" and `fp_visited_on` "Visited %1$s" (`footprints/src/main/res/values/strings.xml:18-19`).
- Tips show "Shared by %1$s" or "ROVA traveller" (`LocalAwarenessTipDialog.kt:222-227`; `localawareness/src/main/res/values/strings.xml:26-27`). The reviewer named only the footprint labels; the tip labels were found during this check.
- Database: `engagement/models.py:69` (`community_requires_verified`). TEST-6004 re-ran the insert: `IntegrityError` naming `ck_footprints_community_requires_verified`, 0 rows stored.
- API: in the generated OpenAPI, no property of `CommunityFootprint` (11), `LocalAwarenessItem` (17) or `LocalAwarenessAuthor` (1) contains provenance, source, editorial or account_type (TEST-6004).
- `SEEDING_BLOCKERS.md:21` is B0-4 (account type and content provenance exposed in the API), `:22` is B0-5 (editorial items with `verified = false`) and `:36` is the Android label for editorial authors.

**Revision.**
- Option (a) in `recommendedResolution` was rewritten as required. It also names the tip author line.
- The label facts were appended to `observedBehaviour`, with path and line references for the labels and the constraint.
- Dependencies added: FINDING-1503, `SEEDING_BLOCKERS.md:21-22 (B0-4)`, `SEEDING_BLOCKERS.md:36` and TEST-6004.
- One regression test and one acceptance criterion were added for the editorial label.
- Severity, confidence, status and flags are unchanged.

**Still unobtainable.** Android rendering (TEST-6005 BLOCKED).

## FINDING-1002 (B): no current crowd reading by default

**Required.** Replace the sentence "Lists only read caches, so BestTime data appears only after someone opens a destination" with the Quiet Nearby lookup facts. Size the budget advice to include Quiet Nearby hero lookups. Link FINDING-4000, 4001 and 3001.

**Evidence.**
- Source: `ensure_fresh` is called only from `crowds/router.py:195` (crowd sheet, `fetch=demand`, single destination), `:235` (typical week, `fetch=demand`), `:486` (Quiet Nearby origin) and `workers/tasks.py:139` (proactive plan, `besttime_proactive_live_enabled` default false, `config.py:143`).
- Quiet Nearby enrichment runs only when `origin is not None and fetch == "demand" and besttime.configured()` (`router.py:470`). The per-request cap is `QUIET_NEARBY_CREDIT_CAP = 12` (`besttime/service.py:70`), there is one run per origin per local hour (`claim_hour`, `router.py:481-482`), and up to `besttime_quiet_nearby_max_enrichments = 3` alternatives are enriched (`config.py:137-138`; `enrich` at `service.py:1058-1079`). `engine.conditions_for` is cache-only (`engine.py:333-335`).
- Android sends `destination_id` whenever a hero exists (`CrowdRepositories.kt:96-99`). Otherwise it sends lat/lon (`:101-102`). It sends `fetch=demand` on the first load, on retry and on refresh (`QuietNearbyViewModel.kt:155, :180, :184`).
- TEST-6000: 10 existing Quiet Nearby / zero-credit repository tests passed, among them `test_quiet_nearby_enrichment_is_bounded`, `test_quiet_nearby_hourly_cap_per_origin`, `test_launch_explore_and_map_browsing_consume_zero_credits` and `test_second_quiet_nearby_request_in_the_same_hour_is_cache_only`.
- TEST-6001, Android's exact requests against the fake provider. Hero request: 4 `forecast_new` calls and 8 credits reserved. Same-hour refresh: 0 calls. No hero (lat/lon with `fetch=demand`): 0 calls, and all 9 alternatives were `unverified`. Explore, destinations and `conditions?bbox`: 0 calls.

**Revision.**
- The sentence was replaced with the required text plus path, line and test references.
- `userImpact` now says that, without a hero, alternatives stay unverified even with BestTime enabled.
- `infraCostImpact` and `recommendedResolution` now size the budget from destination opens plus Quiet Nearby hero lookups (12 credits per hero origin per hour; same-hour refreshes are free). They also note that a FINDING-3001 fallback hero would turn every first open into a hero lookup unless it loads with `fetch=cache`.
- Dependencies added: FINDING-4000, 4001, 3001, TEST-6000 and TEST-6001. Paths, lines, symbols and two existing regression tests were also added.
- The core claim, P1, `HIGH CONFIDENCE`, `STATICALLY VERIFIED` and `blocksLaunch: true` are unchanged. The new runtime evidence covers the request paths, not the default-configuration claim itself.

**Still unobtainable.** Real BestTime credit usage and latency, because no provider may be called. The 8-credit figure comes from the fake client with forecasts set to "unavailable" (no live calls); with live calls the cap is 12.

## FINDING-1503 (C): community model cannot hold editorial content

**Required.** Add to `recommendedResolution` and `acceptanceCriteria` that provenance is exposed in `CommunityFootprint` and `LocalAwarenessItem` (additive), and that Android renders an editorial label instead of "Anonymous traveller" / "Visited" before any editorial row is community-visible. Add a dependency on FINDING-508.

**Evidence.**
- `engagement/schemas.py:72-86` (`CommunityFootprint`, no provenance) and `discovery/schemas.py:251-278` (`LocalAwarenessAuthor` has only `display_name`; `LocalAwarenessItem` has no provenance).
- TEST-6004 reproduced both facts: the constraint rejects the insert, and the generated OpenAPI has no provenance-like field.
- `android/core/network/src/main/kotlin/com/rova/core/network/RovaJson.kt:21` sets `ignoreUnknownKeys = true`, so an additive field does not break current clients.

**Revision.**
- `recommendedResolution` now says a column alone is not enough. Before any editorial row is community-visible, the API must expose provenance additively in both schemas, and Android must render an editorial label on footprints and tips.
- Two acceptance criteria and two regression tests were added (contract and Android label).
- Dependencies added: FINDING-508 and TEST-6004.
- Severity and flags are unchanged.

**Still unobtainable.** Android label rendering (TEST-6005 BLOCKED).

## FINDING-3500 (G): alternative distances measured from the hero

**Required.** Raise the severity to P1, reassess `blocksLaunch` (J recommends true) and add FINDING-3001 to the dependencies.

**Evidence.**
- `QuietNearbyScreen.kt:518-520` prints `distanceMeters` as `qn_distance_km` "%1$s km" (`strings.xml:31`). It falls back to `qn_distance_from` only when `distanceMeters` is null, and `CrowdMappers.kt:181` always fills it from `distance_m`.
- TEST-6002 re-ran the backend half: for the hero request, 8 of 8 alternatives had `distance_m == distance_from_origin_m`. The earlier records stand: TEST-3502 (10/10), TEST-3512 (542/542) and the demo case in TEST-3510.

**Reassessment of `blocksLaunch` (acting for G).** The defect appears on every Quiet Nearby view that has a hero, whatever the hero's source. Organic Nearby Favourites need 3 distinct savers, and the non-community fallback hero recommended for P1 FINDING-3001 would make the defect universal. Without a hero, Android sends lat/lon and the distances are from the user, so an empty launch database hides it only until a hero exists. Wrong distances on the quieter-alternatives screen are incorrect destination information (§23 P1), and the fix is small and Android-only. Result: `blocksLaunch: true`.

**Revision.**
- Severity is now P1 and `blocksLaunch` is true.
- Dependencies added: FINDING-3001 and TEST-6002.
- `userImpact` states that the defect follows the hero source. `recommendedResolution` adds "ship before, or together with, any FINDING-3001 hero fallback".
- The TEST-6002 result was appended to `observedBehaviour`.

**Still unobtainable.** On-device rendering (TEST-6005 BLOCKED). G's JVM decoding (TEST-3508, TEST-3515) was not repeated.

## FINDING-4516 (I): offline wishlist changes deleted at logout

**Required.** Raise the severity to P2 and record the user-visible loss in `userImpact`.

**Evidence (static).**
- `CacheDatabaseCleaner.kt:19-27` deletes `pendingMutationDao` (`:23`) and the sync state (`:25`) in one transaction. `DefaultSessionRepository.kt:160-175` always ends the session after a bounded logout call. `DataCleanup.kt:42-49` runs the cleanup.
- The queue holds wishlist saves and removals (`WishlistDao.kt:139-154`, `recordAdd` / `recordRemove`).
- With the sync token gone, the next sync is full (`OfflineFirstWishlistRepository.kt:177-190`). A full sync replaces the local list with the server copy (`:205`).

**Revision.**
- Severity is now P2.
- `userImpact` was rewritten: places saved offline are missing after the next sign-in, places removed offline reappear, no warning is shown, and FINDING-1019 / FINDING-4514 can trigger it without user action.
- `observedBehaviour` gained the mutation types and the full-sync evidence. Paths, lines and the TEST-6005 dependency were added.
- `blocksLaunch` stays false. The loss is limited to unsynced wishlist changes that the user can redo; the reviewer also rated it below P1.

**Still unobtainable.** Running the Android regression test "logout with a pending mutation triggers sync or warning" (TEST-6005 BLOCKED). The repository has no such test.

## FINDING-5500 (J, missed; owner B): referrals cannot convert in live

**Required.** Confirm it against `creators/service.py` and `billing/service.py`. Record it in `BACKEND_FINDINGS.json` with its ID, or state why it belongs in FINDING-1024. Add it to the dependencies of FINDING-1024.

**Evidence.**
- `attach_referral` (`creators/service.py:170-201`) creates a `joined` attribution, only before any paid purchase and inside the referral window. `on_purchase_paid` (`:204-227`) converts it and awards `REFERRAL_POINTS` only for `purchase.is_paid`.
- `on_purchase_paid` is called only from `verify_purchase` (`billing/service.py:397-398`) and `reconcile_token` (`:428-429`). No other code sets a referral to `converted` (`git grep` of `on_purchase_paid` / `is_paid` in `backend/app`).
- `get_play_client` raises 503 `billing_provider_not_configured` without a package name and service account. It refuses the simulated `demo` provider outside demo mode (`billing/google_play.py:155-170`).
- Android live binds `LiveUnconfiguredBillingChannel` (`LiveBindingsModule.kt:33-59`). This is static evidence; FINDING-507 covers it.
- TEST-6003, default live server configuration: the code was accepted (201, `joined`), `POST /billing/verify` returned 503 `billing_provider_not_configured`, the creator saw joined 1, subscribed 0 and 0 points, and the attribution stayed `joined`.
- TEST-6000: the repository test `test_referral_rules_points_and_reversal` passed. A trial does not convert, the first verified paid purchase converts once and awards 10 points, and a refund reverses it.

**Decision.** Recorded in `02-backend/BACKEND_FINDINGS.json` with J's ID FINDING-5500, not merged into FINDING-1024. The two have different root causes and different fixes. FINDING-1024 is code issuance: no creator exists until the B-17 terms are published. FINDING-5500 is conversion: it needs Play Billing (B-02) on both Android and the backend. Fixing either one leaves the journey broken.

**Revision.**
- Confidence changed from `HIGH CONFIDENCE` to `CONFIRMED`, and verification from `STATICALLY VERIFIED` to `RUNTIME VERIFIED`. The backend runs justify it; the Android live part stays static and is described as such in `observedBehaviour`.
- Line ranges were corrected: `creators/service.py:170-227` (the function ends at 227); `billing/service.py:397-398` and `:428-429`; `LiveBindingsModule.kt:33-59`. `google_play.py:155-170` and the repository test were added.
- Dependencies added: TEST-6000 and TEST-6003.
- Severity P2 and `blocksLaunch: "UNKNOWN"` are kept. Launch impact depends on whether Plus is sold at launch (FINDING-507 and FINDING-5501 are product decisions).
- FINDING-1024 gained FINDING-5500 as a dependency. That was its only change, recorded in its `revisionHistory`.

**Still unobtainable.** A real Google Play purchase and verification, which would need production credentials. One probe check of plan purchasability used a wrong path (404) and was not re-run. Nothing relies on it; BLOCKERS B-02 documents that state.

## Reports updated for consistency

The shared specification §2 lets R revise "the disputed findings files and their reports". Only statements of a routed finding's severity, or a sentence the reviewer found wrong, were changed. Each change is marked with its Phase 5 origin:

- `09-reliability/RELIABILITY_AUDIT.md`: the FINDING-4516 row (P2), the counts table (P2 7, P3 9) and the note in recommended-order item 5.
- `10-crowd-intelligence/CROWD_DATA_TRACE.md`: the FINDING-3500 row (P1).
- `10-crowd-intelligence/CROWD_TRUSTWORTHINESS_AUDIT.md`: the verdict item 2 note and the table row for FINDING-3500 (P1).
- `10-crowd-intelligence/QUIET_ALTERNATIVE_AUDIT.md`: the FINDING-3500 row (P1).
- `07-integration/END_TO_END_JOURNEYS.md`: journey 16 row. The "no code for normal users" framing was replaced, and FINDING-5500 was added.

## Notes for the reviewer and K

- **FINDING-5500's ID is outside B's range.** It is J's range (5500–5999), but it now sits in `BACKEND_FINDINGS.json`, as the reviewer instructed ("keep the ID"). A range check per file will flag it.
- **Changed P1 count.** Machine count across findings files after round 1: 147 findings (P1 33, P2 62, P3 52). The changes are +1 P2 (FINDING-5500), 3500 P2 → P1 and 4516 P3 → P2. Duplicate merging is K's job.
- **Report counts not recomputed.** Counts or lists in reports not named above were left as they were, because they summarise other agents' sets. K should recompute every count from the JSON files.
- **Overlapping referral findings.** FINDING-504 now overlaps FINDING-2002 (code entry) and FINDING-2003 (card audience). The merge decision is K's.
