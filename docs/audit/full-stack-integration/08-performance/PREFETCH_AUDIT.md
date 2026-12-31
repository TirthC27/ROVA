# Prefetch audit (Agent H)

Snapshot `21b66d1`. Android facts are static (the app could not be run). Backend facts marked "measured" come from the Agent H harness with a fake provider. The three kinds of prefetch are kept apart: **data** (JSON requests made before the user asks), **image** (bytes downloaded before a card is visible) and **UI composition** (screens or items composed before they are shown).

## 1. What the app prefetches today

| Surface | Kind | Trigger | Size of one step | Bound | Paid-provider effect (measured) | Source |
|---|---|---|---|---|---|---|
| Quiet Nearby carousel | data | immediately after the first page is shown, all at once | up to 2 extra `GET /quiet-nearby?fetch=cache` (carousel = hero + up to 2 favourites with credited photos) | 3 pages | 0 calls: prefetched pages are always `fetch=cache` (TEST-4001) | `QuietNearbyViewModel.kt:187,236-248,408-409` |
| Quiet Nearby photo fan-out | data | after each page | one `GET /destinations/{id}` per shown alternative without a credited photo and without a stored detail | 3 per page, 9 per load | 0 calls | `QuietNearbyViewModel.kt:262-292`; FINDING-2500, FINDING-523 |
| Hidden Gems stack (deferred feature) | data | when 2 cards remain | next page of 50 | user swipes | 0 calls (TEST-4009) | `HiddenGemsViewModel.kt:166,217,259` |
| Explore hero (Plus) | data | every Explore load and refresh | a 50-item Hidden Gems page for one card | 1 request per load | 0 calls; 19,964 bytes vs 1,470 bytes with `limit=1`, same 10 SQL statements (TEST-4000) | `ExploreViewModel.kt:149-161`; FINDING-536 |
| Local Awareness list | data | last visible row within 2 of the end | next page of 50 | scrolling | 0 | `LocalAwarenessScreen.kt:268-276` |
| Community Footprints, My footprints, points wallet | data | footer item composed (end of list) | next page | scrolling | 0 | `FootprintScreens.kt:247-251,550-553,647-650` |
| Search | data | none (debounced, cancels) | | | 0 | `SearchViewModel.kt:82-89` |
| Explore → Local Awareness / Community Footprints / Quiet Nearby | data | **none**: each screen loads on open | | | | `ExploreViewModel.kt` (no calls) |
| Local Experiences | n/a | **does not exist** in the snapshot (FINDING-1025, FINDING-2009) | | | | |
| Images anywhere | image | **none**: no `ImageLoader.enqueue`, no preload; Coil loads when an `AsyncImage` is composed | | | | `RovaApplication.kt:39-43`; repository-wide search found no image prefetch |
| Screens | UI composition | **none**: tabs are composed when visited; their state is kept (`saveState`), lazy lists compose visible items only | | | | `RovaAppShell.kt:240-245` |

Every data prefetch in the app is cache-only with respect to BestTime. The server enforces this independently: lists, maps, search, carousel pages and quiet-nearby without a selected destination never call the provider (TEST-4009: 15 reads with the provider enabled, 0 calls). This separation (`fetch=cache` default, `fetch=demand` only for one explicitly opened destination, `crowds/router.py:145-169`) is the main protection against prefetch-driven credit use and must be kept.

## 2. Problems with the current prefetching

1. **Carousel pages are fetched eagerly, not when swiped.** Up to 2 extra quiet-nearby requests and up to 6 extra detail reads happen on every first load, whether or not the user swipes (FINDING-523, Agent A). Server cost per carousel page: 13-14 SQL statements, about 8.5 KB (TEST-4000, TEST-4001).
2. **The photo fan-out exists only because quiet alternatives carry no credited photo** (FINDING-2500, Agent E). Fixing the contract removes up to 9 requests per load; an unmerged branch already adds the field.
3. **The Explore hero downloads 50 gems to show one** (FINDING-536, Agent A). Measured payload ratio about 13.6 to 1 at 20 gems.
4. **No image warm-up for the next cards.** Not a defect today: Explore renders no destination cards (FINDING-510) and lists are short.

## 3. Recommended prefetch policy (for Workflow 3, documentation only)

Design rules, in priority order:

1. **Never prefetch anything that can reach a paid provider.** Every prefetched crowd read stays `fetch=cache`. Only an explicit user action on one destination may send `fetch=demand`.
2. **Use the server's freshness before prefetching or refetching.** A stored `/explore` within its 300 s `stale_after` can serve the Quiet Nearby tab without a second request (FINDING-522). Crowd responses (120 s) should not be prefetched at all beyond what is visible.
3. **Data before images, and small batches.** Where a design shows a scrolling list or carousel, prefetch the data of the next small batch when the user is moving towards it (for example the next 3 to 5 cards, or the next carousel page when the current one settles). The right batch size depends on card height, page size and measured scroll behaviour; it should be set from device measurements (DEVICE_TEST_REQUIREMENTS.md PRE-1), not fixed in advance.
4. **Image prefetch only for the next few cards, thumbnail size only**, through Coil's own request queue so the disk cache is reused, and only on unmetered or fast connections (`ConnectivityManager` metered flag). Never prefetch hero originals (FINDING-527).
5. **Respect scroll direction and stop when the user stops.** Cancel queued prefetch on direction change, on leaving the screen (lifecycle-aware, `repeatOnLifecycle(STARTED)`), and on low memory or battery saver.
6. **Do not compose screens in advance.** Tab state retention already makes return visits instant; composing unseen tabs would cost memory and battery without changing request counts.
7. **Keep backend load bounded.** Each prefetched Quiet Nearby page costs about 13 SQL statements and ranks up to 200 candidates in Python (TEST-4000: 18 ms in the sandbox at 200 destinations); a swipe-triggered page is cheaper than an eager one that is never seen.

Expected effect, static: for the Quiet Nearby first open, swipe-triggered carousel pages plus a credited photo on alternatives would reduce the request count from up to 13 (FINDING-523) to 2 (explore, or none with rule 2, plus one quiet-nearby), without changing what the user sees first.

## 4. Hidden Gems (deferred, §31.1)

The Hidden Gems stack and the Explore hero use the same cache-only Hidden Gems endpoint; neither can reach BestTime (TEST-4009). Their prefetch (next 50 when 2 cards remain) is bounded by swiping. The only effect on a launch feature is the 50-item hero page on every Explore load for Plus users (FINDING-536, P3). Notes for K are in `.agents/tasks/rova-full-stack-audit/hidden-gems/H.md`.

## 5. Not verified

- Scroll speed, card visibility timing and image decode cost on the device (PRE-1, IMG-1).
- Whether Coil's default disk cache is large enough for one session's thumbnails (IMG-2).
