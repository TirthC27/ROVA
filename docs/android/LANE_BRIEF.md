# Shared brief for Android lane agents

Owner: Kiro Local coordinator. Every lane agent reads this file before starting. Lane prompts add only their own scope.

## Product and binding sources

- Master brief: `ROVA_UI/KIRO_LOCAL.md`. Binding rules are in `ROVA_UI/ROVA Logo/ROVA_LOGO_AND_BRAND_ASSET_RULES.md`, `ROVA_UI/Mountain Theme/ROVA_MOUNTAIN_THEME_RULES.md` and `ROVA_UI/Onboarding/ROVA_ONBOARDING_DESIGN_RULES.md`.
- **`ROVA_UI/` is READ-ONLY.** Never create, modify, move or delete anything in it. Earlier agents wrote stray files there by mistake (see "Paths" below).
- Screens: `docs/android/SCREEN_INVENTORY.md` and `docs/android/screen-specs/*.md` are the build specs. The reference PNGs in `ROVA_UI/` are visual guides only, never assets or layouts. Look at the PNGs your screens map to.
- Contract: `contracts/openapi.yaml` **0.3.0**. Kiro Cloud owns it and it is read-only, as are `backend/` and `docs/backend/`. Read `docs/HANDOVER_KIRO_LOCAL.md` for demo backend behaviour (demo accounts, simulated payments, map packages, known limitations). Android consumes it through `:core:network` and the `:core:data` repository interfaces.
- Excluded features: no code, flags, routes, strings or stubs. See `docs/android/EXCLUDED_FEATURES_CHECKLIST.md`.
- Brand spelling is exactly "ROVA" and "ROVA Plus". All user-facing text goes in `res/values/strings.xml`.
- Never fabricate content in LIVE mode. Show honest loading, empty, offline, stale, permission-denied, session-expired, not-configured and error states (use `:core:ui` `UiStateContent`). Crowd data that is missing is "unavailable", never "low". Show percentages only when the server sends them.
- Plus covers only Hidden Gems, 3D terrain and crowd predictions, behind `PlusGate`. When access is locked, navigate to `PlusUpgradeRoute(feature.name)`. Use compact popups, never full-screen paywalls.
- Accessibility: 48 dp touch targets, content descriptions, no colour-only state, font scale up to 200 % without clipping, reduced motion respected.

## Architecture you build on

- Modules: features depend only on `:core:*` (enforced by the build). Navigate only through `core/navigation` routes and `RovaNavigator`. Register destinations with a Hilt `@Binds @IntoSet FeatureEntry` in your feature module.
- Shared UI:
  - `:core:designsystem` (`docs/android/COMPONENT_REGISTRY.md`)
  - `:core:brand` (placeholders until masters exist)
  - `:core:ui`: `MainTabHeader(onNotifications, onProfile)` for the three tab roots, `UiStateContent`, `RovaError.toUiState()`
- Data: inject the `:core:data` repository interfaces (`Repositories.kt`), plus `SessionRepository` (`:core:session`), `PlusGate` (`:core:entitlements`), `LocationProvider` and `LocationPermissionController` (`:core:location`), and `RovaMap` and `OfflineRegionManager` (`:core:maps`). The repositories are implemented (network-backed with caching). Write ViewModels against the interfaces and test them with fakes in your own test sources. `EnvironmentRepository` reports demo/live and the demo accounts.
- State: each ViewModel exposes a `StateFlow` of a screen state that uses `UiState`. Collect it with `collectAsStateWithLifecycle`. Use `SavedStateHandle` for process death.
- DEMO and LIVE (ADR-A013, ADR-A415, `docs/android/DEMO_MODE.md`): the demo flavour talks to Kiro Cloud's demo backend (default `http://127.0.0.1:8000` via adb reverse); there is no in-app backend. The same UI and business logic run in both modes. Never branch on the mode in feature code, except for clearly labelled demo affordances that use `Optional<DemoControls>` or `Optional<DemoAccountDirectory>` (empty in LIVE).
- Interfaces owned by other lanes (`Routes.kt`, `Repositories.kt`, `core/model`, `core/common`): do not change them. If you need a change, describe it in your final report and work around it for now.

## Tooling

- Windows PowerShell 5.1. Create and edit files with the file tools.
- **Paths:** always use absolute paths. Never pass relative paths to .NET APIs (`[System.IO.File]::...`). They resolve against the process working directory, which is `ROVA_UI`, and that is how stray files ended up there. Do not reuse PowerShell variables from earlier commands; the shell session may be shared with other agents, so set every variable inside the same command.
- Build only through `<worktree>\android\scripts\gw.ps1 <tasks>`. It caps memory in lane mode and holds a machine-wide build slot (at most 3 builds at once; others wait). Set `$env:ROVA_GRADLE_SLOTS=2` is not needed; just build sparingly. If the call returns without a "gradle exit code" line, poll the newest `%TEMP%\rova-gradle-*.log` until it shows BUILD SUCCESSFUL or BUILD FAILED. `scripts\test-summary.ps1` summarises test results. Never `Start-Process` Gradle and never run `gradlew --stop`.
- Build only your own modules (for example `:feature:explore:testDebugUnitTest`). Lane A is the exception and may compile `:app`. Never run whole-project `build` or `check`.
- RAM (16 GB, shared, about 4 GB free) is tight; disk has about 20 GB free. Never run two full `:app` builds at once. Do not download large files.
- Toolchain: Gradle 9.6, AGP 9.5.3 with built-in Kotlin, Kotlin 2.4.21, compileSdk 37.2, targetSdk 36, minSdk 26, Compose BOM 2026.12.00, Hilt 2.61, Navigation 2.10.2 type-safe routes.

## Documentation (same commit as the code)

- Update only your own rows and sections in shared docs:
  - `docs/DEVELOPMENT_STATUS.md` (your task rows)
  - `docs/INTEGRATION_MATRIX.md` (Android column of your rows only; never the Backend or Integration columns, never INTEGRATED or VERIFIED)
  - `docs/android/TEST_REPORT.md` (a dated section for your lane, with the exact commands and their real results)
  - `docs/ARCHITECTURE_DECISIONS.md` (your ADR range only)
  - `docs/BLOCKERS.md` (Android `A-*` rows only)
- `docs/android/API_CONSUMPTION.md`: add one section per screen you build, using its template.
- `docs/android/NAVIGATION_ROUTES.md`: set the status of routes you implement.
- Status values: NOT_STARTED, IN_PROGRESS, IMPLEMENTED, BLOCKED, READY_FOR_INTEGRATION, INTEGRATED, VERIFIED. Docs must describe what actually exists. Never claim tests you did not run.

## Git

Commit in your lane branch only, with descriptive messages. Do not push, merge into other branches, rebase, or use destructive commands. The coordinator integrates lanes into `android/initial`.
