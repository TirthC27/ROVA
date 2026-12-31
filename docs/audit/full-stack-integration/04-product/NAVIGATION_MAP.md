# Navigation map (Agent D)

Snapshot `21b66d1`. Read from `core/navigation`, every `*FeatureEntry.kt`, the app shell and each navigate call. Not run.

Paths below are under `android/`.

## Shell

- `NavHost` starts at `StartRoute`; each feature registers its destinations (`app/src/main/kotlin/com/rova/app/ui/RovaAppShell.kt:153-161`).
- Bottom bar: **Explore**, **Quiet Nearby**, **Offline Maps**, shown on those three roots only (`RovaAppShell.kt:86,193-216`). Tab switches save and restore each tab's stack.
- Navigating to an unregistered route shows a "not available" snackbar instead of crashing (`RovaAppShell.kt:230-237`).
- Global offline banner on all non-full-bleed screens; session expiry returns to sign-in.

## Graph

```
Start ─┬─ SignIn ─┬─ Intro ── SetupName ── SetupTheme ── SetupPermissions ── Explore
       ├─ Intro   └─ SetupName / Explore
       ├─ SetupName
       └─ Explore

Explore ── Profile (avatar)
        ── Search(area) (place icon)
        ── Search(destination) ── Destination
        ── HiddenGems (hero, Plus) ── Destination        [deferred]
        ── PlusUpgrade (hero, free)
        ── LocalAwareness ── LocalAwarenessDetail (dialog); post-tip sheet; Search(area)
        ── CommunityFootprints ── FootprintDetail ── Destination
        │                      ── LeaveFootprint
        │                      ── PointsWallet ── points ledger (in-screen)
        │                      ── Search(area)
        ── CreatorProgram ── CreatorApplication (dialog)
                          ── CreatorDashboard

QuietNearby ── Profile
            ── Search(area)
            ── Destination (hero, alternative, favourite)
            ── CrowdInsights (sheet) ── PlusUpgrade
            ── MapDiscovery ── Destination
            ── external maps app

Destination ── MapDiscovery
            ── CrowdInsights
            ── LeaveFootprint
            ── Destination (related)
            ── external maps app

OfflineMaps ── Profile
            ── OfflineSearch ── OfflineRegion ── OfflineViewer ── route preview (in-screen)
            │                                                  ── PlusUpgrade (3D terrain)
            ── OfflineStorage ── OfflineViewer

Profile ── EditProfile
        ── MyFootprints
        ── Wishlist ── Destination | Explore tab
        ── Notifications ── NotificationPreferences | deep-link target
        ── Settings ── NotificationPreferences, system location settings, Privacy,
        │             OfflineStorage, Intro (replay), Subscription or PlusPlans,
        │             Privacy (delete account), SignIn (sign out), OpenDataLicences
        ── HelpSupport ── email app
        ── PlusPlans
        ── SignIn (sign out)

PlusUpgrade ── PlusPlans | TripPass | SignIn
PlusPlans ── TripPass | SignIn
Subscription ── PlusPlans | store page
```

Sign-in prompts from Destination, Quiet Nearby, Local Awareness, Footprints, Hidden Gems and Offline Region push `SignInRoute`. Because the start gate requires a session, they appear only after a session ends.

## Deep links (`core/navigation/src/main/kotlin/com/rova/core/navigation/DeepLinks.kt:25-54`)

| Link | Target | Note |
|---|---|---|
| `rova://destinations/{id}` | Destination | Emitted by crowd alerts |
| `rova://quiet-nearby` | Quiet Nearby | |
| `rova://notifications` | Notifications | |
| `rova://plus` | Plus plans dialog | |
| `rova://creator` | Creator dashboard (redirects non-creators) | Emitted by creator notifications |
| `rova://maps/regions/{id}` | Offline region | |
| `rova://local-awareness/{id}` | Tip dialog | Cache only (FINDING-2014) |
| `rova://footprints/{id}` | Footprint detail | Cache only (FINDING-2014) |

Links wait until the user is past sign-in and setup. Unknown forms, queries and fragments are rejected. There are no https App Links.

## Orphaned and inaccessible

Every registered destination has at least one inbound navigation call. The orphans are declarations and code without UI.

| Item | Evidence | State |
|---|---|---|
| `TerrainRoute` (SCREEN-025) | `Routes.kt:88`; `feature/terrain` holds only `build.gradle.kts` | Declared, never registered or navigated (FINDING-2000) |
| `DebugComponentCatalogRoute`, `DebugDiagnosticsRoute` (SCREEN-043, 044) | `Routes.kt:135-137` | Declared, no destination. No user impact |
| `OfflineRegionRoute(regionId = null)` ("select on map") | `OfflineMapsViewModels.kt:221-228` | Not built; redirects to search. No caller passes null |
| `MapDiscoveryRoute(regionId)` | `Routes.kt:72-75` | No caller passes `regionId` |
| `ExploreActions.onDestination`, `onNotifications`; `onNotifications` on Quiet Nearby and Offline Maps | `ExploreScreen.kt:84-94` | Wired but never invoked; follows the owner's no-bell rule |
| Referral-code entry | `PlusRepositories.kt:174` | Repository only (FINDING-2002) |
| Footprint report | `Services.kt:434` | API declaration only (FINDING-2006) |
| Push token registration | `CachedNotificationRepository.kt:172` | Repository only (FINDING-2007) |
| Clearing the manual area | `SearchViewModel.kt:139-148` | No UI (FINDING-2004) |
