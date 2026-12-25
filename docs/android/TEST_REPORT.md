# Android test report

Owner: Kiro Local. This report records only tests that were actually run, with the date, command and result. Planned tests are not listed as passed.

Legend: **PASS**, **FAIL**, **NOT RUN** (with reason).

## 2026-12-17: Task 1 and 2 scaffold

| Command | Scope | Result |
|---|---|---|
| `./scripts/gw.ps1 assembleDebug` | Compiles all 36 modules (app, 15 core, 20 feature) and packages the debug APK | PASS (cold build about 7 min) |
| `./scripts/gw.ps1 :core:navigation:testDebugUnitTest` | `DeepLinksTest`: allowlisted links are accepted, and malformed or foreign links are rejected | PASS |
| `./scripts/gw.ps1 verifyExcludedFeatures` | Targeted excluded-feature and brand spelling check | PASS (`OK: no excluded features or brand misspellings found.`) |
| `./scripts/gw.ps1 help` with a temporary `:feature:support â†’ :feature:wishlist` dependency | Architecture rule | PASS. The build failed as expected with "Module graph rule violated", and the change was reverted. |

## 2026-12-17: Canonical contract pin and demo/live flavours

| Command | Scope | Result |
|---|---|---|
| `Get-FileHash contracts/openapi.yaml` versus `contracts/openapi.sha256` | Canonical contract 0.2.0 integrity | PASS (`dbd8af62â€¦f640` matches) |
| `./scripts/gw.ps1 :app:assembleDemoDebug` | Demo flavour builds with the `:core:demo` module | PASS |
| `./scripts/gw.ps1 :app:assembleDemoDebug :app:assembleLiveDebug` (single invocation) | Both variants | FAIL (D8 `OutOfMemoryError` at `-Xmx2560m`). Fixed by building one variant per run and raising the heap to 3 GB. |
| `./scripts/gw.ps1 :app:assembleLiveDebug verifyExcludedFeatures` | Live flavour plus targeted exclusion check against the canonical contract paths | PASS |
| `./scripts/verify-no-demo.ps1` | No demo variants for staging/release. `:core:demo` absent from liveDebug, liveStaging and liveRelease classpaths. `app-live-debug.apk` scanned. | PASS |

## 2026-12-17: Lane C-contract (typed client for canonical contract 0.2.0)

Branch `android/lane-c-contract`, worktree `C:\Users\chuda\rova-lanes\lane-c-contract`. Every command was run from `android/`. Only `:core:model`, `:core:data` and `:core:network` tasks were built (RAM limit; no app or whole-project build).

| Command | Scope | Result |
|---|---|---|
| `./scripts/gw.ps1 :core:network:verifyContractPin :core:network:compileDebugKotlin` | Pin check plus first compile of the rewritten client | Pin **PASS** (`Contract pin OK.`, sha256 `dbd8af62â€¦f640`, version 0.2.0). Compile **FAIL**: KSP could not resolve `AuthService`, because `/api/v1/**` inside the `Services.kt` header comment opened a nested Kotlin comment. Fixed |
| `./scripts/gw.ps1 :core:network:compileDebugKotlin` | Recompile | **FAIL**: smart cast in `EngagementMappers.kt`. Fixed, then **PASS** |
| `./scripts/gw.ps1 :core:network:testDebugUnitTest` | All `:core:network` JVM tests (see the list below) | **PASS**: 48 tests, 0 failures |
| Same test task with 4 deliberate mismatches (a renamed DTO property, a nullability change, a wrong enum value, a removed Retrofit method), then `--tests "*ContractConformanceTest"` | Conformance test sensitivity | **FAIL as expected**. It reported exactly the 4 problems, including `GET /api/v1/entitlements/keys (getEntitlementKeys)` as missing. The files were restored from copies |
| `./scripts/gw.ps1 :core:network:verifyContractPin` with the pinned sha256 temporarily changed to `00000000â€¦` | Pin check fails on a hash mismatch | **FAIL as expected** (`Pinned sha256 '00000000â€¦' does not match computed 'dbd8af62â€¦'`). `CONTRACT_PIN` restored, `git status` clean for it |
| `./scripts/gw.ps1 :core:data:compileDebugKotlin :core:network:testDebugUnitTest` | Repository interfaces compile; tests | **PASS** |
| `./scripts/gw.ps1 :core:model:compileDebugKotlin :core:data:compileDebugKotlin :core:network:verifyContractPin :core:network:testDebugUnitTest` | Final targeted build | **PASS** |
| `./scripts/gw.ps1 :core:network:testDebugUnitTest --rerun` | Final forced test run | **PASS**: 48 tests, 0 failures, 0 skipped |

`:core:network` test classes (48 tests):

| Class | Tests | Covers |
|---|---|---|
| `contract.ContractConformanceTest` | 4 | Pinned YAML is 0.2.0. Every Retrofit method's verb, path, path/query/header parameters, operationId, `@Idempotent` and client choice exist in the contract. All 65 app-facing operations have a method. Every request/response DTO and every reachable schema (including error bodies) match on property names, required vs default, nullability, types, `$ref`s and enum values |
| `contract.ResponseDecodingTest` | 5 | Contract examples (0.2.0 has none: "decoded 0 response example(s)"). FULL and MINIMAL generated instances of all 54 JSON responses decode (108) and map through the production mappers; the one MINIMAL manifest without a `tiles` asset is refused explicitly. Request DTO round trips. Unknown enum values. Unknown properties |
| `call.ErrorMappingTest` | 8 | Every code in the API_ROUTES.md error catalogue â†’ `RovaError`: 62 status/code pairs, including 429 and four sample `<dependency>_not_configured` codes; `Retry-After`; `field_errors`; FastAPI `detail`; request-id header fallback and client `X-Request-ID`; offline; undecodable body |
| `auth.AuthRefreshTest` | 6 | 401 â†’ refresh â†’ retry; 8 concurrent 401s â†’ exactly 1 refresh; failed refresh â†’ revoked; `session_revoked` â†’ no refresh; rejected retry â†’ revoked; signed-out 401 not retried |
| `http.HeadersAndEnvironmentTest` | 8 | Idempotency-Key and X-Request-ID stable across the auth retry; explicit key kept; distinct keys per call; no key on non-idempotent operations; User-Agent; environment interceptor sees `Authorization`, Idempotency-Key, X-Request-ID and User-Agent and is the last interceptor; DEMO-style 401 refreshed; base client carries no bearer token |
| `call.BaseUrlAndPaginationTest` | 6 | No base URL â†’ `NotConfigured("api")` with 0 requests; host-root and DEMO URL rules; contract paths and enum path/query values; cursor pagination, opaque cursors, freshness, repeated cursor, failure stop |
| `mapper.MapperSemanticsTest` | 8 | Missing crowd â†’ unavailable, never low; no invented percentages; visitors only for observed; requested-but-missing conditions; unverified alternatives; tier-only entitlements and redacted proof; wishlist tombstones; PATCH omission and explicit nulls; location rounding and `bbox` order |
| `http.RedactingLoggerAndEnumTest` | 3 | The debug log never contains tokens, coordinates or emails; signed download tokens are redacted; unknown enum values decode to `UNKNOWN` and are never sent |

Not run in this lane: app-level Hilt graph validation (`AuthTokenSource` is bound by `:core:session`, Task 11), whole-project and app builds (instruction: RAM), and any call to a real backend (A-API-02).

## 2026-12-17: Lane B, design system and brand (Tasks 5 and 6)

Branch `android/lane-b-design`. All commands run from `android/` with `./scripts/gw.ps1` (lane mode). Only `:core:designsystem` and `:core:brand` tasks were run; no app or whole-project build. JVM tests run on Robolectric (SDK 36); nothing was run on a device or emulator.

| Command | Scope | Result |
|---|---|---|
| `:core:designsystem:testDebugUnitTest` | First run on the interrupted WIP commit `7332fe4` | FAIL: 73 tests, 1 failed (`ReducedMotionTest.progressDotsJumpToTheEndStateUnderReducedMotion`: expected 24.0, was 8.0). The test changed state without publishing the snapshot; fixed with `Snapshot.sendApplyNotifications()` |
| `:core:designsystem:testDebugUnitTest :core:brand:testDebugUnitTest --continue` | Both modules after the Task 6 code | FAIL: designsystem 78 tests, 1 failed (`progressDotsAnimateWithoutReducedMotion`: width still 8.0 after 3 frames because the tween had not started). Fixed by sampling after 6 frames. Brand: 31 tests, 0 failed |
| `:core:designsystem:recordRoborazziDebug :core:brand:recordRoborazziDebug --continue` | Record goldens; runs all tests | PASS: 32 + 4 goldens recorded. Review found two 200% font issues (navigation item pill clipping a two-line label, section header breaking "Favourites" mid-word); fixed in `Navigation.kt` and `RovaSectionHeader` |
| `:core:designsystem:recordRoborazziDebug` | Re-record after the fixes | PASS (32 goldens re-recorded) |
| `:core:designsystem:verifyRoborazziDebug :core:brand:verifyRoborazziDebug --continue` | Golden comparison plus all unit tests | PASS: designsystem 78/78, brand 31/31. Roborazzi summaries: 32 unchanged, 4 unchanged |
| `:core:brand:preReleaseBuild` | Release gate (ADR-A104) | FAIL, as intended: `verifyBrandAssets` lists four violations (`approved=false`, placeholder marker in `RovaBrandPaths.kt`, `app/src/main/res/drawable/ic_launcher_placeholder_foreground.xml` present, `ic_launcher.xml` references it), names A-BRAND-01, states that debug builds are not affected and gives the fix |
| `:core:brand:assembleDebug` | Debug build unaffected by the gate | PASS. `verifyBrandAssets` does not appear in the log |
| `:core:brand:compileReleaseKotlin -m` | Dry run of the release compile graph | PASS: `verifyBrandAssets` â†’ `preReleaseBuild` â†’ `compileReleaseKotlin` |
| `:core:designsystem:verifyRoborazziDebug` | After adding one more test (semantic colours identical in Beach and Mountain) | PASS: 79/79; Roborazzi 32 unchanged |

