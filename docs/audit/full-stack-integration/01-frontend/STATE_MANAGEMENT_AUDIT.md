# State management audit (Agent A)

Snapshot `21b66d1`, static analysis.

## Architecture

- Each screen has a Hilt ViewModel with a `StateFlow` of a data class; most use `UiState` (`core/common/.../UiState.kt`): Loading, Content(freshness), Empty, Offline(cached), PermissionDenied, SessionExpired, NotConfigured, Error.
- One renderer, `core/ui/.../UiStateContent.kt`, shows stale and offline banners and offers retry only for Offline, RateLimited, Server and Unknown.
- Failures are typed (`DataResult` / `RovaError`, `SafeApiCall.kt:56`). Mapping errors become `Unknown`, not crashes.
- Tabs keep state: `popUpTo<ExploreRoute> { saveState = true }`, `restoreState = true` (`RovaAppShell.kt`), so switching tabs does not refetch.

## Stores

| Store | Content | N | Process death | Logout | Reinstall / second device |
|---|---|---|---|---|---|
| ViewModel | screen state | yes (tab roots) | no | no | no |
| SavedStateHandle | search query, wishlist query, edit-name, setup-name, support draft, creator draft and key, trip days, insights day, route arguments | yes | yes | no | no |
| Room `cached_documents` | response DTOs (no coordinates for device queries) | yes | yes | cleared | no |
| Room `wishlist_items`, `pending_mutations`, `notifications`, `sync_state` | offline-first data | yes | yes | cleared | server copy |
| DataStore `rova_preferences` | theme, appearance, onboarding flags, **manual area**, consent mirror | yes | yes | **kept** | backed up on device transfer |
| `TinkTokenStore` | tokens, account | yes | yes | cleared | excluded from backup |
| Presence store (`noBackupFilesDir`) | geofence cells, queue | yes | yes | withdrawn | no |
| `ItemIndex`, `DestinationSnapshots` | loaded list items | yes | no | cleared | no |
| Offline map DB and files | packages | yes | yes | kept (deleted on account deletion) | no |

In memory only, so lost on process death: footprint draft, tip draft, uploaded media id, reward pending order key, purchase verification retry state (FINDING-532).

## State coverage by screen

`Y` handled, `-` not applicable, `N` missing.

| Screen | Loading | Success | Empty | Partial | Error | Offline | Refresh | Stale | Permission / area | Auth expired |
|---|---|---|---|---|---|---|---|---|---|---|
| Explore | Y skeleton | Y | - (cards always) | N | Y | Y cached | Y | Y | Y area | global |
| Quiet Nearby | Y | Y | Y | Y (alternatives unavailable or none) | Y | Y feed cache; alternatives none | Y | Y | Y area | Y |
| Destination | Y | Y | - | Y (no photo, hours unknown) | Y | Y cache | N | Y | - | global |
| Crowd insights | Y | Y | - | Y | Y | Y | N | N | - | Y |
| Search | Y | Y | Y | Y load-more retry | Y, no retry | Y, no retry | N | N | - | global |
| Local Awareness | Y | Y | Y | Y | Y | Y cache | **N** | Y | Y area | prompt |
| Community Footprints | Y | Y | Y | Y | Y | Y cache | **N** | Y | Y area | prompt |
| Leave footprint | Y | Y | Y | - | Y | Y | - | - | Y fix problems | Y |
| My footprints | Y | Y | Y | Y | Y | Y cache | N | Y | - | Y |
| Wallet and rewards | Y | Y | Y | Y | Y | Y | retry | Y | - | Y |
| Wishlist | Y | Y | Y | Y pending rows | Y sync status | Y | sync | N | - | Y |
| Notifications | Y | Y | Y | Y | Y | Y cache | retry only | N | Y system permission | Y |
| Profile | Y | Y | - | Y counts may be absent | Y | Y cache | retry | N | - | Y |
| Privacy | Y | Y | - | Y | Y | Y | retry | N | Y | Y |
| Map discovery | Y | Y | missing center | **N (silent)** | **N** | **N** | 300 s crowd poll | N | - | global |
| Offline maps | Y | Y | Y | Y progress | Y | Y | - | update-available | - | download needs sign-in |
| Plus, subscription, creator | Y | Y | Y | Y | Y | Y | retry | partial | - | Y |

Global: an offline banner from `ConnectivityMonitor`; session expiry replaces the stack with sign-in and shows a message (`RovaAppShell.kt`, `AppShellViewModel.watchSessionExpiry`).

## Freshness: what Android actually does

| Concept (§18) | Android behaviour |
|---|---|
| Network response reuse | None. Every new load calls the network; no TTL gate, no HTTP cache (FINDING-522) |
| UI cache reuse | ViewModel state while the screen is on the back stack; destination, crowd alerts, wishlist and inbox emit stored copies first |
| Background refresh | Map discovery crowd poll every 300 s while STARTED; entitlements on app foreground; wishlist sync worker; presence jobs |
| Observation validity | `CrowdCondition.valid_until` |
| Estimate validity | Same field; Android applies no estimate duration of its own |
| Display expiry | `displayState(now)` at composition time only (FINDING-514) |
| Offline cache | Fallback max age 15 min when the server gives no validity; retention 7 days (`CacheStore.kt:60`) |

The 300 s Explore and 120 s crowd reuse values mentioned in the task do not exist on Android. Agent B or H should check them on the server.

## Concurrency and lifecycle

- Area and query changes cancel the previous job (`loadJob?.cancel()`, `collectLatest`). Coroutine cancellation is rethrown in `safeApiCall`.
- Token refresh is single-flight and non-cancellable (`DefaultSessionRepository`, `TokenRefreshCoordinator`).
- Wishlist sync is mutex-guarded with compare-and-set on idempotency keys.
- Mutations from screens (votes, reactions, bookmarks) are optimistic with rollback and a per-item in-flight guard.
- `loadMore` in Local Awareness and Community Footprints is not cancelled when the filter or sort changes, so a late page from the old filter could be appended. This is a hypothesis from reading the code (`LocalAwarenessViewModel.loadMore`); it was not reproduced.
- Updates reach the UI through flows; the one found exception is server preferences (FINDING-518).

## Findings on state

500, 501, 514, 515, 516, 517, 518, 521, 522, 526, 529, 532, 534.
