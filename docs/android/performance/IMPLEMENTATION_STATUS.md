# ROVA Android performance: implementation status

Status on 2026-12-31. Branch `android/initial`, HEAD `18f170a888c4627eb2f9b72a3b715b2c4f635f4f`; every change is uncommitted. This file is the current record. Older text in the audit report, roadmap and benchmarking guide that says "not implemented" or "pending" describes the state before implementation.

Supported range: **Android 13 to 17** (minSdk 33, targetSdk 36, compileSdk 37.2). Android 10 to 12 are not supported.

The implementation review approved the work in round 2 with 0 HIGH, 0 MEDIUM and 8 LOW findings (`.agents/tasks/android-perf-audit/phase2/impl-review/impl-gate.json`).

Optimized APK: `.agents/tasks/android-perf-audit/measurements/after/apk/app-demo-perf-final-r3.apk`, 89,542,870 B, SHA-256 `4CDA1749D66F30C5F1947A3460B84ED4A92C7242D98EA2471B810233893104D5`. **It has no physical-device timing, frame, memory or startup measurement.**

## 1. Roadmap items

| Item | Subject | Status |
|---|---|---|
| P0-01 | Release-like `demoPerf` variant | Done |
| P0-02 | `backup_rules.xml` lint errors | Done |
| P0-03 | R8 runtime check | Done: smoke journey, no keep rules needed |
| P0-04 | Time-to-full-display hook | Done |
| P0-05 | Test-task fix | Done |
| P0-06 | M0 "before" measurements | Done for batch 1 on the Nothing Phone (3a). No Perfetto traces |
| P0-07 | Async bundled artwork | Done |
| P0-08 | Bounded Creator stage cache | Done. The half-size trim fires on API 33 only; eviction when the UI is hidden works on every version |
| P1-01 | Shorter tab reveal | Done |
| P1-02, P1-02b, M-01 | Crowd display rule, source label, map pin expiry | Done |
| P1-03 | Cache-first feed stream and device-area memo | Done |
| P1-04 | Explore refresh lifecycle and saved content | Done |
| P1-05, M-02, M-03 | Quiet Nearby requests and refresh | Done |
| P1-06 | Quiet Nearby recomposition, ordering, touch targets | Done |
| P1-07 | Offline Maps thumbnails | Done |
| P1-08 | Lifecycle-bound GPS | Done |
| P1-09 | Postcard atlases split | Done |
| P1-10 | Saved device-area feed on cold start (optional) | Not done |
| P1-11 | Destination hero thumbnail | Done |
| P1-12 | Owner media fetcher | Done |
| P1-13 | Lazy MapLibre initialization | Done |
| P1-14 | Bounded start gate | **Blocked.** The app has no guest access policy, so a "still checking" state would need the sign-in screen or a new screen. Authentication is unchanged |
| P1-15 | MapLibre renderer A/B | Deferred (decision D8). Test steps are in the testing guide, section 9 |
| P1-16 | One bundled-asset lookup | Done |
| P2-02, P2-04, P2-07, P2-09, P2-11, P2-12 | Sticker and intro art, GeoJSON diffing, rendering polish, Compose reports, request hygiene, debug StrictMode | Done |
| P2-01, P2-03, P2-05, P2-06, P2-08, P2-10, P2-13 to P2-17, P3 | | Not done |
| D12 | Onboarding line is now "Know the crowds. Find your calm." | Done |
| minSdk 26 to 33 | `MINSDK33_ADR_AMENDMENT.md` | Done |
| Quiet Nearby pull-to-refresh and swipes | Added after the first review round, at your request | Done |

Deviations from the roadmap:

- P1-04: coordinates are rounded in the ViewModel. The "Saved" label sits on the hero card so it does not cover the header buttons. Automatic revalidation stops after any failed load.
- P1-05: a failed page load with "not found", "forbidden" or "session expired" does not keep the old page. A refresh answered by the saved copy leaves the screen unchanged and shows "Couldn't refresh".
- Quiet Nearby: a gesture-only carrier (`PullCarrier.kt`) feeds `PullToRefreshBox`, so the content does not scroll and a mostly horizontal drag never refreshes. The content under the hero now changes when the page settles (before: at the halfway point).
- P1-06: page dots are 48 dp tall and keep their spacing width.
- P1-07: previews are stored under `files/offline_maps/.previews/` as lossless WebP.

The app does not depend on the proposed Quiet Nearby photo field or short-query search changes. No file under `backend/` or `contracts/` was changed by this run.

