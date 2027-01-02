# Hidden Gems: Android notes (Agent A, snapshot 21b66d1)

Status: UNDER DEVELOPMENT, INTENTIONALLY DEFERRED (§31.1).

## What exists
- `HiddenGemsRoute` (SCREEN-017): swipe stack with skip, save, unsave, restart, open detail, save toggle (`feature/hiddengems/.../HiddenGemsScreen.kt`, `HiddenGemsViewModel.kt`).
- States: loading, empty, error, offline, locked (Plus), area required, offline entitlement expired.
- Data: `GET /explore/hidden-gems` (limit 50, cursor; next page when 2 cards remain); first page cached per area; 403 drops the cache. `hiddenGem(id)` reuses destination detail and has no UI caller.
- Gating: `PlusGate(HIDDEN_GEMS)`. Saves use the normal wishlist.
- Photos shown only with a credit.
- Explore hero: for Plus users the first gem; otherwise artwork that opens the Plus popup.
- Tests present, not run: 2 test files under `feature/hiddengems/src/test`.

## Dependencies for completion
Server classification of hidden gems (content), credited photos, Plus entitlement and a billing channel (FINDING-507), saved-area handling (FINDING-500).

## Remaining work seen from Android
No Android gap was identified that blocks the existing screen; the product decision on what completes the feature is open. No server or content check was made.

## Effects on launch features
- FINDING-536 (P3): each Explore load by a Plus user requests a 50-item hidden-gems page for one card.
- ROVA Plus copy sells "Hidden nearby gems" while the feature is deferred. Product owner should decide whether to sell it at launch. Not filed as a finding.
- No crash or navigation problem found by reading the code (not run).
