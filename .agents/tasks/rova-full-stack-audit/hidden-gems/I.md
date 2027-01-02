# Hidden Gems notes from Agent I (auth, privacy, reliability)

Status: UNDER DEVELOPMENT — INTENTIONALLY DEFERRED (spec §31.1). Nothing below is a launch defect.

Snapshot `21b66d1`. Static review only for Android; no Hidden Gems probe was run.

## What exists, from an access-control and failure-handling view

- **Access.** The Hidden Gems list (`GET /api/v1/explore/hidden-gems`) is a Plus operation. A user without Plus gets 403 `plus_required` (Agent E, TEST-2508). Android maps that to `RovaError.Forbidden(code)` (`android/core/network/src/main/kotlin/com/rova/core/network/call/SafeApiCall.kt:125`).
- **Cache behaviour on 403.** `CachedReads` deletes the cached copy on `Forbidden` (`android/core/data/src/main/kotlin/com/rova/core/data/cache/CachedReads.kt`, `onFailure`). A lapsed Plus user therefore does not keep seeing a stale Hidden Gems page. This is correct.
- **Explore hero.** `ExploreViewModel.loadFeatured` requests Hidden Gems only when `heroAccess == GRANTED` (`android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreViewModel.kt:149-158`). Free users and the CHECKING, OFFLINE_EXPIRED and UNKNOWN states send no request and are not shown a paywall while offline. No extra failure path for launch features was found.
- **Location.** Hidden Gems uses `AreaQuery.pointOnly`, the same 3-decimal (about 110 m) rounding as the other discovery calls. Without a location or area it shows `hidden_gems_area_required_message`. FINDING-4508 (failure reasons collapsed to "choose an area") would also apply to this screen when it is completed.
- **Privacy.** Hidden Gems sends and stores no personal data beyond the rounded query point. The server never logs query strings.

## Harm to launch features

None found in this audit's scope. The Explore hero's oversized 50-item request is FINDING-536 (Agent A, performance).

## Future integration notes

- When Hidden Gems becomes a launch feature, it must follow FINDING-4502. A transient refresh failure must not turn its screen into "session expired".
- Keep the Forbidden → cache-invalidation behaviour. It is what stops lapsed Plus users from seeing stale Plus content.