## 2. Test and build results

From `phase2/impl-review/verification.round3.md` (the final tree), with round 2 for lint. Per-batch records are in `phase2/features/task-android-perf-impl/features/FEAT-001.json` to `FEAT-006.json`.

| Check | Result |
|---|---|
| Unit tests, `testDebugUnitTest :app:testDemoDebugUnitTest` (includes the pre-existing tests) | 903 tests, 0 failures, 0 errors, 8 skipped. Baseline before the work: 761 |
| `:app:assembleDemoDebug` (debug build) | BUILD SUCCESSFUL |
| `:app:assembleDemoPerf` (release-like demo build) | BUILD SUCCESSFUL |
| `scripts/verify-no-demo.ps1` | PASS |
| `:app:assembleLiveRelease` | Fails on A-BRAND-01, as required |
| `:feature:quietnearby:lintDebug` | 0 errors, 2 `UseKtx` warnings |
| `lintDemoPerf` and `lintDebug` on 17 library modules (round 2) | 0 NewApi, InlinedApi or ObsoleteSdkInt. Fails on two errors that predate the work |
| Roborazzi (`:core:designsystem`, `:core:brand`) | Fails on 36 goldens that already failed before the work. The actual images match those recorded after batch 1 |

Refresh lifecycle tests (C2), all in the passing run:

| Case | `ExploreViewModelTest` | `QuietNearbyViewModelTest` |
|---|---|---|
| Success | `successful pull keeps content and the indicator until the result` | `indicator stays until the refreshed content is published` |
| Failure | `failed pull clears the indicator for every failure shape`, `failed manual refresh of saved content keeps it` | `a slow failing refresh keeps the indicator until the failure`, `refresh failures keep content unless it is gone or offline` |
| Cancelled | `an area change cancels a pull and a superseded load does not clear a newer indicator` | `a cancelled refresh clears the indicator and never clears a newer one` |
| Concurrent | `concurrent pulls and a reconnect send one request`, `pull during an automatic revalidation replaces it` | `concurrent refresh requests send one set of requests`, `refresh during pagination finishes with one consistent set of pages` |

`ExploreContentTest.refreshIndicatorSurvivesRecomposition` covers recomposition, and `QuietNearbyPullTest` covers the Quiet Nearby gesture.

## 3. Measured results

Raw data paths are under `.agents/tasks/android-perf-audit/`. Three kinds of number are kept apart: debug build, release-like baseline (batch 1, build configuration only) and code optimizations (later builds against that baseline).

### 3.1 Debug build against release-like baseline (a build-configuration effect, not an optimization)

Nothing Phone (3a), Android 16, adaptive 120 Hz, charging, thermal status 1, demo backend over `adb reverse`, one run set each. Raw: `phase2/measurements/M0-device/`.

| Metric | `demoDebug` (debuggable) | `demoPerf` batch 1 (speed-profile) |
|---|---|---|
| Cold start median, n=10 | 1516.5 ms | 268 ms |
| Warm start median, n=10 | 79.5 ms | 51.5 ms |
| 20 tab switches: janky frames, p99 | 3.94 %, 69 ms | 1.87 %, 42 ms |
| TOTAL PSS after the tab scenario | 285,037 KB | 261,908 KB |

Also on `demoPerf` batch 1: 6 requests in 15 s after opening Quiet Nearby with a warm cache. No "after" count was taken on a device.

### 3.2 Code optimizations: batch 2 against the release-like baseline

realme RMX3782, Android 15, peak refresh 90 Hz, thermal status 0, speed-profile, one run set each. Raw: `phase2/measurements/realme/`. These builds are minSdk 26.

| Metric | batch 1 (baseline) | batch 2 |
|---|---|---|
| Cold start median, n=10 | 477 ms | 484 ms |
| Warm start median, n=10 | 76 ms | 77 ms |
| 20 tab switches: janky frames, p99 | 4.75 %, 121 ms | 3.73 %, 46 ms |
| TOTAL PSS / graphics | 245,721 / 97,436 KB | 141,292 / 45,056 KB |

Startup did not change. The frame difference comes from one sample per build and is not significant. The memory drop is also one sample per build, and swap differed (10.7 MB against 0.5 MB), so repeat it before quoting it. Do not compare realme numbers with Nothing Phone numbers.

### 3.3 Quiet Nearby swipes on an emulator

