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

## 2026-12-17: Lane Demo (D1, `:core:demo`)

The tests ran on the host JVM with Robolectric 4.18.1 (SDK 36), using the real demo backend: router, handlers, in-memory Room database, bundled seed and map assets, and the OkHttp interceptor. No emulator or backend was used, and no `:app` build was run by this lane.

| Command | Scope | Result |
|---|---|---|
| `devtools\maps\tools\pmtiles.exe extract https://build.protomaps.com/20261217.pmtiles north-goa-20261217-z15.pmtiles.tmp --bbox=73.70,15.45,74.00,15.80 --maxzoom=15 --download-threads=4` (Lane D's CLI, output in the gitignored `devtools/maps/data/tiles/`) | North Goa extract | PASS. 45 requests, 7.6 MB transferred, archive 7,341,151 bytes, SHA-256 `4c128cf7…11ec` |
| `pmtiles.exe verify north-goa-20261217-z15.pmtiles` | Archive integrity | PASS (PMTiles v3, mvt, z0–15, 1,321 addressed tiles) |
| `./scripts/gw.ps1 :core:demo:compileDebugKotlin` | Main sources, KSP (Room, Hilt) | PASS (2 warnings, since fixed) |
| `./scripts/gw.ps1 :core:demo:testDebugUnitTest` (first run) | 33 tests | FAIL, 5 of 33. 4 tests failed because `javax.crypto.Mac` fails JCE provider verification inside Robolectric on Oracle JDK 21. 1 test failed because a reseed over an existing file did not reset AUTOINCREMENT ledger ids. Fixed with HMAC-SHA256 on `MessageDigest` and `DELETE FROM sqlite_sequence` in the seeder. |
| `./scripts/gw.ps1 :core:demo:testDebugUnitTest` | 33 tests | PASS |
| `./scripts/gw.ps1 :core:demo:prepareDemoMapAssets` with the North Goa extract temporarily renamed | Missing-data guard | PASS. The build failed as intended with "Demo map data is missing (ADR-A014)…" and the `pmtiles extract` commands. The file was restored. |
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
- `DemoProvidersTest` (5 tests): simulated product prices (₹499.00, $5.00, ₹100.00); the purchase dialog title, Confirm emitting `Purchased` with a `demo-purchase-` token and quantity, and Cancel; simulated location on by default, persisted, delegating or `Unavailable`; demo accounts signing in without credentials.

## Not yet run

| Suite | Reason |
|---|---|
| Instrumented tests on `Medium_Phone_API_36.0` | No instrumented tests exist yet. The emulator has not been started. |
| Contract tests | The contract draft and conformance test are in progress (Lane C, Task 4/7). |
| Integration tests against a backend | No staging API is available (A-API-02). |
