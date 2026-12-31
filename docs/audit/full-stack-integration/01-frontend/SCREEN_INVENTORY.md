# Android screen inventory (Agent A)

Snapshot `21b66d1`. Static analysis only; no screen was rendered (no Android SDK).

Navigation is one Compose `NavHost` in `android/app/src/main/kotlin/com/rova/app/ui/RovaAppShell.kt:80`. Feature modules register routes through a `Set<FeatureEntry>`. The bottom bar has three tabs (Explore, Quiet Nearby, Offline Maps) and shows only on those roots. The start gate (`AppShellViewModel.kt:127`) sends every signed-out user to sign-in; there is no guest mode.

State codes: **L** loading, **E** empty, **O** offline, **ER** error, **S** stale banner, **PTR** pull to refresh, **PD** permission or area required, **SX** session expired.

## Registered destinations

| ID | Route (type) | Reached from | Data (ViewModel) | States handled | Notes |
|---|---|---|---|---|---|
| SCREEN-001 | StartRoute | launch | AppShellViewModel: session, onboarding, `/me`, `/environment` | splash only | 2 s waits for profile |
| SCREEN-002 | IntroRoute | after sign-in; Settings "replay intro" | IntroViewModel | static, 3 pages | |
| SCREEN-003 | SignInRoute | gate, logout, expiry | SignInViewModel | busy, offline, rejected, not configured | Terms and Privacy are plain text (FINDING-502) |
| SCREEN-004 | SetupNameRoute | new account | SetupNameViewModel, `PATCH /me` | saving, offline, field error | draft in SavedStateHandle |
| SCREEN-005 | SetupThemeRoute | setup | SetupThemeViewModel | continuing | local first |
| SCREEN-006 | SetupPermissionsRoute | setup | SetupPermissionsViewModel | granted, approximate, denied, settings | location and notification prompts; no consent control (FINDING-537) |
| SCREEN-007 | ExploreRoute (tab) | gate, bottom bar | ExploreViewModel: `/explore`, `/explore/hidden-gems` (Plus) | L, O, ER, S, PTR, PD | hero plus 3 cards; no destination list (FINDING-510) |
| SCREEN-008 | QuietNearbyRoute (tab) | bottom bar, `rova://quiet-nearby` | QuietNearbyViewModel | L, E, O, ER, PTR, PD, sign-in prompt, alternatives unavailable/none | pager of up to 3 heroes |
| SCREEN-009 | OfflineMapsRoute (tab) | bottom bar | OfflineLibraryViewModel: local package DB | E, notices | works offline |
| SCREEN-010 | SearchRoute(purpose) | Explore, area pickers | SearchViewModel `/search` | idle, L, E, O, ER, load more | no retry (FINDING-529) |
| SCREEN-011 | LocalAwarenessRoute(placeId) | Explore card | LocalAwarenessViewModel | L, E, O, ER, S, PD | category filter; no PTR |
| SCREEN-012 | LocalAwarenessDetailRoute (dialog) | tip card, deep link | LocalAwarenessDetailViewModel | L, ER, not found | no server GET by id (FINDING-526) |
| SCREEN-013 | CommunityFootprintsRoute | Explore card | CommunityFootprintsViewModel, wallet | L, E, O, ER, PD | sort; no PTR |
| SCREEN-014 | CommunityFootprintDetailRoute | card, deep link | CommunityFootprintDetailViewModel | L, ER | anonymous; no report action (FINDING-539) |
| SCREEN-015 | LeaveFootprintRoute | footprints, destination | LeaveFootprintViewModel | L, E, PD, consent prompt, submitting | needs a fix with accuracy of 200 m or better |
| SCREEN-016 | PointsWalletRoute | footprints | PointsWalletViewModel, RewardViewModel | L, ER, SX | full bleed; rewards catalogue |
| SCREEN-017 | HiddenGemsRoute | Explore hero (Plus) | HiddenGemsViewModel | L, E, O, ER, locked, PD | **FEAT-011, deferred** |
| SCREEN-018 | DestinationRoute(id) | search, Quiet Nearby, wishlist, footprints, map, related, deep link | DestinationViewModel | L, ER, O with cache, S | observes cache then refreshes |
| SCREEN-019 | CrowdInsightsRoute (dialog sheet) | destination, Quiet Nearby | CrowdInsightsViewModel | L, locked, offline, expired entitlement, unavailable reason | requests `fetch=demand` |
| SCREEN-020 | MapDiscoveryRoute | destination, Quiet Nearby | MapDiscoveryViewModel | L, missing-center | silent nearby failure (FINDING-534) |
| SCREEN-021 | OfflineSearchRoute | offline tab | OfflineSearchViewModel `/maps/regions` | L, E, O, ER | |
| SCREEN-022 | OfflineRegionRoute(id) | offline search, deep link | OfflineRegionViewModel | L, E, ER, sign-in required, low storage, progress | |
| SCREEN-023 | OfflineViewerRoute(id) | library | OfflineViewerViewModel | missing package, no GPS fix | route preview; 3D button (FINDING-506) |
| SCREEN-024 | OfflineStorageRoute | offline tab, settings | OfflineLibraryViewModel | E, delete confirm | |
| SCREEN-025 | TerrainRoute | **not registered** | none | none | `feature/terrain` has no sources |
| SCREEN-026 | ProfileRoute | tab headers | ProfileViewModel | L, O with cache, SX | counts for footprints and saved |
| SCREEN-027 | EditProfileRoute | profile | EditProfileViewModel `PATCH /me` | field error, offline, SX | name only; no photo |
| SCREEN-028 | MyFootprintsRoute | profile | MyFootprintsViewModel | L, E, ER, load more | edit, delete |
| SCREEN-029 | WishlistRoute | profile | WishlistViewModel (Room) | L, E, sync offline/failed/SX, pending badge | no crowd or distance (FINDING-516) |
| SCREEN-030 | NotificationsRoute | profile menu, deep link | NotificationsViewModel | L, E, O with cache, SX, ER | |
| SCREEN-031 | NotificationPreferencesRoute | inbox, settings | NotificationPreferencesViewModel | L, ER, SX, saving rollback | push toggle has no delivery (FINDING-505) |
| SCREEN-032 | SettingsRoute | profile | SettingsViewModel | signing out | demo section in demo builds |
| SCREEN-033 | PrivacyRoute | settings | PrivacyViewModel | L, O, SX, ER, withdrawal pending | consents, export, delete |
| SCREEN-034 | OpenDataLicencesRoute | settings | static | static | |
| SCREEN-035 | HelpSupportRoute | profile menu | HelpSupportViewModel | L, O, ER, submit result | topics are not tappable |
| SCREEN-036 | PlusUpgradeRoute (dialog) | gated features | PlusUpgradeViewModel | signed in or out | |
| SCREEN-037 | PlusPlansRoute (dialog) | profile, settings, upgrade | PlusPlansViewModel | L, E, ER, purchase states | live purchases unavailable (FINDING-507) |
| SCREEN-038 | TripPassRoute (dialog) | upgrade, plans | TripPassViewModel | L, E, ER, duration error | |
| SCREEN-039 | SubscriptionRoute (dialog) | settings (Plus) | SubscriptionViewModel | L, O with cache, ER | |
| SCREEN-040 | CreatorProgramRoute | Explore "Refer a Friend" | CreatorProgramViewModel | L, O, ER, pending, rejected, suspended, full | |
| SCREEN-041 | CreatorApplicationRoute (dialog) | programme | CreatorApplicationViewModel | terms unpublished, field errors | |
| SCREEN-042 | CreatorDashboardRoute | programme (creators) | CreatorDashboardViewModel | L, ER, not a creator | only place a referral code appears |
| SCREEN-043 | DebugComponentCatalogRoute | **no registration found** | none | none | debug source set |
| SCREEN-044 | DebugDiagnosticsRoute | **no registration found** | none | none | |