`Medium_Phone_API_36.0`, `final-r2` against `final-r3`, two alternating rounds of three runs. Raw: `phase2/measurements/review-r3/`.

| Metric | r2 (before) | r3 (after) |
|---|---|---|
| p50 | 53 to 65 ms | 57 ms |
| p90 | 69 to 81 ms | 69 to 73 ms |
| Janky | 70.7 to 83.0 % | 70.3 to 75.6 % |

The ranges overlap, so **no gain is shown**. An emulator does not represent a phone.

### 3.4 APK sizes

| Build | Size |
|---|---|
| `demoPerf` batch 1 (minSdk 26) | 88,026,588 B |
| `demoPerf` batch 2 (minSdk 26) | 86,467,626 B |
| `demoPerf` final r3 (minSdk 33) | 89,542,870 B |

The final build stores dex uncompressed because of minSdk 33, so its size is not comparable with batches 1 and 2.

Batches 3 to 6 and the review fixes have test and functional evidence only.

## 4. Remaining risks and open items

| Risk or gap | Effect |
|---|---|
| No device measurement of the final APK | Smoothness, startup and memory of the finished work are unknown. Your Nothing Phone (3a) run is pending |
| Runtime coverage by Android version | Android 16: emulator run of the final APK. Android 13: emulator, signed-out paths only, on the intermediate minSdk 33 APK. Android 15: the realme ran batches 1 and 2 only. Android 14 and 17: not run |
| P1-14 blocked (NET-08) | Cold start still waits for session restore. Options: keep today's behaviour, add a "Checking your sign-in" screen after 3 s, or add a guest Explore mode. Needs your decision |
| Expired saved Quiet Nearby feed is not shown first (IR1-10, kept by your choice) | Quiet Nearby waits for the network; a failure with no servable copy shows the error state |
| IR2-01 | The Quiet Nearby hero pager disappears if a refresh leaves fewer pages than the selected one. Fix before a device pass |
| IR2-07 | A reconnect during the first Quiet Nearby load restarts it and repeats one set of reads, without checking `Retry-After` |
| IR2-08 | Photo availability still chooses the Quiet Nearby hero and carousel places. It predates this work; decide whether D5 covers it |
| IR2-02 | Your decisions on IR1-09 and IR1-10 are recorded in summaries only, not verbatim under `phase2/` |
| R8 | Checked by smoke journeys only. Plus purchase and download cancel were not in the first journey |
| Roborazzi and lint | 36 goldens and two lint errors (`PropertyEscape` in `local.properties`, `NonObservableLocale` in `DestinationScreen.kt`) still fail, as before the work |
| `DataSync.start()` is not called from `RovaApplication` | The start sync and cache `prune()` run only once the wishlist is first observed |
| Onboarding page 1 wordmark renders as a solid block | Cosmetic; seen on the emulator, on a line this work did not change |
| Destination and Crowd maps show "Map unavailable" in demo builds | `MAP_STYLE_URL` is empty, so map pin expiry cannot be checked on the demo APK |
| `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md` is absent | Freshness follows contract 0.4.0 and your C1 decisions |
| Not run | Perfetto, Macrobenchmark, Layout Inspector counts, Accessibility Scanner, StrictMode output on a device |
| `rova_postcards.png`, `rova_river.png` | Untouched (D6). `demoDebug` still packages them; `demoPerf` drops them through resource shrinking |

## 5. Testing on the Nothing Phone (3a)

`NOTHING_PHONE_3A_TESTING_GUIDE.md` sections 0 (install and check), 9 (MapLibre comparison) and 10 (baseline against final).

## 6. Modified files and rollback

State against the pre-run snapshot, from `diff-against-snapshot.ps1`: 105 `android/` files changed by this run, 125 still `UNCHANGED`, none `REVERTED-TO-HEAD` or `DELETED-SINCE-SNAPSHOT`. `backend/` and `contracts/` match the snapshot.

| State | Meaning | Count | How to restore one file to its pre-run content |
|---|---|---|---|
| M | `MODIFIED-SINCE-SNAPSHOT`: your uncommitted change, edited further | 30 | Copy `snapshot/files/<path>` over the file |
| E | `NEW-SINCE-SNAPSHOT`: clean before the run, edited by it | 47 | Copy `rollback/<item>/before/<path>` over the file, using the **last** item listed for it |
| C | `NEW-SINCE-SNAPSHOT`: created by the run | 28 | Delete the file |

