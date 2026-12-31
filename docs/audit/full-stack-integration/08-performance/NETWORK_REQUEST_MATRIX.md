# Network request matrix (Agent H)

Snapshot `21b66d1`. Two kinds of number appear here, and they are labelled:

- **Static**: Android request counts and ordering, read from the ViewModels and repositories. The app could not be built or run (no Android SDK; TEST-4013, TEST-4014 BLOCKED).
- **Measured**: backend SQL statement counts, response bytes, provider calls and credits, from the Agent H harness on a disposable PostGIS database with synthetic data and a fake BestTime client (TEST-4000 to TEST-4010; raw values in `.agents/tasks/rova-full-stack-audit/H/measurements.jsonl`). Timings are in-process ASGI timings in the audit sandbox and are not production latency.

No latency, frame-rate, memory or cost figure for a device or for production is given anywhere in this file.

## 1. Per-endpoint backend cost (measured, TEST-4000)

Every endpoint the app uses on a normal journey, measured after one warm-up call, with 20 and then 200 synthetic destinations inside the search radius. The SQL statement count was **identical at 20 and 200 destinations for every endpoint**, so no N+1 pattern was found: lists batch their photo, source, place and crowd lookups (`discovery/service.py:190-221`).

| Endpoint (as Android calls it) | SQL statements | Response bytes at 200 destinations | Sandbox ms at 200 |
|---|---|---|---|
| `GET /environment` | 0 | 147 | 0.4 |
| `GET /me` | 10 | 889 | 4.4 |
| `GET /entitlements` | 3 | 890 | 3.2 |
| `GET /explore` anonymous | 13 | 19,564 (3 favourites + 20 discover) | 14.0 |
| `GET /explore` signed in (Plus) | 18 | 19,560 | 15.8 |
| `GET /explore/hidden-gems?limit=50` (Android value) | 10 | 19,964 (20 gems) | 7.6 |
| `GET /explore/hidden-gems?limit=1` (for comparison) | 10 | 1,470 | 6.9 |
| `GET /destinations/{id}` anonymous / signed in | 17 / 20 | 7,301 | 10.7 / 11.1 |
| `GET /destinations?radius_m=12000&limit=50` (Map discovery) | 7 | 40,225 | 7.9 |
| `GET /search?q=…` | 8 | 18,430 | 8.0 |
| `GET /quiet-nearby?destination_id&fetch=cache` | 13 | 8,538 | 18.3 |
| `GET /quiet-nearby?lat&lon` | 6 | 7,880 | 16.4 |
| `GET /crowds/conditions` 1 id / 50 ids | 2 / 2 | 536 / 15,379 | 2.2 / 3.3 |
| `GET /crowds/conditions?bbox` | 3 | 60,879 | 6.3 |
| `GET /crowds/heatmap?bbox` | 2 | 11,179 | 19.3 |
| `GET /crowds/presence` (display disabled by default) | 0 | 190 | 0.7 |
| `GET /local-awareness`, `GET /footprints/community` (empty) | 2, 1 | 326, 169 | 2.7, 2.9 |
| `GET /wishlist` (empty) | 3 | 74 | 2.5 |

The repository benchmark (`tests/test_perf.py`, 50,000 synthetic destinations, TEST-4012) also passed in this sandbox: the GiST index is used; `GET /destinations` r=25 km p50 6.12 ms, p95 7.94 ms; `GET /quiet-nearby` r=15 km p50 6.87 ms, p95 7.46 ms; `GET /crowds/conditions` bbox p50 4.12 ms, p95 4.79 ms (n=120 each). These are sandbox figures, not production targets.

## 2. Per-journey matrix

Journey IDs are Agent D's (`S17-nn` → `JOURNEY-20nn`). "Prov." = paid-provider calls (fake BestTime) measured in the TEST-4001 replay of the Android sequence.

