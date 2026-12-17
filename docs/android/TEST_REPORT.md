# Android test report

Owner: Kiro Local. This report records only tests that were actually run, with the date, command and result. Planned tests are not listed as passed.

Legend: **PASS**, **FAIL**, **NOT RUN** (with reason).

## 2026-12-17: Task 1 and 2 scaffold

| Command | Scope | Result |
|---|---|---|
| `./scripts/gw.ps1 assembleDebug` | Compiles all 36 modules (app, 15 core, 20 feature) and packages the debug APK | PASS (cold build about 7 min) |
| `./scripts/gw.ps1 :core:navigation:testDebugUnitTest` | `DeepLinksTest`: allowlisted links are accepted, and malformed or foreign links are rejected | PASS |
| `./scripts/gw.ps1 verifyExcludedFeatures` | Targeted excluded-feature and brand spelling check | PASS (`OK: no excluded features or brand misspellings found.`) |
| `./scripts/gw.ps1 help` with a temporary `:feature:support → :feature:wishlist` dependency | Architecture rule | PASS. The build failed as expected with "Module graph rule violated", and the change was reverted. |

## 2026-12-17: Canonical contract pin and demo/live flavours

| Command | Scope | Result |
|---|---|---|
| `Get-FileHash contracts/openapi.yaml` versus `contracts/openapi.sha256` | Canonical contract 0.2.0 integrity | PASS (`dbd8af62…f640` matches) |
| `./scripts/gw.ps1 :app:assembleDemoDebug` | Demo flavour builds with the `:core:demo` module | PASS |
| `./scripts/gw.ps1 :app:assembleDemoDebug :app:assembleLiveDebug` (single invocation) | Both variants | FAIL (D8 `OutOfMemoryError` at `-Xmx2560m`). Fixed by building one variant per run and raising the heap to 3 GB. |
| `./scripts/gw.ps1 :app:assembleLiveDebug verifyExcludedFeatures` | Live flavour plus targeted exclusion check against the canonical contract paths | PASS |
| `./scripts/verify-no-demo.ps1` | No demo variants for staging/release. `:core:demo` absent from liveDebug, liveStaging and liveRelease classpaths. `app-live-debug.apk` scanned. | PASS |

## 2026-12-17: Lane C-contract (typed client for canonical contract 0.2.0)

Branch `android/lane-c-contract`, worktree `C:\Users\chuda\rova-lanes\lane-c-contract`. Every command was run from `android/`. Only `:core:model`, `:core:data` and `:core:network` tasks were built (RAM limit; no app or whole-project build).

| Command | Scope | Result |
|---|---|---|
| `./scripts/gw.ps1 :core:network:verifyContractPin :core:network:compileDebugKotlin` | Pin check plus first compile of the rewritten client | Pin **PASS** (`Contract pin OK.`, sha256 `dbd8af62…f640`, version 0.2.0). Compile **FAIL**: KSP could not resolve `AuthService`, because `/api/v1/**` inside the `Services.kt` header comment opened a nested Kotlin comment. Fixed |
| `./scripts/gw.ps1 :core:network:compileDebugKotlin` | Recompile | **FAIL**: smart cast in `EngagementMappers.kt`. Fixed, then **PASS** |
| `./scripts/gw.ps1 :core:network:testDebugUnitTest` | All `:core:network` JVM tests (see the list below) | **PASS**: 48 tests, 0 failures |
| Same test task with 4 deliberate mismatches (a renamed DTO property, a nullability change, a wrong enum value, a removed Retrofit method), then `--tests "*ContractConformanceTest"` | Conformance test sensitivity | **FAIL as expected**. It reported exactly the 4 problems, including `GET /api/v1/entitlements/keys (getEntitlementKeys)` as missing. The files were restored from copies |
| `./scripts/gw.ps1 :core:network:verifyContractPin` with the pinned sha256 temporarily changed to `00000000…` | Pin check fails on a hash mismatch | **FAIL as expected** (`Pinned sha256 '00000000…' does not match computed 'dbd8af62…'`). `CONTRACT_PIN` restored, `git status` clean for it |
| `./scripts/gw.ps1 :core:data:compileDebugKotlin :core:network:testDebugUnitTest` | Repository interfaces compile; tests | **PASS** |
| `./scripts/gw.ps1 :core:model:compileDebugKotlin :core:data:compileDebugKotlin :core:network:verifyContractPin :core:network:testDebugUnitTest` | Final targeted build | **PASS** |
| `./scripts/gw.ps1 :core:network:testDebugUnitTest --rerun` | Final forced test run | **PASS**: 48 tests, 0 failures, 0 skipped |

