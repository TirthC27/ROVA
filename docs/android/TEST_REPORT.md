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
| Contract tests | The contract draft and conformance test are in progress (Lane C, Task 4/7). |
| Integration tests against a backend | No staging API is available (A-API-02). |