| Journey | Initial requests (static, in order) | Subsequent / repeated | Duplicates | Parallel vs sequential; blocking | DB statements (measured) | Prov. (measured) | Cache hits/misses | Cancellation / retry | Images | Memory risk / amplification |
|---|---|---|---|---|---|---|---|---|---|---|
| **Cold start, returning user** (JOURNEY-2001) | Splash gate: token refresh only if the access token expired; cached profile or `GET /me` (each step ≤ 2 s timeout, `AppShellViewModel.kt:88-98,122`). In parallel: `GET /environment` (every start, memory only), `GET /entitlements` on app foreground (+ `/entitlements/keys` when keys are older than 24 h), presence `GET /me/location-authorization` and `GET /geofences` cells when permitted. Then location fix and `GET /explore`; Plus users also `GET /explore/hidden-gems?limit=50` | none until refresh | `hidden-gems` fetches 50 items for one hero card (FINDING-536) | Splash waits for the gate (sequential, bounded by the two 2 s timeouts plus a possible refresh); Explore waits for location then `/explore`; the stored Explore copy is not shown first (FINDING-522) | 3 startup requests 13; `/explore` 17 (free) / 18 (Plus); hidden gems 10 | 0 | Explore: network first, Room copy only on Offline/429/5xx | Explore: area change cancels the previous load (`loadJob?.cancel()`); OkHttp `retryOnConnectionFailure(true)` | Explore draws a Hidden Gems hero and three entry cards with bundled artwork (FINDING-510); the only remote image is the hero photo for Plus users | `/explore` sections are downloaded but not rendered on Explore (FINDING-510); the response feeds the area label and the in-memory snapshot index |
| **First launch, location denied** (JOURNEY-2002) | Gate requests as above; Explore shows the area prompt and sends **no** `/explore` (`ExploreViewModel.kt:114-117`) | | | | | 0 | | | none | none |
| **Explore, scroll all sections** (JOURNEY-2003) | The single `/explore` response holds both sections (up to 20 favourites and 20 discover items). The Explore screen renders neither (FINDING-510); Nearby Favourites appear only on Quiet Nearby | No section pagination; scrolling sends no request | | | 13-18 | 0 | | | Hidden Gems hero photo only; no image prefetch | About 19.6 KB of JSON per load (measured at 200 destinations), unused on this screen |
| **Bottom tab: first visit to Quiet Nearby** (JOURNEY-2006, 2019) | `GET /explore` (same request as the Explore tab) → `GET /quiet-nearby?destination_id=<hero>&fetch=demand` (only if a Nearby Favourite exists) → up to 2 carousel `GET /quiet-nearby …&fetch=cache` in parallel → `GET /destinations/{id}` for each shown alternative without a credited photo and without a stored detail (parallel, ≤ 3 per page) | | `/explore` twice per session start (FINDING-522); detail fan-out (FINDING-2500, FINDING-523) | **Sequential**: explore → demand quiet-nearby → render. The demand call runs up to 8 provider calls in series (FINDING-4000) | explore + demand QN: 86; carousel page: 14; 2 detail reads: 38 | 2 forecast_new + 2 live (6 credits) | detail fan-out reads the stored copy first (`.first()`), so repeat visits make no detail request | area change cancels; no request dedup between tabs | Hero + up to 3 alternative thumbnails per page | Worst case static count about 13 requests (FINDING-523) |
| **Bottom tab: switching repeatedly** (JOURNEY-2019) | none after the first visit: `popUpTo<ExploreRoute>{saveState}` + `restoreState` keep each tab's ViewModel (`RovaAppShell.kt:240-245`) | 0 per switch | | No reload; a load still running continues in the retained ViewModel | 0 | 0 | ViewModel state reuse | | Coil memory cache (defaults) | Retained ViewModels keep their state in memory (3 tabs) |
| **Offline Maps tab** | Local Room data only (`OfflineMapsViewModels.kt:61-73`) | | | | 0 | 0 | | | none | |
| **Destination detail** (JOURNEY-2004, 2007-2009) | `GET /destinations/{id}`; the stored copy is emitted first, then the network copy (`DiscoveryRepositories.kt:122-141`) | Retry sends it twice (FINDING-535) | FINDING-535 | Renders from the stored copy immediately if one exists | 17 / 20 | 0 | Cache-first with revalidation | flow cancelled with the screen | Hero pager loads the **original** photo URL, cards the thumbnail (FINDING-527) | Original Commons files can be large; size not measurable here (TEST-4015) |
| **Crowd sheet open** (JOURNEY-2007) | `GET /destinations/{id}` (observe), `GET /crowds/conditions` (cache), then `GET /crowds/conditions?fetch=demand`, `GET /crowds/presence`; Plus: `GET /crowds/predictions` (`CrowdInsightsViewModel.kt:117-154,168-206`) | each new sheet instance repeats all of them | cache read and demand read of the same id, by design (cached value shown first) | Cached value shown at once; demand result replaces it (non-blocking) | 4 requests: 36 | first open of an unmapped venue: forecast_new + live (3 credits); again within the hour: 0 | provider cache by venue and hour | none | | |
| **Quiet Nearby pull-to-refresh / retry** (JOURNEY-2018) | `GET /explore` + `GET /quiet-nearby …&fetch=demand` + carousel cache pages | every pull | demand sent every time (FINDING-524) | content stays visible while refreshing (`isRefreshing`) | 32 + 14 per refresh | 0 within the hour (hourly marker); next hour: 1 forecast_new + 2 live (4 credits) | | previous load cancelled | | |
| **Explore pull-to-refresh** (JOURNEY-2018) | `GET /explore` (+ hidden gems for Plus) | every pull | hidden-gems page re-fetched | content kept during refresh | 13-18 (+10) | 0 | | previous load cancelled | | |
| **Search** (JOURNEY-2011) | `GET /search` after a 300 ms debounce, minimum 2 characters, no location sent (`SearchViewModel.kt:82-89,152-153`) | load more by cursor (server pagination defect FINDING-1012) | none (`distinctUntilChanged`) | | 8 | 0 | first page stored per query hash | new query cancels the request and any page load (`collectLatest`) | thumbnails | |
| **Local Awareness / Community Footprints lists** (JOURNEY-2014) | First page `GET /local-awareness` (limit 50) or `GET /footprints/community` (limit 50) when the screen opens; **not prefetched** from Explore | next page when the last visible row is 2 from the end (Local Awareness) or when the footer item composes (Footprints) | | | 2 / 1 (empty lists) | 0 | first page stored per area and filter | a late page after a filter change may be appended (hypothesis, Agent A) | photo cards on Footprints | bounded by scrolling |
| **Hidden Gems stack (deferred feature)** | `GET /explore/hidden-gems?limit=50` | next page when 2 cards remain (`HiddenGemsViewModel.kt:166,259`) | | | 10 | 0 | first page stored per area; deleted on 403 | | thumbnails | |
| **Map discovery** | `GET /destinations/{id}` stored copy (or network), `GET /maps/regions/{id}` when opened by region, `GET /destinations?radius_m=12000&limit=50` | `GET /crowds/conditions` (cache, ≤ 100 ids per request) every 300 s while STARTED | | | 7 + 2 per poll | 0 | | poll stops when not STARTED | map tiles (not measured) | |
| **Background → foreground** (JOURNEY-2020) | `GET /entitlements` on every foreground; presence check at most every 5 min | Explore, Quiet Nearby and destination screens do **not** re-read (FINDING-514, FINDING-521) | | | 3 | 0 | | | | |
| **Process recreation** | Tab ViewModels are recreated: Explore reloads; Quiet Nearby reloads with `fetch=demand` again (`hasLoaded` is not saved, `QuietNearbyViewModel.kt:150-155`) | | | | as first visit | as first visit, capped by the hourly marker | | | | |
| **Screen recreation (rotation, theme)** | none: ViewModels survive configuration changes | | | | 0 | 0 | | | | |
| **Unreliable connectivity** (JOURNEY-2021) | Same requests; connect 15 s, read 30 s, call 60 s timeouts (`RovaHttpClients.kt:27-30`); an IOException becomes `Offline` and lists fall back to their stored copy (labelled stale) | user retry only; no automatic retry loop in the app | OkHttp may resend a request after a connection failure; the server deduplicates demand calls (TEST-4010) | | | resend: 0 extra calls (TEST-4010) | | | | |

