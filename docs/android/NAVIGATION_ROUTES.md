# Navigation routes and deep links

Owner: Kiro Local (Lane A owns `core/navigation`). The source of truth is `android/core/navigation/src/main/kotlin/com/rova/core/navigation/Routes.kt` and `DeepLinks.kt`. Update this file in the same commit as any route change.

Routes are type-safe `@Serializable` Navigation Compose destinations. Features register their routes through a Hilt `@IntoSet FeatureEntry` and navigate by emitting routes through `RovaNavigator`. Features never import other features.

Status values: `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED`, `BLOCKED`, `READY_FOR_INTEGRATION`, `INTEGRATED`, `VERIFIED`.

Auth column: **Public** means no account is needed. **Account** means a ROVA session is needed. **Plus** means Account plus the server entitlement named.

## App structure

- Start gate (`StartRoute`) reads persisted state and routes to intro, sign-in, setup or main.
- Main has three bottom tabs, as in the approved main screen references: **Explore**, **Quiet Nearby** and **Offline** (`OfflineMapsRoute`). There is no Group tab. The Offline Maps README mentions one, but `KIRO_LOCAL.md` excludes it.
- Profile is reached from the avatar in the main header, and notifications from the bell in the main header, as in the main screen references.
- Plus upgrade, plans and Trip Pass are compact dialog destinations, never full-screen paywalls.

## Route table