## Sheets and dialogs inside screens (new IDs)

| ID | Surface | Host | Source |
|---|---|---|---|
| SCREEN-500 | Post tip bottom sheet | SCREEN-011 | `feature/localawareness/.../PostTipSheet.kt:37` |
| SCREEN-501 | Report or delete tip dialogs | SCREEN-012 | `feature/localawareness/.../LocalAwarenessTipDialog.kt:270` |
| SCREEN-502 | Reward catalogue and reward dialogs | SCREEN-016 | `feature/footprints/.../RewardCatalogue.kt:57` |
| SCREEN-503 | Quiet-place alert dialog | SCREEN-008 | `feature/quietnearby/.../QuietNearbyScreen.kt:268` |
| SCREEN-504 | Place information dialog (description, hours, credits) | SCREEN-018 | `feature/destination/.../DestinationScreen.kt:306` |
| SCREEN-505 | Photo credit dialog | SCREEN-018, 017 | `feature/destination/.../DestinationScreen.kt:407` |
| SCREEN-506 | Sticker picker | SCREEN-015, 500 | `core/ui/.../Stickers.kt:95` |
| SCREEN-507 | Offline route preview and map layers | SCREEN-023 | `feature/offlinemaps/.../RoutePreview.kt` |
| SCREEN-508 | Venue visit disclosure | SCREEN-033 | `feature/settings/.../PrivacyScreen.kt:211` |
| SCREEN-509 | Delete account confirmation and notice | SCREEN-033 | `feature/settings/.../PrivacyScreen.kt:227` |
| SCREEN-510 | Sign-in prompt | SCREEN-008, 018 | `feature/destination/.../DestinationScreen.kt:143` |
| SCREEN-511 | Demo account picker (demo builds) | SCREEN-003 | `feature/auth/.../SignInScreen.kt:157` |
| SCREEN-512 | Footprint edit and delete dialogs | SCREEN-028 | `feature/footprints/.../FootprintScreens.kt:564` |
| SCREEN-513 | Community sharing consent | SCREEN-015 | `feature/footprints/.../FootprintScreens.kt:484` |
| SCREEN-514 | Delete offline package | SCREEN-009, 024 | `feature/offlinemaps/.../OfflineMapsScreens.kt:248` |

## Reachability

- Unregistered: SCREEN-025, 043, 044.
- Deep links (`core/navigation/.../DeepLinks.kt`): destinations, quiet-nearby, notifications, plus, creator, maps/regions, local-awareness, footprints. Unknown links are ignored. Links wait until the gate flow is finished.
- No screen exists for another user's profile, post detail, comments or follows (FINDING-508).