## 3. Paid-provider calls by journey (measured with the fake, TEST-4001, TEST-4009)

| Step of the replayed Android sequence | HTTP requests | Provider calls | Credits counted |
|---|---|---|---|
| Startup (`/environment`, `/me`, `/entitlements`) | 3 | 0 | 0 |
| Explore tab | 1 | 0 | 0 |
| Quiet Nearby first open (explore + demand) | 2 | 2 forecast_new, 2 live | 6 |
| Carousel prefetch (cache) and photo fan-out | 1 + 2 | 0 | 0 |
| 3 pull-to-refreshes in the same hour | 3 × 3 | 0 | 0 |
| 3 crowd-sheet opens for the hero | 3 × 4 | 0 | 0 |
| Pull-to-refresh after the hour changed | 4 | 1 forecast_new (new alternative), 2 live | 4 |
| Crowd sheet after the hour changed | 2 | 0 | 0 |
| 15 list, map, search, cache-mode and prefetch reads (TEST-4009) | 15 | 0 | 0 |

## 4. Not verified

- Real Android request counts, ordering and timing (TEST-4014 BLOCKED). The server side of each sequence was replayed; the client side is from code reading.
- Image bytes per card or hero (TEST-4015 BLOCKED).
- Production latency and the effect of real network RTT; all timings above are in-process sandbox values.