| Route | Arguments | Owner module | Reached from | Leads to | Auth | Status |
|---|---|---|---|---|---|---|
| `StartRoute` | none | app | Launch | Intro / SignIn / Setup* / Explore | Public | IMPLEMENTED |
| `IntroRoute` | none | feature/onboarding | Start (first launch), Settings (replay) | SignIn (Next on page 3, or Skip) | Public | IMPLEMENTED |
| `SignInRoute` | none | feature/auth | Intro, session expired, Settings logout | SetupName (first run) / Explore (returning) | Public | IMPLEMENTED |
| `SetupNameRoute` | none | feature/setup | SignIn (first run), start gate | SetupTheme; Back exits the app (no earlier in-flow destination) | Account | IMPLEMENTED (Agent 1 batch 2) |
| `SetupThemeRoute` | none | feature/setup | SetupName | SetupPermissions; Back to SetupName | Account | IMPLEMENTED (Agent 1 batch 2) |
| `SetupPermissionsRoute` | none | feature/setup | SetupTheme | Explore (replaces the stack); Back to SetupTheme | Account | IMPLEMENTED (Agent 1 batch 2) |
| `ExploreRoute` (tab) | none | feature/explore | Bottom bar, Setup done | Search, LocalAwareness, CommunityFootprints, HiddenGems, Destination, CreatorProgram, Notifications, Profile | Public | IMPLEMENTED (Agent 2, `android/lane-features`; not yet in `:app`) |
| `QuietNearbyRoute` (tab) | none | feature/quietnearby | Bottom bar | Destination, CrowdInsights, MapDiscovery, PlusUpgrade(CROWD_PREDICTIONS), Wishlist | Public | IMPLEMENTED (Agent 2, `android/lane-features`; 13 ViewModel tests pass, not built into `:app`) |
| `OfflineMapsRoute` (tab) | none | feature/offlinemaps | Bottom bar | OfflineSearch, OfflineViewer, OfflineStorage, Terrain | Public | IMPLEMENTED (library, Agent 1 batch 3) |
| `SearchRoute` | `purpose`: `destination` \| `area` | feature/search | Explore, area pickers | Destination, or back with a manual area set | Public | IMPLEMENTED (Agent 2, `android/lane-features`; not yet in `:app`) |
| `LocalAwarenessRoute` | `placeId?` (contract `PlaceRef`) | feature/localawareness | Explore | LocalAwarenessDetail, Search (area), SignIn | Public (no limit, A-LA-01; voting and posting need Account) | IMPLEMENTED (Agent 1 batch 4) |
| `LocalAwarenessDetailRoute` (full-screen dialog) | `reportId` | feature/localawareness | LocalAwareness, notification | none (back), SignIn | Public (vote, report, delete need Account) | IMPLEMENTED (Agent 1 batch 4; cold deep link shows not found, CC-21) |
| `CommunityFootprintsRoute` | none | feature/footprints | Explore | CommunityFootprintDetail, LeaveFootprint, PointsWallet | Public (leaving one needs Account) | NOT_STARTED |
| `CommunityFootprintDetailRoute` | `footprintId` | feature/footprints | CommunityFootprints | Destination | Public | NOT_STARTED |
| `LeaveFootprintRoute` | `destinationId?` | feature/footprints | CommunityFootprints, Destination | back | Account | NOT_STARTED |
| `PointsWalletRoute` | none | feature/footprints | CommunityFootprints, Profile | none (redemption not built, B-20) | Account | NOT_STARTED |
| `HiddenGemsRoute` | none | feature/hiddengems | Explore | Destination (gems are `DestinationSummary` items), PlusUpgrade(HIDDEN_GEMS) | Plus: HIDDEN_GEMS | IMPLEMENTED |
| `DestinationRoute` | `destinationId` | feature/destination | Explore, Search, QuietNearby, MapDiscovery, Wishlist, notification | CrowdInsights, MapDiscovery, LeaveFootprint, external navigation intent | Public (wishlist toggle needs Account) | IMPLEMENTED (Agent 2, `android/lane-features`; 7 ViewModel tests pass, not built into `:app`) |
| `CrowdInsightsRoute` | `destinationId` | feature/quietnearby | Destination, QuietNearby, notification | PlusUpgrade(CROWD_PREDICTIONS) | Public (predictions are Plus) | IMPLEMENTED (Agent 2; `dialog` destination drawn as a bottom sheet; 7 ViewModel tests pass, not built into `:app`) |
| `MapDiscoveryRoute` | `focusDestinationId?`, `regionId?` | feature/destination | "View on Map" everywhere | Destination | Public | NOT_STARTED |
| `OfflineSearchRoute` | none | feature/offlinemaps | OfflineMaps | OfflineRegion | Public | IMPLEMENTED |
| `OfflineRegionRoute` | `regionId?` (null = select an area on the map; also hosts download progress without remounting the map) | feature/offlinemaps | OfflineSearch | OfflineMaps (download starts) | Public (download needs Account if the server requires it) | IMPLEMENTED (regionId = null shows a link to search; map tap selection not built) |
| `OfflineViewerRoute` | `regionId` | feature/offlinemaps | OfflineMaps library | Terrain | Public, works offline | IMPLEMENTED |
| `OfflineStorageRoute` | none | feature/offlinemaps | OfflineMaps, Settings | back | Public | IMPLEMENTED |
| `TerrainRoute` | `regionId?` | feature/terrain | OfflineViewer, OfflineMaps | PlusUpgrade(TERRAIN_3D) | Plus: TERRAIN_3D | NOT_STARTED |
| `ProfileRoute` | none | feature/profile | Main header avatar | EditProfile, MyFootprints, Wishlist, Notifications, Settings, HelpSupport, PlusPlans, CreatorProgram, PointsWallet | Account | IMPLEMENTED (Agent 2 batch 3) |
| `EditProfileRoute` | none | feature/profile | Profile | back | Account | IMPLEMENTED (Agent 2 batch 3) |
| `MyFootprintsRoute` | none | feature/footprints | Profile | CommunityFootprintDetail | Account | NOT_STARTED |
| `WishlistRoute` | none | feature/wishlist | Profile, QuietNearby (saved places) | Destination | Account | IMPLEMENTED (Agent 2 batch 3) |
| `NotificationsRoute` | none | feature/notifications | Main header bell, deep link | validated deep-link targets, NotificationPreferences | Account | IMPLEMENTED (Agent 2 batch 3) |
| `NotificationPreferencesRoute` | none | feature/notifications | Notifications, Settings | back | Account | IMPLEMENTED (Agent 2 batch 3) |
| `SettingsRoute` | none | feature/settings | Profile | Privacy, OpenDataLicences, Intro (replay), OfflineStorage, NotificationPreferences, SignIn (after logout) | Account | IMPLEMENTED (Agent 2 batch 3) |
| `PrivacyRoute` | none | feature/settings | Settings | back | Account | IMPLEMENTED (Agent 2 batch 3) |
| `OpenDataLicencesRoute` | none | feature/settings | Settings "Open data & licences" (About section) | OSM copyright, ODbL and timezone-boundary-builder pages in the browser; ROVA open-data URL once `OpenDataAttribution.ROVA_OPEN_DATA_URL` is set ("Publication pending" while empty) | Public (reached through Settings) | IMPLEMENTED (B-31, 2026-12-25) |
| `HelpSupportRoute` | none | feature/support | Profile | email intent (configured address only) | Public | IMPLEMENTED (Agent 2 batch 3) |
| `PlusUpgradeRoute` (dialog) | `feature`: a PlusFeature name | feature/plus | Any locked Plus entry point | PlusPlans, TripPass | Account | IMPLEMENTED |
| `PlusPlansRoute` (dialog) | none | feature/plus | PlusUpgrade, Profile banner | Play purchase flow (feature/billing) | Account | IMPLEMENTED |
| `TripPassRoute` (dialog) | none | feature/plus | PlusUpgrade, PlusPlans | Play purchase flow (feature/billing) | Account | IMPLEMENTED |
| `SubscriptionRoute` (dialog) | none | feature/billing | Settings "Manage subscription", Profile Plus banner (Plus users) | Store subscription management | Account | IMPLEMENTED |
| `CreatorProgramRoute` | none | feature/creator | Explore referral card, Profile | CreatorApplication, CreatorDashboard | Account | IMPLEMENTED |
| `CreatorApplicationRoute` (dialog) | none | feature/creator | CreatorProgram | CreatorDashboard (pending) | Account | IMPLEMENTED |
| `CreatorDashboardRoute` | none | feature/creator | CreatorProgram, deep link | back | Account | IMPLEMENTED |
| `DebugComponentCatalogRoute` | none | core/designsystem (debug source set) | Debug diagnostics | none | Debug builds only | NOT_STARTED |
| `DebugDiagnosticsRoute` | none | app (debug source set) | Debug launcher shortcut | Debug component catalog | Debug builds only | NOT_STARTED |