`:core:network` test classes (48 tests):

| Class | Tests | Covers |
|---|---|---|
| `contract.ContractConformanceTest` | 4 | Pinned YAML is 0.2.0. Every Retrofit method's verb, path, path/query/header parameters, operationId, `@Idempotent` and client choice exist in the contract. All 65 app-facing operations have a method. Every request/response DTO and every reachable schema (including error bodies) match on property names, required vs default, nullability, types, `$ref`s and enum values |
| `contract.ResponseDecodingTest` | 5 | Contract examples (0.2.0 has none: "decoded 0 response example(s)"). FULL and MINIMAL generated instances of all 54 JSON responses decode (108) and map through the production mappers; the one MINIMAL manifest without a `tiles` asset is refused explicitly. Request DTO round trips. Unknown enum values. Unknown properties |
| `call.ErrorMappingTest` | 8 | Every code in the API_ROUTES.md error catalogue → `RovaError`: 62 status/code pairs, including 429 and four sample `<dependency>_not_configured` codes; `Retry-After`; `field_errors`; FastAPI `detail`; request-id header fallback and client `X-Request-ID`; offline; undecodable body |
| `auth.AuthRefreshTest` | 6 | 401 → refresh → retry; 8 concurrent 401s → exactly 1 refresh; failed refresh → revoked; `session_revoked` → no refresh; rejected retry → revoked; signed-out 401 not retried |
| `http.HeadersAndEnvironmentTest` | 8 | Idempotency-Key and X-Request-ID stable across the auth retry; explicit key kept; distinct keys per call; no key on non-idempotent operations; User-Agent; environment interceptor sees `Authorization`, Idempotency-Key, X-Request-ID and User-Agent and is the last interceptor; DEMO-style 401 refreshed; base client carries no bearer token |
| `call.BaseUrlAndPaginationTest` | 6 | No base URL → `NotConfigured("api")` with 0 requests; host-root and DEMO URL rules; contract paths and enum path/query values; cursor pagination, opaque cursors, freshness, repeated cursor, failure stop |
| `mapper.MapperSemanticsTest` | 8 | Missing crowd → unavailable, never low; no invented percentages; visitors only for observed; requested-but-missing conditions; unverified alternatives; tier-only entitlements and redacted proof; wishlist tombstones; PATCH omission and explicit nulls; location rounding and `bbox` order |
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
| `:core:brand:compileReleaseKotlin -m` | Dry run of the release compile graph | PASS: `verifyBrandAssets` → `preReleaseBuild` → `compileReleaseKotlin` |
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
| `./scripts/gw.ps1 :core:location:testDebugUnitTest` | `LocationPermissionStateMachineTest` (10): NotAsked, precise vs approximate, Denied with rationale, dismissed first dialog, permanent denial persisted across restart, grant from Settings, revocation (refresh and restart), denial after revocation, system grant wins, result helpers. `DeviceLocationProviderTest` (11): fused first, platform fallback when Play services are missing, fail or have no fix, bounded timeout (virtual time), shared timeout across fallback, permission/services checks, approximate request, revocation → PermissionMissing, update-stream fallback and revocation, redacted `toString` | PASS (21 tests) |
| `./scripts/gw.ps1 :core:maps:compileDebugKotlin` | Main sources against MapLibre 13.8.0, Room 2.8.5 (KSP), WorkManager 2.12.0, OkHttp 5.5.1 | PASS |
| `./scripts/gw.ps1 :core:maps:testDebugUnitTest` (first run) | All maps host tests | FAIL (2 of 69): the template's documentation metadata kept `{{…}}` text, and a Windows path was compared inside JSON. Fixed (metadata note stripped; test compares the parsed URL) |
| `./scripts/gw.ps1 :core:maps:testDebugUnitTest :core:maps:compileDebugAndroidTestKotlin` | Host tests after the fix; instrumented test compilation | PASS |
| `./scripts/gw.ps1 :core:location:testDebugUnitTest :core:maps:testDebugUnitTest :core:maps:compileDebugAndroidTestKotlin` | Both modules | PASS: `:core:location` 21 tests, `:core:maps` 70 tests, 0 failed, 0 skipped. Log `%TEMP%\rova-gradle-20261217-213313-981.log` |
| `./scripts/gw.ps1 :core:location:testDebugUnitTest` (final) | After giving the fused provider 60 % of the timeout, so a hanging fused request still leaves time for the platform GPS; new test `a hanging fused request still leaves time for the platform GPS` | PASS: 22 tests, 0 failed |

`:core:maps` host tests (Robolectric SDK 36, MockWebServer, in-memory Room):

