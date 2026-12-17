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

## Not yet run

| Suite | Reason |
|---|---|
| Instrumented tests on `Medium_Phone_API_36.0` | No instrumented tests exist yet. The emulator has not been started. |
| Contract tests | The contract draft and conformance test are in progress (Lane C, Task 4/7). |
| Integration tests against a backend | No staging API is available (A-API-02). |
