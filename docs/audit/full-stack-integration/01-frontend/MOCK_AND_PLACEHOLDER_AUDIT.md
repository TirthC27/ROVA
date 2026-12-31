# Mock and placeholder audit (Agent A)

Snapshot `21b66d1`. Method: source search of `android/**/src/main` and the flavour source sets for hard-coded places, names, numbers, preview fixtures, empty handlers and uncalled code.

## Result

No production screen is filled from in-app sample data. All repositories bound in `core/data/.../di/DataModule.kt` call the network; demo and live use the same bindings. No `@Preview` functions or sample-data objects exist in main source sets, and no hard-coded destination, username, crowd level, distance or price was found. Unavailable crowd data maps to "unavailable", never to "low" (`core/model/.../Crowd.kt:101-140`).

The problems are placeholders, missing handlers and unwired code.

## Demo-only substitutes (legitimate, not in live builds)

| Item | Location | Note |
|---|---|---|
| Demo sign-in accounts | `core/demo/accounts` | Accounts come from the demo server |
| Simulated billing | `core/demo/billing/SimulatedBillingChannel.kt` | `demoImplementation` only |
| Fixed location (Palolem Beach, 15.00889, 74.02278) | `core/demo/location/DemoLocationProvider.kt` | Labelled "Simulated" on Explore, Quiet Nearby, Footprints, Local Awareness |
| Bundled Goa photos | `app/src/demo/assets/nearby` with `CREDITS.txt` | Used when a Commons file name matches. The substitution code (`core/ui/.../DestinationImage.kt`, `QuietNearbyScreen.kt:576`) also ships in live, where the folder is absent |
| Wording rewrite | `core/designsystem/.../DisplayCopy.kt` | Removes "(demo)" and "simulated" in demo builds (FINDING-525) |

## Placeholders and interim values in production code

| Item | Location | Effect | Finding |
|---|---|---|---|
| `pending-b13` consent policy version | setup, settings, local awareness, footprints | Sent to the server | 503 |
| Terms and Privacy labels without a handler | `SignInScreen.kt:128` | Dead controls | 502 |
| `LiveUnconfiguredBillingChannel` | `app/src/live` | No purchases | 507 |
| `updatePhoto` returns NotConfigured | `AccountRepositories.kt` | Uncalled; no photo UI | |
| Interim Quiet Nearby hero (A-INV-12) | `QuietNearbyViewModel.kt:215` | First favourite stands in for a reference place | 511 |
| Application ID `com.rova.app` | `app/build.gradle.kts` | Must be final before Play upload | 509 |
| Empty `feature/terrain` module; `TerrainRoute` unregistered | | No 3D terrain | 506 |
| Live config values empty by default | `app/build.gradle.kts`, `config.template.properties` | NotConfigured states | 509 |
| Trip Pass minimum 3 days when server omits it | `PlusViewModels.kt` | Client default | |
| Forecast disclaimer default text | `CrowdDtos.kt` | Used if server omits it | |

## Static copy that restates server rules (can drift)

| Text | Location |
|---|---|
| "Earn 1 ROVA Point per approved Footprint", "10 ROVA Points per verified referral" | `feature/explore/res/values/strings.xml:12,14` |
| "1 point per footprint · 10 per referral", "Up to 25 pages" | `RewardCatalogue.kt:102,116` |
| "1 FP per footprint" | `FootprintScreens.kt:289` |

## Static resources (legitimate)

Brand marks, onboarding and header artwork, 40 stickers (`core/ui/.../Stickers.kt`), reward product images keyed by server code, theme tokens. The Explore hero shows artwork, not a fake destination, when there is no entitled Hidden Gem.

## Controls or code paths that do nothing

| Item | Evidence |
|---|---|
| `ExploreActions.onDestination`, `onNotifications`; `QuietNearbyActions.onNotifications`; Offline library `onNotifications` | declared and passed, never invoked |
| `ExploreHome.sections` | built, never rendered (510) |
| `AppShellViewModel.showDemoRibbon` | never collected (525) |
| `SetupPermissionsViewModel.setCrowdContribution` | no control calls it (537) |
| `DataSync.start`, `DataSync.onSignedIn` | no caller (517) |
| `accountPreferences`, `registerPushToken`, `unregisterPushToken`, `applyReferralCode`, `communitySummary`, `terrainManifest`, `conditionsIn`, `heatmap`, `observeUnreadCount` | repository methods with no UI or app caller |
| `flagFootprint`, `getTypicalWeek`, `getDestinationBoundary`, `getPhoto`, `downloadMapFile` | Retrofit operations with no caller |
| `CrowdDisplay.simulated`, `CrowdFacts.simulated` | computed, never rendered |
| Help topics | rows look like list items but have no action |

## Server data ignored by Android

- `ExploreResponse.sections[key=discover]` items (510).
- `Me.preferences` (518).
- `CrowdCondition.typical` is used; the typical-week endpoint is not.