| Suite | Tests | Covers |
|---|---|---|
| `PackageDownloaderTest` | 15 | Atomic install with real-byte progress; Range resume from a partial file (`Range: bytes=150000-`); interrupted transfer resumed in the same run; server ignoring Range restarts at zero; checksum mismatch → FAILED, partial deleted, nothing installed; low storage fails before any request; ENOSPC detection; expired URL (403) → manifest refresh → resume at the same offset; pre-expired URL refreshed before the request; no manifest source → `manifest_refresh_unavailable`; new version mid-download → `manifest_changed`; 503 retryable with partial bytes kept; pause mid-transfer keeps partial bytes; update replaces the old version only after install; environment interceptor sees the download request and is last |
| `OfflineRegionManagerTest` | 13 | Duplicate requests → one job; installed version AlreadyPresent; storage pre-check; traversal in manifest rejected; cancel cleanup; cancelling an update keeps the installed version; pause/resume; retry; delete; recovery after process death re-enqueues and sweeps orphans; UPDATE_AVAILABLE; one entry per region; installed package attribution/bounds |
| `OfflineDownloadWorkerTest` | 3 | Worker installs and returns success; 503 → `Result.retry()` then failure after the last attempt; WorkManager unique work (KEEP), network constraint, cancel |
| `OfflinePackageDaoTest` | 7 | Round trip, unique (region, version), conditional transitions, markInstalled, URL refresh by checksum, cascade delete, Flow emissions |
| `ManifestMappingTest` | 7 | Contract 0.2.0 `PackageManifest` mapping, install paths, unknown roles ignored, path traversal, validation rules, terrain manifest fields, and the manifests generated by `devtools/maps/manifest.ps1` (ran against the local data) |
| `MapStyleResolverTest` | 4 | LIVE without style → NotConfigured (no dev fallback); configured URLs; missing offline package → Unavailable; installed package → local-only style |
| `OfflineStyleWriterTest` | 4 | Template → `pmtiles://file://`, bundled glyphs/sprite, no `http(s)` URLs; no glyphs → text layers removed; remote sources dropped; HTML attribution → text |
| `MapGeoJsonTest` | 5 | Distinct shape per crowd level (unknown = ring), pin properties, heat cells skip unusable data, outline wrapping, accuracy radius |
| `MapsHttpTest` | 2 | Environment interceptors are last and see the final request; a demo-style interceptor answers without network |
| `RovaMapLayoutTest` (Compose, fake host) | 10 | Clip changes do not recreate the map host; online ↔ offline reuses one host; content updates; pin taps; location dot only with permission; not-configured state creates no map; offline and online attribution visible; style error shown without remount |

Other checks run:

| Check | Result |
|---|---|
| `devtools/maps/manifest.ps1` | PASS: contract-shaped responses for South Goa (4,825,884 bytes) and Tirthan Valley |
| `devtools/maps/serve.ps1 -Port 8093 -UrlTtlSeconds 5` (Python server) + `curl.exe` | PASS: manifest 200; `Range: bytes=100-199` → 206 `bytes 100-199/4825884`; same URL after expiry → 403; style 200; glyph PBF 200; PMTiles magic bytes; unknown region manifest → 404 |
| MapLibre 13.8.0 AAR (`javap`, native string scan) | `HttpRequestUtil.setOkHttpClient(Call.Factory)` present; `PMTilesFileSource` present; no terrain API |

| Not run | Reason |
|---|---|
| `OfflineRenderInstrumentedTest` (`:core:maps:connectedDebugAndroidTest`) | NOT RUN: compiles; needs an emulator and a local extract copied to `core/maps/src/androidTest/assets/offline-test/south-goa.pmtiles` (gitignored) |
| On-device location (fused/GPS, airplane mode) | NOT RUN: no emulator session in this lane |
| `:core:maps:lintDebug`, `verifyExcludedFeatures`, app builds | NOT RUN: RAM limits; lanes build only their own modules |

## Not yet run

| Suite | Reason |
|---|---|
| Instrumented tests on `Medium_Phone_API_36.0` | No instrumented tests exist yet. The emulator has not been started. |
| Contract tests against a running backend or the demo backend | The JVM conformance and MockWebServer tests pass (Lane C-contract, above). No request has reached a real or demo backend yet. |
| Integration tests against a backend | No staging API is available (A-API-02). |
| Design-system and brand components on a device (TalkBack, real font scaling, animator settings) | Lane B ran JVM tests only; no feature screen uses the components yet. |
| Brand goldens with the real masters | The masters do not exist (A-BRAND-01). |
