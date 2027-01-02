# Cache coherence audit (Agent H)

Snapshot `21b66d1`. This file lists every cache between the provider and the screen, what keeps each one consistent with its source, and where two caches can disagree. Backend behaviour marked "measured" comes from TEST-4001 to TEST-4010 (fake provider, disposable database). Android behaviour is static.

## 1. Cache layers

| # | Layer | Key | Filled by | Invalidated / expires | Shared across users? | Source |
|---|---|---|---|---|---|---|
| S1 | BestTime venue cache `besttime_venues` (typical week, live reading) | provider venue id | `ensure_fresh()` on demand only | live: `live_valid_until` (end of local hour, ≤ 60 min; closed ≤ 12 h; 24 h after 3 empty answers); week: refresh after 14 days (7 when hot), stale label after 35 days; purge after 1 day / 60 days | Yes (all users and processes) | `crowds/besttime/service.py:498-538,826-831,1085-1110` |
| S2 | Venue mapping `besttime_venue_mappings` | destination id | first demand per destination (`forecast_new`) | cooldowns: unsupported/ambiguous 30 days, temporary failure 30 min; never re-matched automatically when invalidated | Yes | `service.py:613-744` |
| S3 | Single-flight markers `besttime_inflight` and in-process futures | `match:`, `week:`, `live:` per venue; `qn:<origin>:<local hour>` | leader of a demand | released on completion; expire after timeout × 2 + 5 s; hour marker until the hour ends | Yes (cross-process) | `service.py:286-372`, `:1014-1024` |
| S4 | Published crowd conditions `crowd_conditions` | destination id | `crowd_aggregate` job every 5 min from source readings and contributor aggregates | row `valid_until`; expired rows served as `unavailable/stale` | Yes | `crowds/engine.py:180-281,311-348` |
| S5 | Credit ledger `besttime_usage` (not a data cache, but read for backoff) | operation, venue | every billable call | daily/monthly windows | Yes | `besttime/credits.py` |
| S6 | Rate-limit counters | user id, IP | `enforce()` | window | per process (memory) unless Redis is configured | `core/ratelimit.py`; Redis is optional and absent here |
| A1 | Android ViewModel state | screen instance | each load | screen leaves the back stack; tab roots are kept by `saveState` | No | `RovaAppShell.kt:240-245` |
| A2 | Room `cached_documents` | `<prefix>/<id>` (area, destination, query hash) | every successful read through `CachedReads` | read as stale after server `stale_after`, or after 15 min when the response has no `freshness`; absent after 7 days; all deleted on logout | No | `CachedReads.kt`, `CacheStore.kt:45-61`, `docs/android/LOCAL_DATA_AND_CACHING.md` |
| A3 | Room offline-first tables (wishlist, pending mutations, inbox, sync state) | entity id | sync workers and mutations | server sync; cleared on logout | No | `LOCAL_DATA_AND_CACHING.md` |
| A4 | In-memory indexes (`ItemIndex`, `DestinationSnapshots`) | item id | every list response | LRU 500; logout | No | `core/data/cache/ItemIndex.kt`, `discovery/DestinationSnapshots.kt` |
| A5 | Coil image memory and disk cache | image URL | `AsyncImage` | Coil defaults; ROVA sets no size, no policy and no prefetch (`RovaApplication.kt:39-43`) | No | Coil 3.7.0 (`gradle/libs.versions.toml:33`) |
| A6 | Entitlements cache | user id | `GET /entitlements` on foreground and after purchase | offline proof expiry; logout | No | `core/entitlements/DefaultPlusGate.kt` |

There is no HTTP cache in OkHttp and the API sends no `Cache-Control` on JSON responses, so S-layers and A-layers are the only caches. This matches the existing design (ADR-A270) and needs no new infrastructure.

## 2. Coherence checks