Run from the repo root. `$path` is `android/` plus the path in the table.

```powershell
$run  = ".agents\tasks\android-perf-audit"
$path = "android/..."          # one row of the table
$item = "..."                  # state E only: the last rollback item in the row
# First check: the current hash must equal sha256_after in the FIRST item listed for the file.
(Get-FileHash -LiteralPath $path).Hash
Select-String -Path "$run\rollback\*\manifest.tsv" -Pattern ($path.Split('/')[-1])
# M
Copy-Item -LiteralPath "$run\snapshot\files\$path" -Destination $path -Force
# E
Copy-Item -LiteralPath "$run\rollback\$item\before\$path" -Destination $path -Force
# C
Remove-Item -LiteralPath $path
```

If the hash differs, something changed the file after this run: reconcile first. Do not use `git checkout`, `reset`, `restore`, `stash` or `clean`, because the tree holds uncommitted work that predates this run. Files depend on each other, so restoring a single file can break the build; rebuild with `./scripts/gw.ps1 :app:assembleDemoDebug` afterwards. `snapshot/README.md` has the procedure for restoring all 155 pre-existing files.

To undo a whole work item, follow `ROADMAP.md` section 1.4, newest first: `R3-gesture`, `R2-review`; then FEAT-006 (`D12`, `P1-07`, `P1-08`, `P1-13`, `P2-02-07`, `P2-04`, `P2-11`, `P2-12`); `P1-06`, `P1-05`, `P1-02b`; `P1-04`; `M-01`, `P1-03`, `P1-02`; `MINSDK33`; `P0-07`, `P0-08`, `P1-01`, `P1-09`, `P1-11`, `P1-12`, `P1-16`; `P0-05`, `P0-01`, `P0-02`, `P0-04`, `P2-09`.

Documentation: the files in `docs/android/performance/` were all created by this run. `N1-docs`, `FEAT-003-docs` and `N2-docs` hold earlier copies of some of them.

