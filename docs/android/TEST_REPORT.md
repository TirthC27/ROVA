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

## Not yet run

| Suite | Reason |
|---|---|
| Instrumented tests on `Medium_Phone_API_36.0` | No instrumented tests exist yet. The emulator has not been started. |
| Contract tests | The contract draft and conformance test are in progress (Lane C, Task 4/7). |
| Integration tests against a backend | No staging API is available (A-API-02). |
| Design-system and brand components on a device (TalkBack, real font scaling, animator settings) | Lane B ran JVM tests only; no feature screen uses the components yet. |
| Brand goldens with the real masters | The masters do not exist (A-BRAND-01). |