Coverage of the final runs:

- `ContrastTest` (9): WCAG ratios for all four palettes, approved Beach values unchanged, Burnt Terracotta routed to #A9433E for body text, scrim, semantic colours.
- `TokenParserTest` (10) and `TokenSourceTest` (2): the shipped token file parses without warnings and equals the fallback; Beach light cannot be overridden; missing roles, bad colours, low contrast, bad schema and unapproved "APPROVED" entries fall back; the real asset loads through the asset manager.
- `ReducedMotionTest` (8): animator scale 0 means reduced motion; `RovaTheme` default; `RovaMotion.spec()` snaps; progress dots jump under reduced motion and animate otherwise; skeleton pulse static under reduced motion and moving otherwise.
- `ComponentBehaviourTest` (18): unread state announced, 48 dp targets, filter chip and navigation selection semantics, choice card radio role, segmented control stacking at 200%, points badge descriptions, decorations hidden, avatar label and initials, skeleton "Loading", organic card growth at 200% and click semantics, demo ribbon, semantic colours identical across themes.
- `ComponentScreenshotTest` (32 goldens) and `BrandScreenshotTest` (4 goldens).
- `BrandGeometryTest` (5): viewport and aspect ratio kept by `toImageVector()`, never mirrored, invalid masters rejected, marker file agrees with `RovaBrandPaths`.
- `BrandComponentTest` (8): native aspect ratio, placeholder boxes, clear space, compact fallbacks, decorative by default, "ROVA" / "ROVA Plus" labels.
- `BrandColorsTest` (5): Beach terracotta/espresso, Mountain primary/text, reversed on dark and photos, brand colour contrast.
- `BrandAssetRulesTest` (9): release-check logic, including the repository as committed failing the check.

## 2026-12-17: Lane D (Tasks 9 and 10: location, maps core, offline packages)

Run from `C:\Users\chuda\rova-lanes\lane-d-maps\android` (branch `android/lane-d-maps`), Windows PowerShell 5.1, lane mode (`scripts/gw.ps1` caps the daemon heap). Only `:core:location` and `:core:maps` tasks were run.

| Command | Scope | Result |
|---|---|---|
| `./scripts/gw.ps1 :core:location:testDebugUnitTest` | `LocationPermissionStateMachineTest` (10): NotAsked, precise vs approximate, Denied with rationale, dismissed first dialog, permanent denial persisted across restart, grant from Settings, revocation (refresh and restart), denial after revocation, system grant wins, result helpers. `DeviceLocationProviderTest` (11): fused first, platform fallback when Play services are missing, fail or have no fix, bounded timeout (virtual time), shared timeout across fallback, permission/services checks, approximate request, revocation â†’ PermissionMissing, update-stream fallback and revocation, redacted `toString` | PASS (21 tests) |
| `./scripts/gw.ps1 :core:maps:compileDebugKotlin` | Main sources against MapLibre 13.8.0, Room 2.8.5 (KSP), WorkManager 2.12.0, OkHttp 5.5.1 | PASS |
| `./scripts/gw.ps1 :core:maps:testDebugUnitTest` (first run) | All maps host tests | FAIL (2 of 69): the template's documentation metadata kept `{{â€¦}}` text, and a Windows path was compared inside JSON. Fixed (metadata note stripped; test compares the parsed URL) |
| `./scripts/gw.ps1 :core:maps:testDebugUnitTest :core:maps:compileDebugAndroidTestKotlin` | Host tests after the fix; instrumented test compilation | PASS |
| `./scripts/gw.ps1 :core:location:testDebugUnitTest :core:maps:testDebugUnitTest :core:maps:compileDebugAndroidTestKotlin` | Both modules | PASS: `:core:location` 21 tests, `:core:maps` 70 tests, 0 failed, 0 skipped. Log `%TEMP%\rova-gradle-20261217-213313-981.log` |
| `./scripts/gw.ps1 :core:location:testDebugUnitTest` (final) | After giving the fused provider 60 % of the timeout, so a hanging fused request still leaves time for the platform GPS; new test `a hanging fused request still leaves time for the platform GPS` | PASS: 22 tests, 0 failed |

`:core:maps` host tests (Robolectric SDK 36, MockWebServer, in-memory Room):

| Suite | Tests | Covers |
|---|---|---|
| `PackageDownloaderTest` | 15 | Atomic install with real-byte progress; Range resume from a partial file (`Range: bytes=150000-`); interrupted transfer resumed in the same run; server ignoring Range restarts at zero; checksum mismatch â†’ FAILED, partial deleted, nothing installed; low storage fails before any request; ENOSPC detection; expired URL (403) â†’ manifest refresh â†’ resume at the same offset; pre-expired URL refreshed before the request; no manifest source â†’ `manifest_refresh_unavailable`; new version mid-download â†’ `manifest_changed`; 503 retryable with partial bytes kept; pause mid-transfer keeps partial bytes; update replaces the old version only after install; environment interceptor sees the download request and is last |
| `OfflineRegionManagerTest` | 13 | Duplicate requests â†’ one job; installed version AlreadyPresent; storage pre-check; traversal in manifest rejected; cancel cleanup; cancelling an update keeps the installed version; pause/resume; retry; delete; recovery after process death re-enqueues and sweeps orphans; UPDATE_AVAILABLE; one entry per region; installed package attribution/bounds |
| `OfflineDownloadWorkerTest` | 3 | Worker installs and returns success; 503 â†’ `Result.retry()` then failure after the last attempt; WorkManager unique work (KEEP), network constraint, cancel |
| `OfflinePackageDaoTest` | 7 | Round trip, unique (region, version), conditional transitions, markInstalled, URL refresh by checksum, cascade delete, Flow emissions |
| `ManifestMappingTest` | 7 | Contract 0.2.0 `PackageManifest` mapping, install paths, unknown roles ignored, path traversal, validation rules, terrain manifest fields, and the manifests generated by `devtools/maps/manifest.ps1` (ran against the local data) |
| `MapStyleResolverTest` | 4 | LIVE without style â†’ NotConfigured (no dev fallback); configured URLs; missing offline package â†’ Unavailable; installed package â†’ local-only style |
| `OfflineStyleWriterTest` | 4 | Template â†’ `pmtiles://file://`, bundled glyphs/sprite, no `http(s)` URLs; no glyphs â†’ text layers removed; remote sources dropped; HTML attribution â†’ text |
| `MapGeoJsonTest` | 5 | Distinct shape per crowd level (unknown = ring), pin properties, heat cells skip unusable data, outline wrapping, accuracy radius |
| `MapsHttpTest` | 2 | Environment interceptors are last and see the final request; a demo-style interceptor answers without network |
| `RovaMapLayoutTest` (Compose, fake host) | 10 | Clip changes do not recreate the map host; online â†” offline reuses one host; content updates; pin taps; location dot only with permission; not-configured state creates no map; offline and online attribution visible; style error shown without remount |

Other checks run:

| Check | Result |
|---|---|
| `devtools/maps/manifest.ps1` | PASS: contract-shaped responses for South Goa (4,825,884 bytes) and Tirthan Valley |
| `devtools/maps/serve.ps1 -Port 8093 -UrlTtlSeconds 5` (Python server) + `curl.exe` | PASS: manifest 200; `Range: bytes=100-199` â†’ 206 `bytes 100-199/4825884`; same URL after expiry â†’ 403; style 200; glyph PBF 200; PMTiles magic bytes; unknown region manifest â†’ 404 |
| MapLibre 13.8.0 AAR (`javap`, native string scan) | `HttpRequestUtil.setOkHttpClient(Call.Factory)` present; `PMTilesFileSource` present; no terrain API |

| Not run | Reason |
|---|---|
| `OfflineRenderInstrumentedTest` (`:core:maps:connectedDebugAndroidTest`) | NOT RUN: compiles; needs an emulator and a local extract copied to `core/maps/src/androidTest/assets/offline-test/south-goa.pmtiles` (gitignored) |
| On-device location (fused/GPS, airplane mode) | NOT RUN: no emulator session in this lane |
| `:core:maps:lintDebug`, `verifyExcludedFeatures`, app builds | NOT RUN: RAM limits; lanes build only their own modules |

## 2026-12-17: Lane Demo (D1, `:core:demo`)

The tests ran on the host JVM with Robolectric 4.18.1 (SDK 36), using the real demo backend: router, handlers, in-memory Room database, bundled seed and map assets, and the OkHttp interceptor. No emulator or backend was used, and no `:app` build was run by this lane.

