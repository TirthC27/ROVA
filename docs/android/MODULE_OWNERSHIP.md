# Module ownership and parallel lanes

Owner: Kiro Local. Each lane owns its modules. Shared files change only through their owner, in small and frequent commits: `android/settings.gradle.kts`, `android/gradle/libs.versions.toml`, `core/navigation` route contracts and the contract pin.

| Lane | Tasks | Owns |
|---|---|---|
| A Platform | 1, 2, 12 | `app`, `build-logic`, `core/navigation`, `core/common`, `settings.gradle.kts`, version catalog |
| B Design/Brand | 3, 5, 6 | `core/designsystem`, `core/brand`, `docs/android/SCREEN_INVENTORY.md`, `docs/android/COMPONENT_REGISTRY.md` |
| C Data/Contract | 4, 7, 8, 11, 33 | `android/contract/`, `core/network`, `core/database`, `core/datastore`, `core/security`, `core/session`, `core/entitlements`, `core/data`, `docs/android/API_CONSUMPTION.md`, `docs/android/CONTRACT_COORDINATION.md`, `docs/android/LOCAL_DATA_AND_CACHING.md` |
| D Location/Maps | 9, 10, 23, 24, 25 | `core/location`, `core/maps`, `feature/offlinemaps`, `feature/terrain`, `android/devtools/maps` |
| E Onboarding/Auth | 13, 14, 15 | `feature/onboarding`, `feature/auth`, `feature/setup` |
| F Explore | 16–19 | `feature/explore`, `feature/localawareness`, `feature/search`, `feature/footprints` |
| G Crowds/Destinations | 20–22 | `feature/destination`, `feature/quietnearby` |
| H Profile | 26–28 | `feature/profile`, `feature/wishlist`, `feature/settings`, `feature/support`, `feature/notifications` |
| I Monetization | 29–31 | `feature/plus`, `feature/billing`, `feature/hiddengems`, `feature/creator` |
| Demo | D1 | `core/demo` (demo backend, Goa seed, test accounts, simulated billing/location, reset), `docs/android/DEMO_MODE.md` dataset section |
| J Quality/Security | 32, 34, 35 | `core/testing` (shared test utilities), lint/CI configuration, `docs/android/TEST_REPORT.md` |

## Dependency rules (enforced by the build)

- `feature/*` depends only on `core/*`.
- `core/testing` appears only in `debug*`, `test*` and `androidTest*` configurations.
- `core/demo` appears only in `:app` demo-flavour configurations (ADR-A013).
- Environment-specific bindings: live implementations are bound in `app/src/live`, demo implementations in `core/demo`. Shared modules bind only environment-independent classes.
- Cross-feature navigation goes through `core/navigation` routes and `RovaNavigator`.

## Shared documents

Lanes edit only their own sections of the shared docs (`docs/*.md`, `docs/android/*.md`). Each section is headed by feature or module. Documentation is committed together with the code it describes.

## Machine constraint on parallelism

The development laptop has about 1.4 GB of free RAM while a browser runs. Lanes write code in parallel and compile only the modules they own (for example `./scripts/gw.ps1 :feature:explore:testDebugUnitTest`). Full-app integration builds run between batches. See `ENVIRONMENT_SETUP.md`.