| Check | Result | Evidence |
|---|---|---|
| Many users asking for the same venue at once share one provider call | **Holds.** 8 simultaneous users on one venue: 1 forecast_new + 1 live (TEST-4007); duplicate concurrent and sequential requests: 1 + 1 (TEST-4010). The repository's own test covers 100 concurrent requests (`tests/besttime/test_service.py:232`, run in TEST-1000) | measured |
| A provider result is visible to every list and map after one user's demand | **Holds.** Lists and maps read S1/S4 through `conditions_for()` and `cached_live()` only (TEST-4009: 15 non-demand reads, 0 provider calls) | measured |
| Database connections are not held while a request waits for the provider | **Holds.** At the end of each 0.5 s fake call, 0-1 pool connections were checked out while 8 requests were in flight (pool 10 + overflow 10) (TEST-4007) | measured |
| Rate-limit state is consistent across API processes | **Does not hold without Redis.** Counters are per process; with N processes the effective per-IP and per-user BestTime trigger limits are up to N times the setting. The global credit budget is in PostgreSQL and does hold across processes | static, `core/ratelimit.py`, `config.py:34`; budget: `credits.py:1-20` |
| The Explore copy stored by the Explore tab and the one stored by Quiet Nearby agree | **Holds**: both use the same key (`explore/place/<id>` or `explore/device`) and the last writer wins. They are two network reads of the same data a few seconds apart (FINDING-522) | static, `DiscoveryRepositories.kt:54-68` |
| Stored destination detail reused without an age check | Quiet Nearby photo fan-out and Map discovery take `observeDestination(id).first()`, which returns a stored detail of any age up to 7 days without asking the server. For photos this is harmless. Crowd values inside it keep their own `valid_until`, so an expired level is hidden; opening hours `open_now` are computed by the server at fetch time and can be days old (FINDING-515) | static, `QuietNearbyViewModel.kt:268`, `MapDiscoveryScreen.kt:95` |
| Responses without `freshness` | `DestinationDetail` and `SearchResponse` have no `freshness` (measured, TEST-4008). Android then labels their stored copies stale 15 min after fetching (`FreshnessPolicy.Default`), a client-side choice the server never states | measured + static |
| Personalised documents after sign-out or account switch | **Holds**: every cached document, the wishlist and the indexes are cleared on logout (`DataCleanup.onSignedOut`); Hidden Gems pages are deleted on 403 so access is not shown after Plus ends | static, `LOCAL_DATA_AND_CACHING.md` rules |
| Wishlist flag inside stored Explore or destination documents after a save | Stale inside the document, but screens read the saved state from the wishlist store (`observeIsWishlisted`, `observeWishlist`), so the UI is consistent | static, `DestinationViewModel.kt:89-93`, `QuietNearbyViewModel.kt:158-167` |
| A refresh that fails keeps valid content | Explore and Quiet Nearby keep their content on Offline, 429 and 5xx (stored copy, labelled stale). On other errors (for example 403, 422) the content is replaced by the error state (`ExploreViewModel.kt:193-200`) | static |
| Crowd values on screen after their `valid_until` | Hidden only when the screen recomposes (FINDING-514). Map discovery re-polls every 300 s | static |
| Provider failure does not overwrite good cached data | **Holds.** A failed live call leaves the previous reading; a failed week refresh keeps the previous week labelled stale by age (`service.py:870-881`; repository test `test_live_failure_backs_off_without_touching_the_cache`) | measured (TEST-4004) and repository tests |

## 3. Assessment

The server-side caches (S1 to S4) are coherent and shared, and they are what keeps paid calls bounded. Measured behaviour matched the code in every case tested. The Android side is coherent for correctness but does not use the server's freshness to avoid requests; the costs of that are the duplicated `GET /explore` (FINDING-522) and waiting for the network when a valid copy exists. No new cache layer (Redis, CDN, HTTP cache) is justified by the evidence: the measured per-request cost is small (TEST-4000, TEST-4012), and the existing PostgreSQL design already deduplicates the expensive provider work. The one place where Redis would change behaviour is the per-process rate-limit counters; whether that matters depends on how many API processes production runs, which is not decided (FINDING-1018).

## 4. Not verified

- Coil's effective memory and disk cache sizes on the device, and hit rates (needs a device, DEVICE_TEST_REQUIREMENTS.md IMG-2).
- Behaviour with more than one API process (rate-limit counters, in-process futures); only one process ran here. Cross-process single-flight is covered by the repository test `test_cross_process_single_flight_waits_for_marker`.