## Transitions

- **Tabs:** switching tabs saves and restores each tab's back stack (`popUpTo(start){saveState}`, `restoreState`, `launchSingleTop`). The bottom bar shows only on the three tab roots.
- **Flow roots:** sign-in, setup completion, logout and session expiry call `RovaNavigator.replaceAll(...)`, so Back cannot return into a finished flow.
- **Dialogs:** Plus dialogs pop back to the screen that opened them. After a purchase is verified, entitlements refresh and the locked screen re-evaluates its access.
- **Motion:** page transitions take 200–350 ms. With reduced motion, transitions are plain fades with no slides.

## Deep links (allowlist)

Source: `DeepLinks.parse`. The forms match the backend's notification allow-list exactly (`docs/backend/API_ROUTES.md#deep-links`). The Android-only forms used earlier (`rova://destination/{id}`, `rova://crowd-insights/{id}`, `rova://offline-maps`, `rova://creator/dashboard`) were dropped on 2026-12-17 so that server-sent links open (A-INV-10).

The parser accepts only the `rova` scheme. It rejects queries, fragments, user-info, ports, unknown hosts, extra path segments and IDs that are not 1â€“64 characters of `[A-Za-z0-9-]`. Unit tests: `DeepLinksTest`.

| Link | Route | Status |
|---|---|---|
| `rova://destinations/{id}` | `DestinationRoute` | IMPLEMENTED (parser; Activity intent filter in Task 12) |
| `rova://quiet-nearby` | `QuietNearbyRoute` | IMPLEMENTED (parser) |
| `rova://notifications` | `NotificationsRoute` | IMPLEMENTED (parser) |
| `rova://plus` | `PlusPlansRoute` | IMPLEMENTED (parser) |
| `rova://creator` | `CreatorDashboardRoute` | IMPLEMENTED (parser) |
| `rova://maps/regions/{id}` | `OfflineRegionRoute` | IMPLEMENTED (parser) |
| `rova://local-awareness/{id}` | `LocalAwarenessDetailRoute` | IMPLEMENTED (parser). A cold start cannot fetch one tip yet (CC-21). |
| `rova://footprints/{id}` | `CommunityFootprintDetailRoute` | IMPLEMENTED (parser). A cold start cannot fetch one footprint yet (CC-22). |

Verified https App Links and referral links need an owner-approved domain (A-LINK-01).
