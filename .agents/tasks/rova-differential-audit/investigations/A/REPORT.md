# Investigation A — Android implementation and feature reconciliation (63bcb0e)

Scope: Android changes 21b66d1..63bcb0e, new screens and their backend wiring, minSdk 33, legal links and the dropped cab2a85 backend fix, snapshot b9abaf9 files and docs absent from main, Android build/test reproduction, Android-side feature matrix, and revalidation of the Android and feature findings not owned by C (contract JSON shape), E (performance) or F (community, creator, social). Both baselines of Addendum 1 are covered: **A** = Android main + backend main (0.11.0); **B** = Android main + backend 68cbe70 (0.14.0, stack #11→#13→#14→#15). Hidden Gems remains UNDER DEVELOPMENT — INTENTIONALLY DEFERRED and is excluded from figures.

All conclusions are static unless stated. Android was not run on a device or emulator.

## Deliverables
- `finding_evidence.json`: 51 baseline findings, one Baseline A classification each plus a `baseline_b` object.
- `new_findings_candidates.json`: NEW-A-001 … NEW-A-006, full 29-field schema.
- `matrix_android.json`: Android columns for all 41 baseline features, for 21b66d1, Baseline A and Baseline B, with the frontend coverage formula.
- `testing_record.md`: every command run and its result.

## 1. Results

### Findings covered (51)
| Classification | Baseline A | Baseline B |
|---|---|---|
| STILL VALID | 44 | 44 |
| PARTIALLY RESOLVED | 6 (512, 513, 514, 525, 533, 3503) | 6 (same) |
| ALREADY RESOLVED | 1 (502, on main) | 1 (502) |
| others | 0 | 0 |

The PR stack does not change any Android file on the Android side of these findings, and where a backend half exists (528, 2013, 2501, 3500, 4500, 4502, 4504, 4505, 512, 526) the 68cbe70 code was checked and does not change the outcome. So Baseline B classifications equal Baseline A for all 51.

P1 findings in scope: 500, 503, 505, 506, 507, 509, 3500, 4501 remain STILL VALID; 502 is ALREADY RESOLVED.

### New defect candidates (6)
| ID | Sev | Title |
|---|---|---|
| NEW-A-001 | P2 | Shared stale-data banner removed from UiStateContent (0bd07ed); stale cached content shows no age on every screen except Explore |
| NEW-A-002 | P2 | Community cards strip "(demo)"/"(simulated)" from author names in every build; the backend demo seed labels synthetic travellers that way |
| NEW-A-003 | P1 | Published Terms 2.1 §2.1/§2.4 require recorded Terms acceptance and an 18+ confirmation at account creation; neither exists in the app or API |
| NEW-A-004 | P1 | cab2a85 photo-deletion fix dropped by 9302111; absent from main and all of #11–#15; published Terms §13.6 and Delete account §7 promise it; Android main now offers Remove/Replace photo |
| NEW-A-005 | P3 | minSdk 33 undocumented on main (ADR-A003 and setup docs say 26); code cites docs that exist only on b9abaf9 |
| NEW-A-006 | P2 | Baseline B only: Android main sends no `consent_generation`; after withdraw + re-grant, venue-presence events are answered `stale` by 0.12.0+ |

### Frontend implementation coverage
Formula (reproduces the baseline's published 7 of 35): launch features with androidUiStatus = IMPLEMENTED, androidBusinessLogicStatus = IMPLEMENTED and androidApiClientStatus ∈ {IMPLEMENTED, NOT_APPLICABLE} ÷ launch features with a UI.
- 21b66d1: 7 of 35 (20%).
- Baseline A: 8 of 35 (23%). Added FEAT-2014 (Terms and privacy access).
- Baseline B: 7 of 35 (20%). FEAT-2014 added, FEAT-2007 drops to API client PARTIAL because of NEW-A-006.
Other Android column changes: FEAT-005 cacheCompatibility PARTIAL → IMPLEMENTED (cache-first explore). Backend, database, content and contract columns belong to B, D and C.

### Checks blocked
- Android Gradle build and all-module unit tests: BLOCKED, no Android SDK ("SDK location not found", TEST-A-02/03). The owner-reported build PASS and 1,001 tests / 0 failures / 8 skipped remain external evidence (Addendum 1: that count excluded :app unit tests).
- Instrumentation, device and Nothing Phone (3a) checks, including the seven new androidTest classes: BLOCKED.
- Lint (NewApi after minSdk 33): BLOCKED (needs AGP/SDK).
- Partial reproduction: 79 existing unit tests of :core:model, :core:common, :core:network ran on plain JVM and passed (TEST-A-04). This covers 3 of 38 Gradle modules and does not prove integration.

## 2. Android change inventory 21b66d1..63bcb0e
9 commits; 229 files (+14485 −1367); 122 added, 107 modified; all under android/ (confirmed `git diff --stat 21b66d1 63bcb0e -- . ':!android'` is empty). 63 files are resources (drawables/fonts and values). Commits: cab2a85 (legal links + backend fix + website), 6a19585, 18f170a (Creator Program frame), 0bd07ed (UI refresh), d8bb68b (merge main), 5f7bb2b (creator handles optional on the wire), ef9b865 (merge fixes), 9302111 (Android-only: backend restored from main, rova-landing untracked), 63bcb0e (merge).

No route was added: `core/navigation/Routes.kt` is unchanged; the only new navigation file is LegalLinks.kt. "New screens" are new composables inside existing routes:

| New UI | Route | Data / backend wiring (main) |
|---|---|---|
| Creator application, staged (CreatorApplication, …Fields, …Review) | CreatorApplicationRoute, now a full composable (was a dialog) | CreatorApplicationViewModel → `POST /api/v1/creators/applications`, terms from `GET /api/v1/creators/me`. Real endpoint; live acceptance is F's (FINDING-1024). Form requires both Instagram and X (CreatorViewModels.kt:136-138) while the DTO sends blanks as null per 0.11.0 — for F |
| Creator Program landing art (ProgrammeStory, CreatorJourney, LandscapeFrame, art/*) | CreatorProgramRoute | Same overview call as before; art is static |
| Footprint crop (FootprintCrop) and media controls | footprint create/edit | `POST /api/v1/media` via uploadCrop; Remove/Replace photo → PATCH footprint (backend discard missing, NEW-A-004) |
| Footprint postcard (FootprintPostcard) | footprint detail/list | existing footprint data; photo through authenticated `GET /api/v1/media/{id}` |
| Quiet Nearby postcards, PhotoWindows, AlpineSearch, PullCarrier | QuietNearbyRoute | existing `/explore`, `/quiet-nearby`, `/destinations/{id}`; up to 10 alternatives (was 3); photo lookups capped at 3 concurrent |
| Offline package thumbnails (MapPreviewSnapshots) | OfflineMapsRoute | local packages only |
| WaveNavigationBar, RovaSearchPill, TabReveal, TravelLandscape | shell / several | UI only |
| Settings Legal section; sign-in legal links; Plus pre-purchase disclosure | Settings, SignIn, Plus | external website URLs, no API |

Data-layer changes: `RefreshPolicy`, `CachedReads.stream` and `Sourced` (cache-first reads with server-given validity), DeviceAreaMemo (in-memory device-area explore feeds, cleared on sign-out and preference sync), cache pruning once per process, owner-only media fetcher with per-account memory key (cleared on session end), lazy MapLibre initialisation, DebugStrictMode (debug only), `perf` build type (demo only, debug-signed, R8), live-release brand gate. Owner claim "all six perf batches are in 63bcb0e": the marker files named in SOURCE_RECONCILIATION are present (DeviceAreaMemo.kt, DebugStrictMode.kt, OwnerMediaModule.kt, CachedReadsStreamTest.kt, WaveNavigationBar.kt, demoPerf); batch-by-batch verification is E's.

## 3. minSdk 33
- `RovaSdk.MIN = 33` at RovaBuild.kt:28 on 63bcb0e, 9302111 and b9abaf9; `MIN = 26` on 21b66d1, 0159176 and 68cbe70 (line 26). It is applied in `configureAndroidApplication` (line 43) and the library configuration (line 72); every module in settings.gradle.kts uses a rova convention plugin, so all 38 included Gradle modules get 33 (owner says 39; build-logic is a separate included build). COMPILE 37.2, TARGET 36 unchanged.
- Code adapted: SDK_INT gates removed in setup notifications, DownloadNotifications, PlatformLocationFixSource, RovaAppShell. Dead `SDK_INT < Q` branches remain in PrivacyScreen.kt:196, 254 and PresenceAndroid.kt:48, 127 (harmless).
- Effect: setup now always shows the notification prompt (FINDING-505 aggravated). Android 8–12 devices can no longer install.
- Docs: ADR-A003, ENVIRONMENT_SETUP.md:26, LANE_BRIEF.md:36 still say 26; the cited MINSDK33_ADR_AMENDMENT.md is absent from main (NEW-A-005).
- Baseline B: the stack's RovaBuild.kt still says 26 and will conflict with main (exact conflict list is B/C's merge-tree task).

## 4. Legal links, hosted documents and the cab2a85 fix
- Android: LegalLinks.kt plus sign-in and Settings rows are on main (FINDING-502 resolved). The six pages were reachable on 2027-01-01 (TEST-A-05), but their source (`rova-landing/`, 14 files in cab2a85) is not in the repository on any audited ref except cab2a85/b9abaf9 lineage; 9302111 untracked it. Website content is therefore not reviewable from main.
- Backend: cab2a85's `media.discard/remove_file` and their calls in delete_footprint, update_footprint and local_awareness.remove are absent from main and from 0159176, 2d9e6a3, a3d7320, 68cbe70 (`discard()` count 0, cab2a85 not an ancestor); only b9abaf9 has them (count 1). The published Terms §13.6 and Delete account §7 promise this behaviour (NEW-A-004, linked to FINDING-1501).
- Consent versions: the app still records `pending-b13` (FINDING-503) although versioned documents now exist; no Terms acceptance record exists (NEW-A-003).

## 5. Snapshot b9abaf9 versus main (Android and docs)
- Every Android file in b9abaf9 exists on main (`git diff --name-status 63bcb0e b9abaf9 -- android`: 130 M, 35 D, 0 A). The 35 D files are main-only (venue presence, attribution credits, OpenDataLicencesScreen) that the older snapshot lineage lacks.
- Of the files the snapshot changed since its merge base 18f170a, only BillingCreatorDtos.kt is unchanged on main and still differs: the snapshot makes `instagram_handle`/`x_handle` non-null; main keeps them optional (5f7bb2b). BillingCreatorMappers.kt differs the same way. Main's version matches contract 0.11.0; the snapshot's matches its own backend ("required" handles), which is not on main. For F.
- Docs absent from main: docs/android/DISPLAY_SCALING.md and nine docs/android/performance/*.md (ADR_AMENDMENTS, AUDIT_REPORT, BACKEND_HANDOFF, BENCHMARKING, IMPLEMENTATION_STATUS, INDEPENDENT_REVIEW, MINSDK33_ADR_AMENDMENT, NOTHING_PHONE_3A_TESTING_GUIDE, ROADMAP). Five android/ files cite them.
- Addendum 1 defines the former "local stash" as b9abaf9's backend. `stash_dependent` in finding_evidence.json now means "the conclusion could differ if b9abaf9's backend were used". It is true only for FINDING-526 (route not checked on b9abaf9). For 528 and 2013 b9abaf9 was checked and agrees. b9abaf9's backend would change NEW-A-004 (it has the fix), which is recorded in that candidate.

## 6. Per-finding notes (non-trivial outcomes)
- **502 ALREADY RESOLVED (main)** — see §4. Residual: openUri failure is swallowed (runCatching) with no message.
- **512 PARTIALLY RESOLVED** — footprint photos load through authenticated MediaService (OwnerMediaFetcherFactory); tip photos still load the bare URL without a token (ContributionCards.kt:187/201 local=true, LocalAwarenessTipDialog.kt:199).
- **513 PARTIALLY RESOLVED** — hero and tiles now say Estimated/Typical/Demo/Live/Expired; no as-of age; predictions labelled "Typical".
- **514 PARTIALLY RESOLVED** — on-screen expiry timers and `currentLevelAt` (null valid_until is never current); destination re-evaluates on start; Quiet Nearby still has no resume revalidation. CrowdDisplayTest passed on JVM.
- **525 PARTIALLY RESOLVED** — simulated crowd labelled "Demo"; ribbon still not drawn; author-name demo marker now stripped (NEW-A-002).
- **533 PARTIALLY RESOLVED** — footprint crop path fixes orientation, size and error messages; tip upload unchanged.
- **3503 PARTIALLY RESOLVED** — onboarding copy fixed; Quiet Nearby subtitle still "real-time".
- **3500 STILL VALID (A and B)** — new tiles print `distanceMeters ?: distanceFromReferenceMeters` as a bare km; the "km from <place>" string is now unused; 68cbe70 quiet.py:216-217 still sets distance_m = distance_from_origin_m when an origin is given.
- **515 STILL VALID, aggravated** by NEW-A-001.
- **521 STILL VALID** — reconnect-only refresh added on Community Footprints and Local Awareness; no user refresh; inbox none.
- **505 STILL VALID, aggravated** by the unconditional notification prompt.
- **2015 STILL VALID** — placeholder icon; new brand gate fails live release/staging builds while placeholders exist (gate not run).
- All other STILL VALID findings: cited files byte-identical to 21b66d1 or the relevant code path unchanged; evidence per finding in finding_evidence.json.

## 7. Android evidence for findings owned by other investigations (not classified here)
- F: FINDING-508, 539, 2002, 2003, 5500, 5502, 1024, 3001 — no route or screen for community profiles, posts, referral-code entry or footprint reporting was added (Routes.kt unchanged). Creator form requires both handles (CreatorViewModels.kt:138) while the wire format keeps them optional.
- C: FINDING-2500 — Quiet Nearby now reuses credited photos already loaded and looks up at most 3 destination details concurrently (QuietNearbyViewModel.creditedPhoto, MAX_PHOTO_LOOKUPS = 3). FINDING-2506 — no contract version check was added. ContractConformanceTest (4) and ResponseDecodingTest (5) passed on JVM against the 0.11.0 pin (TEST-A-04). For Baseline B, PR #11's 14 Android files (presence consent_generation, CONTRACT_PIN 0.12.0) are not on main (NEW-A-006).
- E: FINDING-522 — manual-area Explore is now cache-first (CachedReads.stream) and device-area feeds are memoised; FINDING-523 — Quiet Nearby now shows up to 10 alternatives with a 3-concurrent photo-lookup cap, so request counts per load changed and need re-measurement; FINDING-536 — Explore still calls `hiddenGems.hiddenGems(area)` and takes the first item (ExploreViewModel.loadFeatured), now at most once per load; FINDING-527 — hero still uses `thumbnailUrl ?: url` in Explore.
- B: FINDING-1501 — see NEW-A-004.

## 8. Method
1. Read DIFFERENTIAL_SPEC.md, Addendum 1, SOURCE_RECONCILIATION.md, SOURCE_STATE.md, TASK_SPEC.md (sections 1–11, 21–23, 31.1) and the baseline MASTER_FINDINGS.json / MASTER_FEATURE_MATRIX.json.
2. Scope partition (no assignment file exists): every finding with an android-* layer plus Android/feature docs findings, minus those whose subject is community/creator/social (F), contract JSON shape (C) or performance (E). In scope: 500, 501, 502, 503, 505, 506, 507, 509, 510, 512, 513, 514, 515, 516, 517, 518, 519, 521, 525, 526, 528, 529, 530, 531, 532, 533, 534, 537, 538, 2010, 2011, 2013, 2015, 2016, 2501, 3500, 3503, 4500, 4501, 4502, 4504, 4505, 4508, 4509, 4510, 4512, 4514, 4515, 4516, 5501, 1025. Overlaps (521, 526 community; 3500 contract) are classified for their Android behaviour only.
3. For each cited path: existence at 63bcb0e and byte-identity to 21b66d1; for changed files, the diff and the current code; for backend halves, the same code on 68cbe70 (and b9abaf9 where relevant). The touch map was used as a lead only.
4. Build/test reproduction attempts in a disposable detached worktree (removed), then a plain-JVM run of three modules' existing tests from a /tmp export.
5. Public legal pages fetched read-only.

## 9. Limitations
- No Android runtime evidence; all Android conclusions are STATICALLY VERIFIED.
- Website pages were checked for availability and selected clauses only; their source is not in the repository.
- Line numbers are for 63bcb0e unless a ref is named.
- PR merge conflicts were not computed here (B/C).
- Secret scan of this directory before hand-off: see the end of this file.

## Secret scan
Pattern scan over investigations/A (AWS key, private key header, GitHub token, Google API key, Slack token, Stripe live key, `password=`/`secret=` assignments): result appended below by the scan command.

Scan run 2027-01-01 over investigations/A: 1 match, which is the pattern description on the line above (no secret value). 0 secret values.
