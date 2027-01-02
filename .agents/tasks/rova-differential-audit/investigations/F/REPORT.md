# Investigation F — Community, creator and social functionality reconciliation

Refs: Android main 63bcb0e (contract 0.11.0). Baseline A backend = main 63bcb0e (0.11.0). Baseline B backend = backend/perf-batch3 68cbe70 (0.14.0; stack #11 → #13 → #14 → #15). PR #11 head 0159176 was also run on its own to attribute fixes. b9abaf9 (owner's former local backend, contract labelled 0.4.0) is historical only, per Addendum 1.

## Conclusions

1. **Creator applications and social handles.** Android main has a new multi-step application form wired to `POST /creators/applications`. `ApplicationCreateDto` and the mapper conform to contract 0.11.0 (commit 5f7bb2b: handles `String? = null`, blank → null). The contract and every backend ref from main through 68cbe70 define the same rule: both handles are optional, and at least one is required. At runtime main, #11 and #15 return 201 for Instagram-only, X-only and both, and 422 for none.
   - The Android **form** still requires both profiles ("Both profiles are required"), with X's 15-character rule. These are the b9abaf9 backend rules: the Android rule agrees with b9abaf9 on 50 of 52 corpus checks and with main/#11/#15 on 31 of 52. As a result, applicants with only one platform cannot apply on either baseline (**NEW-F-001**, P2). This is the one conclusion in F that would change if b9abaf9's backend were used.
   - Every handle value the Android form accepts is also accepted by the backend on all refs, so the form never sends something the server rejects.
   - The backend accepts cross-platform links in either field and keeps only the username (**NEW-F-003**, P3; Android users are not affected).
   - In live configuration every application is refused with 503 `creator_terms_not_published` until the owner publishes programme terms. This held on all four refs (FINDING-1024).
2. **Privacy of creator data.**
   - Referral listings are anonymous: no referred-user id or name appears (runtime).
   - Creator application rows are deleted with the account (runtime p23).
   - The account export omits the submitted full name and contact email (**NEW-F-002**, P3).
   - The b9abaf9 snapshot's backend changes are not on main or any PR. They make both handles required, use per-platform patterns, relabel demo data ("(demo)" removed, "Simulated" → "Test data") and gate the demo admin account to localhost.
3. **Referrals.** Creators can share their code (ACTION_SEND). Nobody can enter one: no Android screen calls `applyReferralCode` (FINDING-2002, both baselines). Referral conversion still depends on a verified Play purchase, which the live build cannot make (FINDING-5500).
4. **Community footprints.** The feed, detail of loaded items, reactions, create/edit/delete and the new postcard UI are wired. The feed is anonymous at runtime: no author fields. Several defects remain:
   - Reporting a footprint is missing on Android, although the backend flag endpoint works (FINDING-539).
   - Approved photos stay publicly downloadable after a footprint is deleted or sharing consent is revoked, on all backends (FINDING-1501). The partial fix in cab2a85 was reverted on main by 9302111 and exists on no PR.
   - `GET /footprints` returns 500 once a visited destination is deactivated, on all backends (FINDING-1001).
   - Page 2 of my footprints, wishlist, notifications and creator referrals returns 500 on main. PR #11 fixes this, so it is resolved on Baseline B (FINDING-1000).
   - Points are promised to every user, but only creators earn them (FINDING-5502, runtime 0 points for a non-creator).
5. **Community profiles, travel posts, comments and follows** do not exist in Android, in any backend, or in contracts 0.11.0–0.14.0 (FINDING-508, FEAT-2010). There is no evidence that they are in launch scope.
6. **Android changes on main that touch F findings:**
   - Owner-only photos are now fetched with the token (FINDING-512, fix present, not executed).
   - Footprint photos are cropped and re-encoded, and upload errors are differentiated (FINDING-533, partial; tip photos unchanged).
   - Cache-first reads exist for Explore and Quiet Nearby only (FINDING-522, partial).
   - More hard-coded English strings were added (FINDING-530).
7. **The backend PR stack fixes only these items in F's scope:**
   - Cursor parsing (FINDING-1000 resolved; FINDING-1013 partly: 400 `invalid_cursor` with headers, but the unhandled-500 path still drops the headers).
   - The optional-auth OpenAPI declaration (FINDING-2507).
   - One documented BestTime column (FINDING-1520, partial; reward tables still undocumented).
   - Nothing else in the community, creator or media code changes between main and 68cbe70.

### Counts (50 baseline findings in scope)

| Classification | Baseline A | Baseline B |
|---|---|---|
| STILL VALID | 44 | 40 |
| PARTIALLY RESOLVED | 2 (522, 533) | 4 (522, 533, 1013, 1520) |
| ALREADY RESOLVED | 0 | 2 (1000, 2507; both in PR #11) |
| REQUIRES RUNTIME VERIFICATION | 1 (512) | 1 (512) |
| INSUFFICIENT EVIDENCE | 3 (2010, 3002, 4508) | 3 (2010, 3002, 4508) |
| Others | 0 | 0 |

In `finding_evidence.json`, `proposed_classification` = Baseline A. Each entry also has `proposed_classification_baseline_a`, `proposed_classification_baseline_b` and `differs_if_b9abaf9_backend_used`. `stash_dependent` is false everywhere because Addendum 1 identifies the stash as b9abaf9, which was inspected and run. The three INSUFFICIENT EVIDENCE entries are discovery-screen and launch-geography findings owned by Investigations A and D; F did not finish them.

The P1 launch blockers in scope remain open on both baselines: 500, 503, 508, 539, 1001, 1501, 1502, 1503, 2002 and 3001. FINDING-1000 is open on A and resolved on B.

New candidates: 3 (NEW-F-001 P2, NEW-F-002 P3, NEW-F-003 P3). None blocks launch.

## Scope

Findings selected: every baseline finding whose `affectedFeatureAll` includes FEAT-009 (Local Awareness tips), FEAT-010 (Community Footprints), FEAT-014 (Profile), FEAT-021 (Creator Programme), FEAT-2009 (referral attribution), FEAT-2010 (community profiles/posts) or FEAT-2017 (points/rewards). That gives 50 findings. Some are cross-cutting (500, 522, 2010, 3002, 3502, 4508, 530). Their entries cover only the community side; other investigations own the rest.

Per-capability statuses: `community_status.json` (17 capabilities, each with Android UI, backend endpoint location, contract coverage, privacy/permissions, end-to-end status and Baseline A/B status).

## Method

- **Static analysis.**
  - `git diff 21b66d1 63bcb0e` on every cited Android path. Backend and contracts are byte-identical between those refs (empty `git diff --stat`), so baseline backend line references still hold on main.
  - `git diff 21b66d1 68cbe70` (and the per-PR increments) on every cited backend path.
  - The snapshot's own changes: `git diff 18f170a b9abaf9`.
  - Android wiring: each Retrofit method in `Services.kt` was mapped to its `core/data` caller, and each repository method to feature callers (`git grep` at 21b66d1 and 63bcb0e).
  - `ApplicationCreate` in `contracts/openapi.yaml` and `creators/router.py` was compared on all seven refs.
- **Runtime (backend).** I used a disposable PostgreSQL 16.10/PostGIS 3.4 on port 55446 with its data directory under scratch/F, synthetic fixtures only, and BestTime and every outbound proxy disabled. On the exported trees of main, #11, #15 and b9abaf9 I ran 25 probes (9 baseline agent B probes re-used unchanged, 16 new), the existing creator/engagement/reward suites, and a 26-value handle corpus through the real pydantic model. Details are in testing_record.md. The harness and raw results are kept in `harness/` and `evidence/`.
- **Android rules.** The handle regexes were read from `CreatorViewModels.kt` on main and applied with Java (corretto-21). The surrounding `isHandle` logic is a line-by-line transliteration, not compiled Kotlin.

## Blocked or not done, and why

- Android build, unit tests (including `CreatorViewModelsTest.formValidationFollowsContract`, which asserts the both-required rule), instrumentation tests (`CreatorJourneyTest`, `FootprintCropTest`) and device checks were not run, because the sandbox has no Android SDK. All Android statuses are static. The owner-reported build PASS and test counts remain external evidence, and unit tests would not prove integration anyway.
- No end-to-end run of the Android app against any backend, for the same reason.
- JSON decoding of 0.14.0 responses with the Android DTO harness was not repeated in F. Investigation C owns it. For `ApplicationCreate` and `Application` no field changed between 0.11.0 and 0.14.0 (statically verified).
- Not re-run at runtime in this pass, so their status is static: FINDING-1007, 1014, 1023, 1510 and 4513.
- Unresolved owner and product decisions behind open items:
  - Publishing creator terms (FINDING-1024).
  - The one-or-both handle rule (NEW-F-001).
  - The consent policy version (FINDING-503).
  - Whether community profiles or posts are launch scope (FINDING-508).

## Notes for consolidation

- Android legal links (including the community guidelines) are on main, but the hosted documents from cab2a85 were untracked by 9302111. This is Investigation A's item, recorded here because it affects community-content rules.
- Merge-order impact in F's scope: for these findings, combining main's Android with the stack needs no Android changes. ApplicationCreate, the Footprint and community schemas, and the creator schemas are unchanged in 0.12.0–0.14.0. The only new behaviour Android sees is 400 `invalid_cursor` replacing 500, which `SafeApiCall` already maps through `RovaError.Validation` (SafeApiCall.kt:113). That mapping is static; it was not executed.