| File (under `android/`) | State | Rollback items, newest first |
|---|---|---|
| `feature/quietnearby/src/main/res/drawable-nodpi/postcard_0.webp` to `postcard_9.webp` (10 files) | C | P1-09 |
| `app/build.gradle.kts` | M | MINSDK33, P0-01 |
| `app/src/debug/AndroidManifest.xml` | C | P2-12 |
| `app/src/debug/kotlin/com/rova/app/DebugStrictMode.kt` | C | P2-12 |
| `app/src/main/kotlin/com/rova/app/di/AppConfigModule.kt` | E | P0-01 |
| `app/src/main/kotlin/com/rova/app/di/OwnerMediaModule.kt` | C | P1-12 |
| `app/src/main/kotlin/com/rova/app/RovaApplication.kt` | E | P1-13, P1-12 |
| `app/src/main/kotlin/com/rova/app/ui/RovaAppShell.kt` | M | P2-02-07, MINSDK33 |
| `app/src/main/res/xml/backup_rules.xml` | E | P0-02 |
| `app/src/test/kotlin/com/rova/app/di/AppConfigModuleTest.kt` | C | P0-01 |
| `app/src/test/kotlin/com/rova/app/di/OwnerMediaModuleTest.kt` | C | P1-12 |
| `build-logic/convention/src/main/kotlin/AndroidComposeConventionPlugin.kt` | E | P2-09 |
| `build-logic/convention/src/main/kotlin/com/rova/buildlogic/RovaBuild.kt` | E | MINSDK33, P0-05, P0-01 |
| `core/brand/build.gradle.kts` | E | P0-01 |
| `core/common/src/main/kotlin/com/rova/core/common/config/AppConfig.kt` | E | P0-01 |
| `core/data/src/main/kotlin/com/rova/core/data/account/AccountRepositories.kt` | E | P1-03 |
| `core/data/src/main/kotlin/com/rova/core/data/cache/CachedReads.kt` | E | P1-03 |
| `core/data/src/main/kotlin/com/rova/core/data/cleanup/DataCleanup.kt` | E | P1-03 |
| `core/data/src/main/kotlin/com/rova/core/data/discovery/DeviceAreaMemo.kt` | C | P1-03 |
| `core/data/src/main/kotlin/com/rova/core/data/discovery/DiscoveryRepositories.kt` | E | P1-03 |
| `core/data/src/main/kotlin/com/rova/core/data/repository/Repositories.kt` | E | P1-03 |
| `core/data/src/main/kotlin/com/rova/core/data/sync/SyncScheduling.kt` | E | P2-11 |
| `core/data/src/test/kotlin/com/rova/core/data/account/AccountRepositoriesTest.kt` | E | P1-03 |
| `core/data/src/test/kotlin/com/rova/core/data/cache/CachedReadsStreamTest.kt` | C | P1-03 |
| `core/data/src/test/kotlin/com/rova/core/data/cleanup/DataCleanupAndSyncTest.kt` | E | P2-11, P1-03 |
| `core/data/src/test/kotlin/com/rova/core/data/discovery/DiscoveryRepositoriesTest.kt` | E | P1-03 |
| `core/data/src/test/kotlin/com/rova/core/data/testing/DataTestHarness.kt` | E | P2-11, P1-03 |
| `core/designsystem/build.gradle.kts` | E | P0-07 |
| `core/designsystem/src/main/kotlin/com/rova/core/designsystem/component/Artwork.kt` | M | P2-02-07, P0-07 |
| `core/designsystem/src/main/kotlin/com/rova/core/designsystem/component/Surfaces.kt` | E | P2-02-07 |
| `core/entitlements/src/main/kotlin/com/rova/core/entitlements/DefaultPlusGate.kt` | E | P2-11 |
| `core/entitlements/src/test/kotlin/com/rova/core/entitlements/ForegroundRefreshTest.kt` | C | P2-11 |
| `core/location/src/main/kotlin/com/rova/core/location/device/PlatformLocationFixSource.kt` | E | MINSDK33 |
| `core/maps/build.gradle.kts` | E | P1-07 |
| `core/maps/src/main/kotlin/com/rova/core/maps/offline/DownloadNotifications.kt` | E | MINSDK33 |
| `core/maps/src/main/kotlin/com/rova/core/maps/offline/PackageFiles.kt` | E | P1-07 |
| `core/maps/src/main/kotlin/com/rova/core/maps/ui/MapLibreMapHost.kt` | E | P2-04 |
| `core/maps/src/main/kotlin/com/rova/core/maps/ui/MapPreviewSnapshots.kt` | C | R2-review, P1-07 |
| `core/maps/src/test/kotlin/com/rova/core/maps/offline/OfflineRegionManagerTest.kt` | E | P1-07 |
| `core/model/src/main/kotlin/com/rova/core/model/Crowd.kt` | E | P1-02 |
| `core/model/src/test/kotlin/com/rova/core/model/CrowdDisplayTest.kt` | C | P1-02 |
| `core/network/src/main/kotlin/com/rova/core/network/ApiBaseUrl.kt` | E | P0-01 |
| `core/network/src/test/kotlin/com/rova/core/network/call/BaseUrlAndPaginationTest.kt` | E | P0-01 |
| `core/ui/src/main/kotlin/com/rova/core/ui/ContributionCards.kt` | M | P1-12 |
| `core/ui/src/main/kotlin/com/rova/core/ui/ContributionMedia.kt` | M | P1-12 |
| `core/ui/src/main/kotlin/com/rova/core/ui/DestinationImage.kt` | E | P1-16 |
| `core/ui/src/main/kotlin/com/rova/core/ui/RovaSearchPill.kt` | M | P2-02-07 |
| `core/ui/src/main/kotlin/com/rova/core/ui/Stickers.kt` | M | P2-02-07 |
| `core/ui/src/main/kotlin/com/rova/core/ui/TabReveal.kt` | M | R2-review, P1-01 |
| `core/ui/src/test/kotlin/com/rova/core/ui/DestinationImageTest.kt` | C | P1-16 |
| `core/ui/src/test/kotlin/com/rova/core/ui/OwnerMediaKeyerTest.kt` | C | P1-12 |
| `core/ui/src/test/kotlin/com/rova/core/ui/TabRevealTimingTest.kt` | C | P1-01 |
| `feature/auth/src/main/kotlin/com/rova/feature/auth/SignInScreen.kt` | M | P0-07 |
| `feature/creator/src/main/kotlin/com/rova/feature/creator/art/Stage.kt` | M | R2-review, P0-08 |
| `feature/creator/src/main/kotlin/com/rova/feature/creator/art/StageMotion.kt` | M | R2-review |
| `feature/creator/src/main/kotlin/com/rova/feature/creator/CreatorApplication.kt` | M | P2-02-07 |
| `feature/creator/src/main/kotlin/com/rova/feature/creator/CreatorFeatureEntry.kt` | M | P2-02-07 |
| `feature/creator/src/main/kotlin/com/rova/feature/creator/CreatorScreens.kt` | M | P2-02-07 |
| `feature/creator/src/test/kotlin/com/rova/feature/creator/CreatorScreensTest.kt` | M | P2-02-07 |
| `feature/destination/src/main/kotlin/com/rova/feature/destination/DestinationScreen.kt` | E | P1-02 |
| `feature/destination/src/main/kotlin/com/rova/feature/destination/DestinationViewModel.kt` | E | P1-02 |
| `feature/destination/src/main/kotlin/com/rova/feature/destination/DestinationVisuals.kt` | E | P1-11 |
| `feature/destination/src/main/kotlin/com/rova/feature/destination/MapDiscoveryScreen.kt` | E | P2-11, M-01 |
| `feature/destination/src/test/kotlin/com/rova/feature/destination/DestinationViewModelTest.kt` | E | P1-02 |
| `feature/destination/src/test/kotlin/com/rova/feature/destination/MapDiscoveryPinsTest.kt` | C | P2-11, M-01 |
| `feature/explore/build.gradle.kts` | E | P0-04 |
| `feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt` | M | P1-04, P0-04 |
| `feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreViewModel.kt` | E | P2-11, P1-04 |
| `feature/explore/src/main/res/values/strings.xml` | M | P1-04 |
| `feature/explore/src/test/kotlin/com/rova/feature/explore/ExploreContentTest.kt` | M | P1-04 |
| `feature/explore/src/test/kotlin/com/rova/feature/explore/ExploreViewModelTest.kt` | E | P2-11, P1-04 |
| `feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt` | M | P1-12 |
| `feature/notifications/src/main/kotlin/com/rova/feature/notifications/NotificationPermission.kt` | E | MINSDK33 |
| `feature/offlinemaps/src/main/kotlin/com/rova/feature/offlinemaps/OfflineMapsScreens.kt` | M | P1-07 |
| `feature/offlinemaps/src/main/kotlin/com/rova/feature/offlinemaps/OfflineMapsViewModels.kt` | E | P1-08 |
| `feature/offlinemaps/src/main/kotlin/com/rova/feature/offlinemaps/OfflineViewer.kt` | M | P1-08 |
| `feature/offlinemaps/src/test/kotlin/com/rova/feature/offlinemaps/OfflineMapsViewModelsTest.kt` | E | P1-08 |
| `feature/onboarding/src/main/kotlin/com/rova/feature/onboarding/IntroScreen.kt` | M | P2-02-07 |
| `feature/onboarding/src/main/res/values/strings.xml` | E | D12 |
| `feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/CrowdInsightsViewModel.kt` | E | P2-11 |
| `feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/CrowdViews.kt` | M | P1-02b |
| `feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/PhotoWindows.kt` | M | R3-gesture |
| `feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/Postcard.kt` | M | P1-09 |
| `feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/PullCarrier.kt` | C | R3-gesture |
| `feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyScreen.kt` | M | R3-gesture, P1-06, P1-05 |
| `feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt` | M | R2-review, P1-05 |
| `feature/quietnearby/src/main/res/values/strings.xml` | M | P1-05 |
| `feature/quietnearby/src/test/kotlin/com/rova/feature/quietnearby/CrowdInsightsViewModelTest.kt` | E | P2-11 |
| `feature/quietnearby/src/test/kotlin/com/rova/feature/quietnearby/CrowdSourceLabelTest.kt` | C | P1-02b |
| `feature/quietnearby/src/test/kotlin/com/rova/feature/quietnearby/Fakes.kt` | E | R2-review, P1-05 |
| `feature/quietnearby/src/test/kotlin/com/rova/feature/quietnearby/QuietNearbyPagerTest.kt` | C | R3-gesture, R2-review, P1-06 |
| `feature/quietnearby/src/test/kotlin/com/rova/feature/quietnearby/QuietNearbyPullTest.kt` | C | R3-gesture |
| `feature/quietnearby/src/test/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModelTest.kt` | E | R2-review, P1-05 |
| `feature/setup/src/main/kotlin/com/rova/feature/setup/SetupPermissionsScreen.kt` | M | MINSDK33 |
| `feature/setup/src/main/kotlin/com/rova/feature/setup/SetupThemeScreen.kt` | M | P0-07 |
| `scripts/verify-no-demo.ps1` | E | P0-01 |