| Command | Scope | Result |
|---|---|---|
| `devtools\maps\tools\pmtiles.exe extract https://build.protomaps.com/20261217.pmtiles north-goa-20261217-z15.pmtiles.tmp --bbox=73.70,15.45,74.00,15.80 --maxzoom=15 --download-threads=4` (Lane D's CLI, output in the gitignored `devtools/maps/data/tiles/`) | North Goa extract | PASS. 45 requests, 7.6 MB transferred, archive 7,341,151 bytes, SHA-256 `4c128cf7â€¦11ec` |
| `pmtiles.exe verify north-goa-20261217-z15.pmtiles` | Archive integrity | PASS (PMTiles v3, mvt, z0â€“15, 1,321 addressed tiles) |
| `./scripts/gw.ps1 :core:demo:compileDebugKotlin` | Main sources, KSP (Room, Hilt) | PASS (2 warnings, since fixed) |
| `./scripts/gw.ps1 :core:demo:testDebugUnitTest` (first run) | 33 tests | FAIL, 5 of 33. 4 tests failed because `javax.crypto.Mac` fails JCE provider verification inside Robolectric on Oracle JDK 21. 1 test failed because a reseed over an existing file did not reset AUTOINCREMENT ledger ids. Fixed with HMAC-SHA256 on `MessageDigest` and `DELETE FROM sqlite_sequence` in the seeder. |
| `./scripts/gw.ps1 :core:demo:testDebugUnitTest` | 33 tests | PASS |
| `./scripts/gw.ps1 :core:demo:prepareDemoMapAssets` with the North Goa extract temporarily renamed | Missing-data guard | PASS. The build failed as intended with "Demo map data is missing (ADR-A014)â€¦" and the `pmtiles extract` commands. The file was restored. |
| `./scripts/gw.ps1 :core:demo:testDebugUnitTest` (final) | 34 tests in 6 classes | PASS (34/34) |

Coverage of the final run:
- `ContractConformanceTest` (3 tests):
  - Every app-facing operation (65) has a handler, and no extra `/api/v1` operation exists.
  - 177 status-checked and schema-validated requests (plus 12 helper calls) cover every operation with a successful response and its documented errors (401 codes, 403 `plus_required`, 404, 409, 422, 400 `invalid_cursor`, idempotent replay and key reuse). Every JSON response is validated against its contract response schema.
  - A sanity test proves that the validator rejects nested-`$ref`, format, enum and explicit-null violations.
- `SeedAndResetTest` (7 tests): identical seeds for the same clock; 30 destinations (26 Wikidata QIDs, 4 OSM refs) and licensed photos; creator dashboard numbers (46 / 37 / 29 / 375 points); reseed on a `seed_version` change; persistence across a restart; reset through `clearApplicationUserData` and reseed to the same dataset; account tokens.
- `PersistedMutationsTest` (9 tests): wishlist save, remove and `since` sync with tombstones; notification read state; footprint create with creator-only points and reversal on delete; consent revocation side effects; simulated purchase to Plus entitlement; Trip Pass below 3 days invalid with no entitlement, and stacking; referral conversion (+10 points); offline proof Ed25519 signature checked against the JWKS; crowd-alert upsert.
- `MapPackagesTest` (5 tests): Range download of both packages in 1 MB chunks, with SHA-256 of the reassembled bytes equal to `packages.json`, plus the PMTiles v3 magic; 200, 206, suffix, open-ended, 416 and expired-link 403; region and manifest fields; the online style, tiles, glyphs and sprites loading through the interceptor; other hosts passing through to the network (MockWebServer).
- `CrowdSimulationTest` (5 tests): determinism and labels; busy Saturday Palolem with Cola, Butterfly, Talpona and Galgibaga as `verified_quieter`; Quiet Nearby coherence for every hour of a week; night-time `unavailable` / `insufficient_sample`; plausible predictions and aggregated heatmap cells.
- `DemoProvidersTest` (5 tests): simulated product prices (â‚¹499.00, $5.00, â‚¹100.00); the purchase dialog title, Confirm emitting `Purchased` with a `demo-purchase-` token and quantity, and Cancel; simulated location on by default, persisted, delegating or `Unavailable`; demo accounts signing in without credentials.

## Not yet run

| Suite | Reason |
|---|---|
| Instrumented tests on `Medium_Phone_API_36.0` | No instrumented tests exist yet. The emulator has not been started. |
| Contract tests against a running backend or the demo backend | The JVM conformance and MockWebServer tests pass (Lane C-contract, above). No request has reached a real or demo backend yet. |
| Integration tests against a backend | No staging API is available (A-API-02). |
| Design-system and brand components on a device (TalkBack, real font scaling, animator settings) | Lane B ran JVM tests only; no feature screen uses the components yet. |
| Brand goldens with the real masters | The masters do not exist (A-BRAND-01). |

## 2026-12-18: Agent 1 (app shell, sign-in, intro, setup)

Run from `android/` in the main checkout (lane mode off). No backend was called; nothing was run on a device or emulator.

| Step | Command | Result |
|---|---|---|
| 1 App shell | `./scripts/gw.ps1 -GradleArgs :app:compileLiveDebugKotlin, :app:assembleDemoDebug, :app:testDemoDebugUnitTest, --tests, com.rova.app.ui.StartGateTest` | BUILD SUCCESSFUL (8 min 41 s). `StartGateTest`: 8 tests (intro, signed out, expired, server `setupRequired`, local setup incomplete, server onboarding completed, all done, all done offline without a profile). |
| 2 Sign-in | `./scripts/gw.ps1 -GradleArgs :feature:auth:testDebugUnitTest` | BUILD SUCCESSFUL (6 min 51 s). `SignInViewModelTest` (Robolectric, sdk 36): 12 tests, 0 failures (demo list ready/offline, LIVE without list, demo new user to setup, Google returning user to Explore, local setup incomplete to setup, cancelled silent, not configured, offline, 503 `_not_configured`, 500, 401). |
| 3 Intro | `./scripts/gw.ps1 -GradleArgs :feature:onboarding:testDebugUnitTest` | BUILD SUCCESSFUL (5 min 5 s). `IntroViewModelTest`: 2 tests, 0 failures (completion persisted once and signals navigation; three pages in approved order). |

## 2026-12-18: Agent 1 (batch 2: setup name, theme, permissions)

Run from `android/` in the main checkout on `android/initial` (base e8b0e79), lane mode off. No backend was called; nothing was run on a device or emulator.

| Step | Command | Result |
|---|---|---|
| 1 Setup tests | `./scripts/gw.ps1 -GradleArgs ':feature:setup:testDebugUnitTest',':app:assembleDemoDebug','--continue'` | `:feature:setup:testDebugUnitTest` passed: 27 tests, 0 failures, 0 skipped. `SetupNameViewModelTest` 12 (cached pre-fill, refresh fallback, no name â†’ empty and Continue disabled, blank not saved, 60/61-character limit, trim then `updateDisplayName` â†’ `markNameConfirmed` â†’ `SetupThemeRoute`, saving state and double-tap guard, 422 field error, offline then retry, 500 generic error, session expired â†’ `SignInRoute` replaceAll, saved typed name not overwritten). `SetupThemeViewModelTest` 5 (preselect current theme, Beach on first run, tap persists immediately without finishing the step, Continue â†’ `syncPreferences` â†’ `markThemeChosen` â†’ `SetupPermissionsRoute`, offline sync does not block). `SetupPermissionsViewModelTest` 10 (consent off by default, location grant never grants consent, approximate-only grant, opt-in sends `LOCATION_CONTRIBUTION` + `PENDING_POLICY_VERSION` then stores locally, opt-in failure keeps it off with the offline message, revoke, finish order `markPermissionsExplained` â†’ `completeOnboarding` â†’ `ExploreRoute`, finish when `completeOnboarding` fails, denied permissions do not block, resume refresh). |
| 2 Integration | same invocation: `:app:assembleDemoDebug` | **BUILD FAILED** (25 s) in `:feature:destination:compileDebugKotlin`: `DestinationScreen.kt:89` uses `RovaTheme.colors.error`, which does not exist (`RovaTheme.semantic.error`). That module is outside Agent 1's scope; Agent 2 fixed it on `android/lane-features` (c40bf71), which is not merged into `android/initial` yet. The first attempt (`:feature:setup:testDebugUnitTest :app:assembleDemoDebug`, 53 s) failed at the same task before the setup tests ran. The APK was not built from `android/initial` itself. |
| 3 Integration, isolated | Temporary detached worktree `C:\Users\chuda\rova-lanes\agent1-integration-check` at a450d1d with only `android/feature/destination` checked out from `android/lane-features` (c40bf71), not committed anywhere; `./scripts/gw.ps1 -GradleArgs ':app:assembleDemoDebug'` | **BUILD FAILED** (2 min 14 s) in `:app:hiltJavaCompileDemoDebug`: `[Dagger/MissingBinding] @DeviceLocation Optional<LocationProvider>`, requested by `:core:demo` `DemoLocationProvider` (through `ExploreViewModel`). All Kotlin modules, including `:feature:setup`, compiled. Fixed in `app/src/demo/.../DemoDeviceLocationModule.kt` (`@BindsOptionalOf @DeviceLocation LocationProvider`; the real binding already exists in `:core:location`). |
| 4 Integration, isolated, after the fix | same worktree and command | **BUILD SUCCESSFUL** (23 s, 11 tasks executed). `app-demo-debug.apk` built. Not installed or run. |
| 5 No demo in LIVE | `android/scripts/verify-no-demo.ps1` (main checkout) | **PASS** (72 s): live debug/staging/release runtime classpaths have no `:core:demo`; no demoRelease/demoStaging variant. No live APK existed, so the APK-content check had nothing to inspect. |

## 2026-12-17: Integration of all lanes on `android/initial` (coordinator)

These ran after merging lanes B, C-contract, C-data (WIP), D and Demo.

| Command | Scope | Result |
|---|---|---|
| `./scripts/gw.ps1 :app:assembleDemoDebug` | Full demo APK, all modules | FAIL at first: `:core:demo:prepareDemoMapAssets` found no PMTiles extracts in this checkout. The guard worked as intended. PASS after copying the gitignored dev map data in from the lane worktrees. |
| `./scripts/gw.ps1 :app:assembleLiveDebug verifyExcludedFeatures` | Live APK and the targeted exclusion check | PASS |
| `./scripts/verify-no-demo.ps1` | Demo leakage on the integrated tree | PASS |
| `./scripts/gw.ps1 :core:<13 modules>:testDebugUnitTest --continue` | Host tests of every core module | 369 PASS, 1 skipped. FAIL on `:core:common`: it had test sources but no tests (`failOnNoDiscoveredTests`), so `CommonTest` was added. |
| `./scripts/gw.ps1 :core:common:testDebugUnitTest` | `CommonTest` (5): config defaults, demo `.invalid` host, `DataResult`, freshness | PASS |
| `./scripts/gw.ps1 :core:navigation:testDebugUnitTest verifyExcludedFeatures` | `DeepLinksTest` (3) with backend allow-list forms; route changes | PASS |

Totals by module (`./scripts/test-summary.ps1`): brand 31, common 5, data 7, database 46, datastore 11, demo 34, designsystem 79, location 22, maps 70 (1 skipped), navigation 3, network 48, security 19. **Total 375 run, 0 failures.**

Not run: instrumented tests, app-level Hilt graph for the not-yet-wired bindings (`AuthTokenSource`, `OfflineManifestSource` and others; nothing injects them yet), and the emulator.
## 2026-12-17: Lane C-impl (repository implementations, `rova-cache.db` v2)

Branch `android/lane-c-impl`, worktree `C:\Users\chuda\rova-lanes\lane-c-impl`. Every command was run from `android/` with `./scripts/gw.ps1` (lane mode). Only `:core:data`, `:core:database` and `:core:datastore` tasks were built; no app or whole-project build. Host tests run on Robolectric (SDK 36). Repository tests use MockWebServer with the production client: `RovaHttpClients.base/api`, `NetworkModule.provideApiRetrofit`, the real Retrofit services and `safeApiCall`, plus an in-memory `rova-cache.db`. "Offline" is an `IOException` thrown before the request leaves the client, which `safeApiCall` maps to `RovaError.Offline`.

| Command | Scope | Result |
|---|---|---|
| `./scripts/gw.ps1 :core:database:testDebugUnitTest :core:data:compileDebugKotlin` | Warm-up run, started while the v2 entities were being written | **FAIL**: KSP generated `WishlistDao_Impl` from a half-edited file, and the build exported the new entities as `1.json`. `1.json` restored with `git checkout`; no other effect |
| `./scripts/gw.ps1 :core:database:testDebugUnitTest` | Schema v2 | **FAIL** (3 migration tests): `2.json` did not exist yet when the test assets were merged. **PASS** on the next run |
| `./scripts/gw.ps1 :core:data:compileDebugKotlin` | First compile of the implementations | **FAIL**: `/creators/*` in a KDoc opened a nested comment (the trap Lane C-contract hit in `Services.kt`). Fixed, then **PASS** with no warnings |
| `./scripts/gw.ps1 :core:data:testDebugUnitTest` | First test run | **FAIL** (2 of 60): a test expected `platform` in the push-token body (`encodeDefaults = false` omits the default `android`), and `advanceUntilIdle` does not run `backgroundScope` work (`runCurrent` does). Tests fixed; implementation unchanged |
| `./scripts/gw.ps1 :core:data:testDebugUnitTest` | Adds the Hilt graph test | **PASS** |
| `./scripts/gw.ps1 :core:data:testDebugUnitTest --rerun :core:database:testDebugUnitTest --rerun :core:datastore:testDebugUnitTest --rerun` | Final run of the three modules | **PASS**: `:core:data` 61, `:core:database` 61, `:core:datastore` 11 tests; 0 failures, 0 skipped |

`:core:data` test classes (61 tests):

| Class | Tests | Covers |
|---|---|---|
| `discovery.DiscoveryRepositoriesTest` | 12 | Explore: no location â†’ `location_required` with 0 requests; manual area â†’ `place_id`, server freshness, stale offline copy; offline without copy â†’ `Offline`; device location â†’ rounded `lat`/`lon`, cached without origin and distances; 503 and 429 serve the copy, 422 does not. Search: pagination, first page cached by query, later pages not. Destination: `observeDestination` cached â†’ refreshed â†’ served-offline; 404 deletes the copy; `nearby` parameters and no cache. Hidden Gems: centre needed, `403 plus_required` drops the cache, `NotFound` unless `is_hidden_gem`. Undecodable cache is a deleted miss |
| `wishlist.WishlistRepositoryTest` | 6 | Offline add: visible at once, crowd unavailable, queued `wishlist.save` with key `idem-key-1`; failed sync keeps the key (attempts 1, `offline`); replay `PUT` (no `Idempotency-Key` header, per contract) then full pull and `sync_token`. Remove/add coalescing with a new key. Offline remove â†’ `DELETE`, then `since` delta with tombstones for another device's removal and an echo, plus a new save. 503 keeps the save pending until replayed. 404 drops the intent; a rejected `since` token falls back to a full sync. Signed out: nothing recorded or sent |
| `notifications.NotificationRepositoryTest` | 5 | Unread count = server `unread_count` (7, beyond loaded pages), decremented by `markRead`, 0 after `markAllRead`. Offline read queued and counted once, offline inbox from Room (stale), receipt replayed before the next page. Offline without a previous fetch â†’ `Offline`; 401 â†’ `SessionExpired`; `unread_only`. Preferences cached; update sends every field including explicit nulls. Push token and provider validated before any request |
| `community.CommunityRepositoriesTest` | 7 | Local Awareness feed: `place_id`, sorted categories, pagination, cached first page per filter. `tip(id)` from cached pages on a cold start, expired â†’ `NotFound` (CC-21). Post with the caller's `Idempotency-Key`, unrounded verification coordinates, invalid key/category rejected, `403 consent_required`; votes update the index; delete drops cached feeds. Community footprints: area or destination required, cached first page per scope and sort, `communityFootprint(id)` from cache (CC-22). Create with `Idempotency-Key`, drops my cached page, `422 location_not_verified`. Reactions update the index; wallet from `/creators/rewards` |
| `crowd.CrowdRepositoriesTest` | 4 | 150 ids â†’ 2 requests (100 + 50), missing ids unavailable (never low), never cached. Heatmap `bbox` order, Quiet Nearby by reference id, `forecast` `403 plus_required`. Alert subscriptions cached and updated after subscribe/unsubscribe, MODERATE rejected without a request, served-offline copy. Contribution: no consent â†’ `consent_required` with 0 requests, old fixes dropped, 26 fixes â†’ batches of 20 and 5, receipt totals |
| `maps.MapRepositoriesTest` | 5 | Manifest source maps the contract manifest (bounds, kind, entitlement, assets, glyph path, lower-case SHA-256, URL expiry, unknown role skipped) and requests a fresh manifest on every call (expired URL refresh); passes `ManifestValidation`; `403`, unknown kind and offline map to errors and are never cached. Region search cached without bbox; terrain unavailable and `403` |
| `account.AccountRepositoriesTest` | 5 | `observeProfile` follows the cached `/me` (refresh, rename); offline refresh serves the copy; blank name rejected. `syncPreferences` sends theme and appearance only. Consent: revocation applies locally even offline, grant only after the server; body and path. Photo upload `NotConfigured`; delete confirms with `DELETE` and drops the profile copy; export. Support submit with `Idempotency-Key`, cached contact, 429 |
| `plus.PlusRepositoriesTest` | 4 | Plans per market cached for display. Purchase verification with `Idempotency-Key`, empty key rejected, `503 billing_not_configured` â†’ `NotConfigured("billing")`, offline â†’ `Offline`. Creator dashboard composed from 2 or 3 endpoints, offline from cache. Referral code validated; `503 creator_terms_not_published` â†’ `NotConfigured("creator_terms")` |
| `cleanup.DataCleanupAndSyncTest` | 5 | `onSignedOut` clears cache, wishlist, queue, notifications and sync state, cancels the sync, keeps preferences and map packages. `onAccountDeleted` also resets preferences and deletes every package through `OfflineRegionManager`. Every step runs and the first failure is rethrown. `DataSync.syncNow` outcomes and `UserDataSyncWorker` (`retry` offline, `success` after replay). `start()` is idempotent and requests a sync on reconnect; `onSignedIn` requests one |
| `di.DataGraphTest` | 1 | Hilt graph with the real `:core:network`, `:core:database`, `:core:datastore`, `:core:maps`, `:core:session`, `:core:entitlements` and `:core:location` modules (test module supplies only `AppConfig` and `AuthTokenSource`): all 17 repositories, `Optional<OfflineManifestSource>` (present), `DataCleanup` and `DataSync` inject |
| `preferences.DataStoreUserPreferencesRepositoryTest` | 7 | Unchanged (Lane C-data) |

`:core:database` (61 tests): new `RovaCacheMigrationTest.migration1To2KeepsRowsAndAddsColumns` (v1 rows in wishlist, pending mutations and notifications survive; `legacy/<id>` target; payload default; validated against `2.json`), the existing chain and Room-open tests now migrate to v2; `WishlistDaoTest` (+8: queued intent and key reuse, replacement with a new key, remove without a row, compare-and-set replay, server snapshot, rejection, delta with tombstones); `PendingMutationDaoTest` (+3: one row per target, compare-and-set delete, target prefix); `NotificationDaoTest` (+2: read-all, `sync_state`); `RoomCacheStoreTest` (+1: `entries(prefix)`).

Not run in this lane: the app module and its Hilt graph (Lane A), `DataSync.start()` / `DataCleanup` wiring (coordinator), instrumented tests, and any call to the demo or a real backend.
## 2026-12-18: Agent 2 (`android/lane-features`: Explore, Search, Destination)
Run from `C:\Users\chuda\rova-lanes\lane-features\android` with `./scripts/gw.ps1 -GradleArgs <task>` (lane mode). `:app` was not built by this lane.
| Command | Scope | Result |
|---|---|---|
| `:feature:explore:testDebugUnitTest` | `ExploreViewModelTest` (9): no area and no fix asks for an area without calling `/explore`; device fix used when `areaSelection` is None; manual area never touches location; `location_required` shows the area picker; offline keeps cached content; offline/not-configured/server errors map to state views; Plus users get the featured gem and `HiddenGemsRoute`; free and signed-out users get no gem request and `PlusUpgradeRoute("HIDDEN_GEMS")`; checking/offline-expired/unknown access never opens a paywall | PASS, 9/9 (BUILD SUCCESSFUL in 8m 51s) |
| `:feature:search:testDebugUnitTest` | `SearchViewModelTest` (7): 300 ms debounce sends only the last query; a new query cancels the in-flight request; short query stays idle and `near` is always null; cursor pagination appends; empty and offline states; destination purpose opens `DestinationRoute`; area purpose uses `type=place`, sets the manual area and goes back | PASS, 7/7 (BUILD SUCCESSFUL in 2m 51s) |
| `:feature:destination:testDebugUnitTest` | `DestinationViewModelTest` (7): content/offline-with-cache/not-found; signed-out wishlist prompt with no request; optimistic toggle with rollback on failure; success keeps the value; unavailable crowd never yields a level; `SIMULATED` basis labelled and staleness detected; only `geo:` URIs are opened | NOT RUN: the Gradle call did not start (build slot / shell interruption) before the lane time limit. The module has not been compiled yet |
Not run: Compose UI tests and screenshots for these screens, the `:app` build with these entries registered, and any request against the demo backend.

## 2026-12-18: Agent 2 (batch 2) (`android/lane-features`: Destination, Quiet Nearby, Crowd insights)
Run from `C:\Users\chuda\rova-lanes\lane-features\android` with `./scripts/gw.ps1 -GradleArgs <tasks>` (lane mode). `:app` was not built by this lane. Results read from the JUnit XML under `feature/<module>/build/test-results/testDebugUnitTest`.
| Command | Scope | Result |
|---|---|---|
| `:feature:destination:testDebugUnitTest` | `DestinationViewModelTest` (7), as listed in the section above. First run failed to compile (`RovaTheme.colors.error` does not exist; fixed to `RovaTheme.semantic.error`) | PASS, 7/7 (BUILD SUCCESSFUL in 51s) |
| `:feature:quietnearby:testDebugUnitTest` | `QuietNearbyViewModelTest` (13): no saved area and no fix asks for an area and sends nothing; saved area wins over location; demo fix labelled simulated; hero = first Nearby Favourite, `/quiet-nearby` asked for the hero, `origin_crowd` used for the badge; alternatives keep `verification` (unverified and evidence-less verified places never carry "less crowded"), no client distance invented; bare `primary_photo_url` not shown, credited detail photo used (CC-20); `unverified_only` and request failure reported, hero kept; empty and `location_required`; offline keeps cached content, not-configured maps to its state; alert hidden when signed out, `trigger_level = low`, `consent_required` message; subscribe/unsubscribe; bookmark optimistic with rollback and signed-out prompt; unavailable crowd never yields a level and simulated basis is flagged. `CrowdInsightsViewModelTest` (7): place row free with current conditions and time zone; locked/sign-in-required/checking/offline-expired never request predictions, upgrade route `PlusUpgradeRoute("CROWD_PREDICTIONS")`; Plus today then tomorrow, day kept in `SavedStateHandle`; `unavailable` keeps the server reason; server `403 plus_required` locks despite Granted, refreshes the gate once and stops re-requesting; offline/session-expired/other errors; missing destination | PASS, 20/20 (13 + 7) on the first run (BUILD SUCCESSFUL in 2m 9s) |
Not run: Compose UI tests and screenshots for the Quiet Nearby tab and the crowd insights sheet, the `:app` build with the new entries (the `dialog<CrowdInsightsRoute>` destination is not exercised on a device), and any request against the demo backend.
## Agent 1 (batch 3) - 2026-12-18: Offline Maps (core/maps 0.3.0, feature/offlinemaps)

| Command (from `android\`) | Result |
|---|---|
| `./scripts/gw.ps1 -GradleArgs ':core:maps:testDebugUnitTest'` | BUILD SUCCESSFUL. core:maps 75 tests, 0 failures (includes the new `SharedAssetsTest`, 5 tests: 0.3.0 manifest flavor/archive paths, shared assets downloaded once and reused by a second region plus shared cleanup on delete, zip-slip rejection, bad archive fails with `invalid_archive`, `{ROVA_*}` placeholder rewrite) |
| `./scripts/gw.ps1 -GradleArgs ':feature:offlinemaps:testDebugUnitTest',':app:assembleDemoDebug'` | First run: compile error in `OfflineMapsScreens.kt` (lambda type in an `if` expression); fixed. Second run: BUILD SUCCESSFUL, gradle exit code 0. `OfflineMapsViewModelsTest` 7 tests, 0 failures. `:app:assembleDemoDebug` compiles, which also verifies the navigator "unregistered route shows a message" change |

Not run: on-device rendering of a 0.3.0 package with MapLibre Native, instrumented tests, LIVE flavour build.

## 2026-12-18: Agent 2 (batch 3) (`android/lane-features`: Profile, Wishlist, Notifications, Settings, Support)

Command, run once from `C:\Users\chuda\rova-lanes\lane-features\android`:

```
./scripts/gw.ps1 -GradleArgs ':feature:profile:testDebugUnitTest',':feature:wishlist:testDebugUnitTest',':feature:notifications:testDebugUnitTest',':feature:settings:testDebugUnitTest',':feature:support:testDebugUnitTest'
```

Result: BUILD SUCCESSFUL in 33 s, gradle exit code 0 (log `rova-gradle-20261218-162932-526.log`). JUnit XML totals: 65 tests, 0 failures, 0 skipped.

| Module | Test classes | Tests | Result |
|---|---|---|---|
| `:feature:profile` | `ProfileViewModelTest`, `EditProfileViewModelTest` | 14 | PASS |
| `:feature:wishlist` | `WishlistViewModelTest` | 8 | PASS |
| `:feature:notifications` | `NotificationsViewModelTest`, `NotificationPreferencesViewModelTest` | 14 | PASS |
| `:feature:settings` | `SettingsViewModelTest`, `PrivacyViewModelTest` | 20 | PASS |
| `:feature:support` | `HelpSupportViewModelTest` | 9 | PASS |

Covered: profile content/offline/session-expired, footprint count only for a complete first page, Plus banner tier, sign out â†’ logout â†’ `SignInRoute`; edit name trim/limits/422/offline/draft restore and email masking; wishlist Room copy, sync status, search, remove + undo (re-add), offline removal queued, rejected removal; inbox paging, empty/offline/expired, mark all read (success and failure), tap marks read then parsed deep link, invalid link stays, read item not re-marked, Today/Earlier grouping; preferences full-state PATCH keeping quiet hours, revert on failure, alert removal restore; settings theme/appearance local-then-sync and sync failure, demo section absent/present, simulated location, reset â†’ `SignInRoute`, replay intro, manage subscription by tier, sign out; privacy consents grant/revoke policy versions, local crowd-consent copy, failure, offline read-only, export, deletion confirm/cancel/notice/failure; support topics/search, not-configured addresses, validation, signed-out email, trimmed submit with version, idempotency key reuse/rotation, rate limit, draft restore.

Earlier compile checks in this batch: `:feature:profile:compileDebugKotlin` failed once (`RovaColors.error` does not exist; fixed to `RovaTheme.semantic.error`), and `:feature:support` failed once (missing `:core:session` dependency; added). Both passed after the fix. Not run: Compose UI tests, `:app` assembly, device or emulator checks.

## Agent 1 (batch 4) - 2026-12-18: Local Awareness and Footprints (`android/initial`)

| Command (from `android\`) | Result |
|---|---|
| `./scripts/gw.ps1 -GradleArgs ':feature:localawareness:testDebugUnitTest'` | First run: compile error (`RovaColors.error` does not exist; fixed to `RovaTheme.semantic.error`). Second run: BUILD SUCCESSFUL, gradle exit code 0. `LocalAwarenessViewModelsTest` 24 tests, 0 failures (`scripts/test-summary.ps1`) |

Covered (localawareness): manual area feed with server categories, route `placeId` wins over the saved area, no area and no fix asks for an area without a request, device fix fallback with the simulated demo label, empty and offline states, expired tips dropped, single-select filter toggling off, cursor pagination without duplicates, signed-out vote asks for sign-in, vote then remove with server counts, failed vote reverts with a notice, own tip not votable, sync after the dialog drops deleted tips; detail not-found for an uncached tip, flag with reason, delete own tip only, 404 on vote closes; posting sign-in gate, consent prompt saves `COMMUNITY_SHARING` with `pending-b13`, current fix + accuracy + place id + idempotency key sent, field validation, `location_not_verified` server message with the same key reused on retry, missing permission and accuracy over 500 m stop before posting, `consent_required` brings back the prompt.

## 2026-12-18: Agent 2 (batch 4) (`android/lane-features`: ROVA Plus, billing, Hidden Gems, Creator)
Command, from `C:\Users\chuda\rova-lanes\lane-features\android`:
```
./scripts/gw.ps1 -GradleArgs ':feature:plus:testDebugUnitTest',':feature:billing:testDebugUnitTest',':feature:hiddengems:testDebugUnitTest',':feature:creator:testDebugUnitTest'
```
First run: BUILD FAILED in 28 s (log `rova-gradle-20261218-165346-466.log`): `:feature:creator:compileDebugKotlin` could not resolve `ExposedDropdownMenu`. The audience picker now uses a plain `DropdownMenu`. Second run: BUILD SUCCESSFUL in 15 s, gradle exit code 0 (log `rova-gradle-20261218-165440-805.log`); plus and billing were up to date from an earlier successful run of `':feature:plus:testDebugUnitTest',':feature:billing:testDebugUnitTest'` (log `rova-gradle-20261218-164649-136.log`, BUILD SUCCESSFUL in 1 m 29 s). JUnit XML totals: 46 tests, 0 failures, 0 skipped.
| Module | Test classes | Tests | Result |
|---|---|---|---|
| `:feature:plus` | `PlusPurchaseTest` | 20 | PASS |
| `:feature:billing` | `SubscriptionViewModelTest` | 6 | PASS |
| `:feature:hiddengems` | `HiddenGemsViewModelTest` | 9 | PASS |
| `:feature:creator` | `CreatorViewModelsTest` | 11 | PASS |
Covered: monthly purchase verified with provider `demo` (SIMULATED) or `google_play` (PLAY) then `PlusGate.refresh()`, success shows `plus_until`; fresh idempotency key per purchase; a store event alone never unlocks (not_entitled, and granted with free entitlements); declined demo payment (`422 purchase_not_found`) shows "Payment unsuccessful" and Try again relaunches; transient failure re-verifies the same token with the same key; pending from the store and from the server; silent cancel; LIVE channel NONE and launch NotConfigured show not configured without launching; signed-out cannot buy; catalogue mapping and non-purchasable plans; restore verifies owned purchases; Trip Pass rules (min 3, no max), stepper, saved days, quantity = days, granted period from the server, `422 trip_pass_duration_invalid`, session expiry then re-verify; upgrade feature ordering; money formatting from minor units; subscription summary (simulated monthly, Play links only for Play, Trip Pass not renewing, free, offline cached, session expired); Hidden Gems granted load, locked prompt once without a request, server 403 locks and refreshes, re-lock clears gems, pagination, no area, empty, signed out, offline expired; creator status routing, terms not published and full, withdraw, form rules, terms version and idempotency key, 503 `creator_terms_not_published`, key reuse and rotation, 409 and terms mismatch, dashboard counts, progress clamping, eligibility, `403 not_a_creator`.
Not run: Compose UI tests, `:app` assembly, device or emulator checks, a purchase against the demo backend.

## 2026-12-25: B-31 OpenStreetMap attribution (Android part, Kiro Local)

Run in the Linux agent sandbox (see `ENVIRONMENT_SETUP.md`, "Linux agent sandbox") from `android/` with `sh ./gradlew`. Toolchain: Temurin 21.0.13.1, Gradle 9.6.0 wrapper, SDK platform `android-37.2`, build-tools 36.0.0 and 37.0.0. Results read from the JUnit XML.

| Command | Scope | Result |
|---|---|---|
| `:core:maps:testDebugUnitTest :feature:destination:testDebugUnitTest :feature:settings:testDebugUnitTest` (before the change) | Baseline | First run FAIL: Robolectric could not create `/root/.m2/repository` (read-only home). With `-Duser.home` pointed at a writable directory: PASS, core:maps 80 (3 skipped), destination 7, settings 20 |
| `--continue :core:common:testDebugUnitTest :core:designsystem:testDebugUnitTest :core:ui:testDebugUnitTest :core:navigation:testDebugUnitTest :core:maps:testDebugUnitTest :feature:destination:testDebugUnitTest :feature:settings:testDebugUnitTest :feature:search:testDebugUnitTest :feature:explore:testDebugUnitTest :feature:quietnearby:testDebugUnitTest` | All touched modules | First run: `CreditLinkTest` did not compile (missing `getOrNull` import); fixed. Then PASS: common 10, ui 6, navigation 3, maps 83 (3 skipped), destination 9, settings 23, search 7, explore 9, quietnearby 20 |
| `:core:designsystem:testDebugUnitTest` | Design system | FAIL, 83 tests, 2 failed: `ReducedMotionTest.progressDotsAnimateWithoutReducedMotion` and `progressDotsJumpToTheEndStateUnderReducedMotion` (expected 24.0, was 12.0). **Pre-existing**: the same 2 tests fail with `Credits.kt` and `CreditLinkTest.kt` moved out of the module. Not fixed (progress dots are outside B-31) |
| `:core:designsystem:testDebugUnitTest --tests "*CreditLinkTest*" --tests "*ComponentBehaviourTest*"` | New component plus existing behaviour tests | PASS, 20 tests |
| `:core:designsystem:verifyRoborazziDebug --tests "*ComponentScreenshotTest*"` | Committed goldens | FAIL, 32/32 "is changed". The diff is in rows that B-31 does not touch (for example the "+1 / +10" points badges no longer wrap). The goldens were recorded on Windows; this run used Linux Robolectric. `RovaCreditLink` is not in the catalog, so no golden covers it. Goldens were not re-recorded |
| `:app:assembleDemoDebug` | Demo APK with the new route and screens | PASS (BUILD SUCCESSFUL in 2m 7s) |
| `--continue :app:testDemoDebugUnitTest verifyExcludedFeatures` | App unit tests; exclusion check | App tests PASS, 9. `verifyExcludedFeatures` FAIL on an existing onboarding string, "Discover hidden gems and local experiences." in `feature/onboarding/src/main/res/values/strings.xml`. Pre-existing and untouched by B-31 |

New or extended tests:

| Class | Tests | Covers |
|---|---|---|
| `core.common.attribution.OpenDataAttributionTest` | 5 | `ROVA_OPEN_DATA_URL` is empty, so the app shows "Publication pending"; only http(s) URLs are used; an OSM provenance opens openstreetmap.org/copyright; other sources open their licence URL, then their source URL; `javascript:`/`intent:` are refused; credit text adds the licence name once |
| `core.designsystem.component.CreditLinkTest` | 2 | The credit is visible, has the click label and opens its URL; with no URL it is plain text |
| `core.ui.SourceCreditsTest` | 2 | The static "Venue data © OpenStreetMap contributors" line opens the OSM copyright page; a server `attributions` list replaces it (deduplicated) |
| `core.maps.ui.RovaMapLayoutTest` | 15 (+3) | The OSM credit shows before an online style reports one; a style credit without OpenStreetMap gets "© OpenStreetMap contributors" appended; tapping the credit opens the OSM copyright page (through the `MapHostFactory` seam) |
| `feature.destination.DestinationProvenanceTest` | 2 | OSM provenance is shown on the page itself, as "© OpenStreetMap contributors · ODbL 1.0", and is clickable to the copyright page; no provenance means no credit |
| `feature.settings.OpenDataLicencesScreenTest` | 3 | The default (empty) URL shows "Publication pending" with no link; a set URL is shown and opens; ODbL notice, OSM copyright, ODbL and timezone-boundary-builder links |

Not run: device/emulator checks (MapLibre native rendering of the credit), `liveDebug` assembly, and Roborazzi goldens for the new screens (no screenshot tests exist for feature screens).

## 2026-12-25: Pre-existing failures after B-31 (root causes and fixes, Kiro Local)

Same Linux sandbox and toolchain as the B-31 run. No commits were made. Evidence images and per-image pixel statistics: `ui-verification/roborazzi-golden-drift-2026-12-25/`.

### 1. `ReducedMotionTest` progress dots (expected 24.0, was 12.0)

- **Cause:** the test was written in 69f6e03 (2026-12-17) for the first `RovaProgressDots`: an 8 dp dot with a 24 dp active pill. Commit 7849aaa (2026-12-19) redesigned the component as the setup stepper in `screen-specs/auth-setup.md` ("three nodes joined by 1 dp lines about 33 to 40 dp long"): 34 dp connectors, done and active nodes filled, 12 dp reached and 10 dp upcoming. Its only product caller is `SetupChrome`. The intro pager draws its own equal circles, as `screen-specs/onboarding.md` requires ("registry says wider active dot: follow reference"). The reduced-motion behaviour still matches ADR-A106: under reduced motion the node is at its end width after 6 frames, so the snap works. Only the hard-coded 24 dp end state was out of date.
- **Fix:** `Surfaces.kt` names the existing widths `ProgressDotReachedWidth` (12 dp) and `ProgressDotUpcomingWidth` (10 dp). Rendering is unchanged. `ReducedMotionTest` reads them, with a comment that cites the spec and ADR-A106. The test is stricter than before. It now checks that node 1 starts at the upcoming width. Mid-animation it requires a width strictly between 10 and 12 dp; the old bound was 8 to 24 dp, which a 10 to 12 dp change always met. Mutation check: forcing a 200 ms tween regardless of reduced motion makes `progressDotsJumpToTheEndStateUnderReducedMotion` fail. KDoc and `COMPONENT_REGISTRY.md` updated.

### 2. `verifyExcludedFeatures` on "Discover hidden gems and local experiences."

- **Rule:** `EXCLUDED_COPY` `(?i)local experiences?` (excluded feature "Local Experiences", `ROVA_UI/KIRO_LOCAL.md` "Explicit exclusions"). Hidden Gems does not trip it.
- **Cause:** 7bf5945 shipped the documented interim text "Discover hidden gems." (A-COPY-02, `screen-specs/onboarding.md`: rules §4 approve the full sentence, but KIRO_LOCAL wins). 7849aaa restored the reference sentence and dropped the A-COPY-02 comment. The owner-reviewed comparison `ui-verification/comparisons/ui-21.jpg` (UI_FIDELITY_REPORT, "shorter copy") shows the interim text.
- **Fix:** restored `intro_2_body` = "Discover hidden gems." and its A-COPY-02 comment. The gate is unchanged. A-COPY-02 stays OPEN in `docs/BLOCKERS.md` for owner-approved final copy. That entry already asks the question, so no new entry was added.

### 3. Roborazzi goldens (`:core:designsystem` 32/32 changed; `:core:brand` 4/4 changed, not run by B-31)

- **Platform ruled out:** an export of 69f6e03, the commit that recorded the goldens on Windows, was built on this Linux host. `verifyRoborazziDebug` there reports 32/32 and 4/4 `unchanged` (pixel-exact). On HEAD, every image is pixel-identical above its first changed row, including all text. The changed pixels are confined to the components listed below (`pixel-diff-summary.txt`).
- **Cause:** design-system and brand code changed after the goldens without re-recording. All of the following are in 7849aaa:
  - `RovaPointsBadge` no longer draws a `+` icon before "+1"; the golden showed "+ +1". This matches ADR-A105 and the Explore "+10" chip. Without the icon "+10" fits on the first row, so `controls` at font 1.0 is 36 px shorter.
  - `RovaSectionHeader` lost its own horizontal padding (in-code note: the inset was doubled). This changes "Nearby Favourites" and "View on Map" in `states`.
  - `RovaProgressDots` became the setup stepper (see item 1), which changes `navigation_settings`.
  - `BrandArtwork` uses the brand-board rasters instead of "BRAND ASSET PENDING" placeholders (COMPONENT_REGISTRY: "use the approved brand board rasters until the canonical vector masters are supplied"; OWNER_UI.md: "Use the canonical mark and wordmark").
- **Fix:** followed ADR-A102 (`recordRoborazziDebug`). Recording on Linux gives the same pixels as Windows (see above). The re-recorded design-system goldens differ from the old ones exactly in the analysed regions (identical diff statistics). Two consecutive `verifyRoborazziDebug` runs: 32/32 and 4/4 unchanged. Thresholds and the test were not touched. The old goldens remain in git at 69f6e03 for owner review. Brand goldens must be re-recorded again when the A-BRAND-01 vector masters arrive (ADR-A103).

### Additional findings in the full run

- **`:core:network:verifyContractPin` fails, so the `:core:network` tests do not run in-tree.** (Resolved 2026-12-25: contract 0.6.0 adopted, see the next section.) `android/contract/CONTRACT_PIN` pins 0.4.0 (`fd6a002d…`, 840934e). HEAD `contracts/openapi.yaml` is already 0.5.0 (94cd965, backend venues). The working tree holds an uncommitted 0.6.0 from the backend lane (B-31, CC-23 "not final"). Evidence: a scratch copy of the current `android/` with `contracts/` from 840934e passes `verifyContractPin` and `:core:network:testDebugUnitTest` 48/48. Against the working-tree 0.6.0 with the pin skipped (`-x`, information only), `ContractConformanceTest` fails 4/48 (`pinnedContractIsCanonical040`, `everyAppFacingOperationHasARetrofitMethod`, `everyRetrofitMethodExistsInTheContract`, `requestAndResponseDtosMatchTheirSchemas`). Resolving it means adopting the contract (re-pin plus DTOs and Retrofit methods, CONTRACT_COORDINATION "Breaking-change handling", CC-23) after Kiro Cloud finalises 0.6.0. **Not fixed.** That is contract-adoption work in another lane's file, not a test defect.
- **`:core:demo`, `:core:testing`, `:feature:terrain` `testDebugUnitTest` fail with "no tests discovered"** (`failOnNoDiscoveredTests`). (Resolved 2026-12-25 in build-logic, see the next section.) None of them has a test source set. `:core:demo`'s tests were removed in e5dea5f, `:core:testing` is test utilities, and `:feature:terrain` has no `src`. Hilt generates unit-test classes, so Gradle sees candidate classes. No test is lost. Running the root `testDebugUnitTest` therefore reports these three task failures. Not changed: the options are a build-logic exemption for modules without `src/test*` or real tests. That is an owner or Lane J decision.
- Lint is not a documented step for these modules and was not run.

### Results (JUnit XML)

| Module | Variant | Tests | Failed | Skipped |
|---|---|---|---|---|
| `:app` | testDemoDebugUnitTest | 9 | 0 | 0 |
| `:app` | testLiveDebugUnitTest | 9 | 0 | 0 |
| `:core:brand` | testDebugUnitTest | 31 | 0 | 0 |
| `:core:common` | testDebugUnitTest | 10 | 0 | 0 |
| `:core:data` | testDebugUnitTest | 61 | 0 | 0 |
| `:core:database` | testDebugUnitTest | 61 | 0 | 0 |
| `:core:datastore` | testDebugUnitTest | 11 | 0 | 0 |
| `:core:designsystem` | testDebugUnitTest | 83 | 0 | 0 |
| `:core:entitlements` | testDebugUnitTest | 6 | 0 | 0 |
| `:core:location` | testDebugUnitTest | 22 | 0 | 0 |
| `:core:maps` | testDebugUnitTest | 83 | 0 | 3 |
| `:core:navigation` | testDebugUnitTest | 3 | 0 | 0 |
| `:core:network` | testDebugUnitTest (scratch, pinned 0.4.0 contract) | 48 | 0 | 0 |
| `:core:security` | testDebugUnitTest | 30 | 0 | 0 |
| `:core:session` | testDebugUnitTest | 25 | 0 | 0 |
| `:core:ui` | testDebugUnitTest | 6 | 0 | 0 |
| `:feature:auth` | testDebugUnitTest | 13 | 0 | 0 |
| `:feature:billing` | testDebugUnitTest | 6 | 0 | 0 |
| `:feature:creator` | testDebugUnitTest | 11 | 0 | 0 |
| `:feature:destination` | testDebugUnitTest | 9 | 0 | 0 |
| `:feature:explore` | testDebugUnitTest | 9 | 0 | 0 |
| `:feature:footprints` | testDebugUnitTest | 3 | 0 | 0 |
| `:feature:hiddengems` | testDebugUnitTest | 14 | 0 | 0 |
| `:feature:localawareness` | testDebugUnitTest | 25 | 0 | 0 |
| `:feature:notifications` | testDebugUnitTest | 14 | 0 | 0 |
| `:feature:offlinemaps` | testDebugUnitTest | 7 | 0 | 0 |
| `:feature:onboarding` | testDebugUnitTest | 3 | 0 | 0 |
| `:feature:plus` | testDebugUnitTest | 20 | 0 | 0 |
| `:feature:profile` | testDebugUnitTest | 14 | 0 | 0 |
| `:feature:quietnearby` | testDebugUnitTest | 20 | 0 | 0 |
| `:feature:search` | testDebugUnitTest | 7 | 0 | 0 |
| `:feature:settings` | testDebugUnitTest | 23 | 0 | 0 |
| `:feature:setup` | testDebugUnitTest | 27 | 0 | 0 |
| `:feature:support` | testDebugUnitTest | 9 | 0 | 0 |
| `:feature:wishlist` | testDebugUnitTest | 8 | 0 | 0 |
| **Total** | 35 module/variant runs | **740** | **0** | **3** |

`:core:model` has no tests (NO-SOURCE). `:core:demo`, `:core:testing` and `:feature:terrain` have none (see above). The 3 skipped tests in `:core:maps` were already skipped before B-31.

| Command (`sh ./gradlew …`) | Result |
|---|---|
| `--continue testDebugUnitTest :app:testDemoDebugUnitTest :app:testLiveDebugUnitTest` | All test tasks that ran passed (table). Build FAILED only on `:core:network:verifyContractPin` and the three no-test modules |
| `verifyRoborazziDebug` (twice) | PASS: designsystem 32/32 unchanged, brand 4/4 unchanged |
| `verifyExcludedFeatures --rerun` | PASS: "OK: no excluded features or brand misspellings found." |
| `:app:assembleDemoDebug` | BUILD SUCCESSFUL (`app-demo-debug.apk`) |
| `:app:assembleLiveDebug` | BUILD SUCCESSFUL (`app-live-debug.apk`; no `config.local.properties`, template defaults) |

## 2026-12-25: Contract 0.6.0 adoption (CC-23) and the no-tests fix (Kiro Local)

Same Linux sandbox and toolchain as the B-31 runs (Temurin 21.0.13.1, Gradle 9.6.0, SDK `android-37.2`), from `android/` with `sh ./gradlew`. Results read from the JUnit XML. No commits were made.

### Contract 0.6.0 in `:core:network`

- `android/contract/CONTRACT_PIN`: `version=0.6.0`, `sha256=1bbf174222dbb57c587952c8f1fc35ca6bc240fd58360dfeb843e666903155aa` (equal to `sha256sum contracts/openapi.yaml` and `contracts/openapi.sha256`).
- Before the DTO work, with only the pin updated, `ContractConformanceTest` failed 4/48 and listed the differences: the missing `getDestinationBoundary` method, the missing `bbox` query, and 12 schema properties (`subcategory`, `boundary_type`, `venue`, `attributions` and the three new `Attribution` fields).
- Added, following ADR-A202..A204: `bbox` on `listDestinations`; `getDestinationBoundary(destination_id, detail, tolerance_m)`; `VenueInfoDto`, `OsmObjectRefDto`, `BoundaryInfoDto`, `DestinationBoundaryDto`; `WireEnum`s `BoundaryTypeDto`, `BoundaryDetailDto`, `OsmTypeDto`, `OsmRoleDto` (`BoundaryInfo.confidence` reuses `ConfidenceDto`, the same `low/medium/high` set). Optional fields have defaults (`boundary_type = NONE`, `attributions = []`, new `Attribution` fields `null`); required ones have none.
- Mappers: `attributions` to `Page.attributions`, `ExploreFeed.attributions` and `Destination.attributions`; the new `Attribution` fields to the domain; `boundary_type` to `BoundaryType` (unknown → `NONE`). `subcategory`, `venue` and the boundary response are not mapped to the domain because no screen uses them.
- `ContractConformanceTest.pinnedContractIsCanonical060` replaces `pinnedContractIsCanonical040`. Counts: 75 app-facing operations (was 74) and 62 JSON response operations in `ResponseDecodingTest` (was 61). `ResponseDecodingTest` maps the boundary attribution and type.

### Attribution UI

- `OpenDataAttribution` (`core/common`): `distinctCredits` lists OpenStreetMap once and de-duplicates other sources by credit text. `linkFor` prefers `attribution_url` for non-OSM sources; OSM always opens openstreetmap.org/copyright. `creditText` always includes "© OpenStreetMap contributors" for OSM entries. `licenceNotice` and `databaseUrl` return the first usable value; only http(s) URLs are accepted. `ROVA_OPEN_DATA_URL` and `openDataUrl()` are unchanged.
- `core/ui`: `VenueDataCredit` uses `distinctCredits`. The new `OpenDataNotice` shows `license_notice` and a `database_url` link.
- Explore: the featured Hidden Gem's credit uses that Hidden Gems page's `attributions`. Search: `attributions` of all loaded pages. Destination: the provenance credit, then other sources (OSM not repeated). The "Place information" dialog lists the credits plus `OpenDataNotice`, and it is offered when a notice or database URL exists. Quiet Nearby: static credit, because `QuietNearbyResponse` has no `attributions`. With no server list, every screen keeps the static "Venue data © OpenStreetMap contributors" line.

New or extended tests:

| Class | Tests | Covers |
|---|---|---|
| `core.network.call.VenuesAndAttributionsTest` | 7 (new) | `bbox` sent as `min_lon,min_lat,max_lon,max_lat` without `lat`/`radius_m`; boundary path, `detail=simplified`, `tolerance_m`, GeoJSON geometry and attribution; point-only boundary has null geometry; page `attributions` with `attribution_url`/`license_notice`/`database_url`; 0.4.0-shaped responses still decode (empty list, `NONE`); unknown `boundary_type` → `NONE`; `DestinationDetail.venue` (64-bit OSM id, localized names) and `attributions` |
| `core.common.attribution.OpenDataAttributionTest` | 9 (+4) | `attribution_url` preference and http-only rule; OSM credit always names the contributors; OSM listed once, order kept; licence notice and database URL selection; `openDataUrl()` still null |
| `core.ui.SourceCreditsTest` | 5 (+3) | One OSM line opening the copyright page next to other sources; `OpenDataNotice` text and database link; nothing shown for non-http URLs |
| `core.data.discovery.DiscoveryRepositoriesTest` | 13 (+1, `attributionsReachTheDomainAndSurviveTheOfflineCopy`) | Explore, search, nearby, Hidden Gems and detail map `attributions` (and detail `boundary_type`); offline copies from the cache keep them |
| `feature.destination.DestinationProvenanceTest` | 6 (+4) | Other sources under the provenance, OSM not repeated, `attribution_url` opened; attributions without provenance; dialog shows the ODbL notice and opens the database URL; no notice adds no "Place information" entry |
| `feature.explore.ExploreViewModelTest` | +1 | Featured gem gets its page's attributions, cleared when access is lost; none sent keeps the static credit |
| `feature.search.SearchViewModelTest` | +1 | Attributions of the first and later pages are merged |

### Modules without test sources (`failOnNoDiscoveredTests`)

- **Cause:** Gradle 9 fails a test task that discovers no tests ("There are test sources present and no filters are applied, but the test task did not discover any tests"). `:core:demo`, `:core:testing` and `:feature:terrain` have no `src/test*` sources, but AGP creates `testDebugUnitTest` for them and Hilt puts generated classes on the test classpath. Reproduced before the fix: all three tasks failed.
- **Fix:** `allowNoTestsWithoutHostTestSources()` in `build-logic/.../RovaBuild.kt`, called by the library and application convention plugins. It sets `failOnNoDiscoveredTests = false` only when a module has no `.kt`/`.java` file under any `src/test*` directory. Modules with host tests keep the Gradle default, so a misconfiguration that runs nothing still fails there. Checked with an init script that prints the property: `false` for `:core:demo`, `:core:testing`, `:feature:terrain`, `:core:model` (no tests, already `NO-SOURCE`); `true` for `:core:common` and `:app:testDemoDebugUnitTest`. No test was removed, filtered or skipped.

### Results (JUnit XML, every test task re-executed with `--rerun`)

| Module | Variant | Tests | Failed | Skipped | Note |
|---|---|---|---|---|---|
| `:app` | testDemoDebugUnitTest | 9 | 0 | 0 |  |
| `:app` | testLiveDebugUnitTest | 9 | 0 | 0 |  |
| `:core:brand` | testDebugUnitTest | 31 | 0 | 0 |  |
| `:core:common` | testDebugUnitTest | 14 | 0 | 0 | was 10 |
| `:core:data` | testDebugUnitTest | 62 | 0 | 0 | was 61 |
| `:core:database` | testDebugUnitTest | 61 | 0 | 0 |  |
| `:core:datastore` | testDebugUnitTest | 11 | 0 | 0 |  |
| `:core:demo` | testDebugUnitTest | 0 | 0 | 0 | no test sources; passes with 0 tests |
| `:core:designsystem` | testDebugUnitTest | 83 | 0 | 0 |  |
| `:core:entitlements` | testDebugUnitTest | 6 | 0 | 0 |  |
| `:core:location` | testDebugUnitTest | 22 | 0 | 0 |  |
| `:core:maps` | testDebugUnitTest | 83 | 0 | 3 |  |
| `:core:navigation` | testDebugUnitTest | 3 | 0 | 0 |  |
| `:core:network` | testDebugUnitTest | 55 | 0 | 0 | was 48 |
| `:core:security` | testDebugUnitTest | 30 | 0 | 0 |  |
| `:core:session` | testDebugUnitTest | 25 | 0 | 0 |  |
| `:core:testing` | testDebugUnitTest | 0 | 0 | 0 | no test sources; passes with 0 tests |
| `:core:ui` | testDebugUnitTest | 9 | 0 | 0 | was 6 |
| `:feature:auth` | testDebugUnitTest | 13 | 0 | 0 |  |
| `:feature:billing` | testDebugUnitTest | 6 | 0 | 0 |  |
| `:feature:creator` | testDebugUnitTest | 11 | 0 | 0 |  |
| `:feature:destination` | testDebugUnitTest | 13 | 0 | 0 | was 9 |
| `:feature:explore` | testDebugUnitTest | 10 | 0 | 0 | was 9 |
| `:feature:footprints` | testDebugUnitTest | 3 | 0 | 0 |  |
| `:feature:hiddengems` | testDebugUnitTest | 14 | 0 | 0 |  |
| `:feature:localawareness` | testDebugUnitTest | 25 | 0 | 0 |  |
| `:feature:notifications` | testDebugUnitTest | 14 | 0 | 0 |  |
| `:feature:offlinemaps` | testDebugUnitTest | 7 | 0 | 0 |  |
| `:feature:onboarding` | testDebugUnitTest | 3 | 0 | 0 |  |
| `:feature:plus` | testDebugUnitTest | 20 | 0 | 0 |  |
| `:feature:profile` | testDebugUnitTest | 14 | 0 | 0 |  |
| `:feature:quietnearby` | testDebugUnitTest | 20 | 0 | 0 |  |
| `:feature:search` | testDebugUnitTest | 8 | 0 | 0 | was 7 |
| `:feature:settings` | testDebugUnitTest | 23 | 0 | 0 |  |
| `:feature:setup` | testDebugUnitTest | 27 | 0 | 0 |  |
| `:feature:support` | testDebugUnitTest | 9 | 0 | 0 |  |
| `:feature:terrain` | testDebugUnitTest | 0 | 0 | 0 | no test sources; passes with 0 tests |
| `:feature:wishlist` | testDebugUnitTest | 8 | 0 | 0 |  |
| **Total** | 38 module/variant runs | **761** | **0** | **3** | was 740 / 0 / 3 |

`:core:model` has no tests (NO-SOURCE). The 3 skipped tests in `:core:maps` are the same ones skipped before B-31. No new skips.

| Command (`sh ./gradlew …`) | Result |
|---|---|
| `--continue testDebugUnitTest --rerun :app:testDemoDebugUnitTest --rerun :app:testLiveDebugUnitTest --rerun :core:network:verifyContractPin --rerun` | BUILD SUCCESSFUL; 38 test tasks executed, 0 failures (table) |
| `:core:network:verifyContractPin` | PASS (0.6.0, `1bbf1742…155aa`) |
| `verifyRoborazziDebug` | PASS: designsystem 32/32 unchanged, brand 4/4 unchanged |
| `verifyExcludedFeatures --rerun` | PASS: "OK: no excluded features or brand misspellings found." |
| `:app:assembleDemoDebug :app:assembleLiveDebug` | BUILD SUCCESSFUL (`app-demo-debug.apk`, `app-live-debug.apk`; live without `config.local.properties`, template defaults) |

Not run: device or emulator checks, calls to a running backend (the demo or live API), Roborazzi goldens for feature screens (none exist), lint.

## 2026-12-25: Contract 0.7.0 (CC-24), Quiet Nearby and Hidden Gems venue credits (Kiro Local)

Changes: `QuietNearbyResponseDto.attributions` → `QuietNearbyResult.attributions`; `QuietNearbyContent.attributions`
(explore feed + quiet-nearby sources, per carousel page) passed to `VenueDataCredit`; `HiddenGemsUiState.attributions`
(page `attributions`, merged over pages, cleared on lock/error) and `VenueDataCredit` on `HiddenGemsRoute`; pin 0.7.0.

| Check | Result |
|---|---|
| `verifyContractPin` | PASS (0.7.0, `5746842f…05429`) |
| `testDebugUnitTest` of `:core:network`, `:core:ui`, `:core:data`, `:feature:hiddengems`, `:feature:quietnearby`, `:feature:explore`, `:feature:search` | 181 tests, 0 failures, 0 skipped (network 56, ui 9, data 62, hiddengems 15, quietnearby 21, explore 10, search 8). New: `VenuesAndAttributionsTest.quietNearbyAttributionsAreMappedAndOptional`, `QuietNearbyViewModelTest` "venue credit combines explore and quiet nearby attributions without duplicates", `HiddenGemsViewModelTest.pageAttributionsFeedTheVenueCreditAndAreClearedWhenLocked` |
| `verifyExcludedFeatures` | PASS |
| `:app:assembleDemoDebug :app:assembleLiveDebug` | BUILD SUCCESSFUL |

Not re-run: unit tests of modules whose code did not change, Roborazzi goldens (no shared component changed; Hidden
Gems and Quiet Nearby have no goldens). Not run: device or emulator checks, a running backend, lint.
Open item found: Hidden Gems cards show the gem photo without a photo credit (CC-20 rule for other screens). Fixed in the next section.

## 2026-12-25: Hidden Gems photo credits (Kiro Local)

Change: `HiddenGemsScreen` shows a gem photo only when it carries a credit (`creditedPhoto()`, same rule as Quiet
Nearby and the destination page), otherwise `PhotoUnavailable`; the front card gets the destination page's photo
credit control (small info button on the photo, top end, opening a dialog with attribution and licence). The back
card follows the same credited-only rule; its credit is reachable once it becomes the front card. No layout or copy
change otherwise; new string `hidden_gems_photo_credit` ("Photo credit", as on the destination page).

| Check | Result |
|---|---|
| `:feature:hiddengems:testDebugUnitTest` | 19 tests, 0 failures, 0 skipped (`HiddenGemsPhotoCreditTest` 4 new: credit lines, uncredited photo never shown, button opens attribution and licence, no credit draws no button; `HiddenGemsViewModelTest` 15) |
| `verifyExcludedFeatures --rerun` | PASS |

Not re-run: other modules (unchanged), Roborazzi goldens (none for Hidden Gems). Not run: device or emulator checks.

