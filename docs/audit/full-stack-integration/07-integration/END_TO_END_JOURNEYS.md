# End-to-end journeys (Agent G, Phase 3)

Snapshot `21b66d1`. This report traces the 24 journeys of spec §17 (`S17-01` to `S17-24`, Agent D's `JOURNEY-2001` to `JOURNEY-2024`) from the user's tap to the rendered result and, for state changes, to persistence and later retrieval. The machine-readable version, with one status per layer, is `INTEGRATION_TRACE_MATRIX.json`.

## 1. What ran and what did not

| Layer | How it was checked | Status |
|---|---|---|
| FastAPI routes, auth, services, PostgreSQL/PostGIS, serialization | The audited app served by uvicorn on 127.0.0.1, driven over real HTTP with the request shapes and sequences the Android code sends (`TMP/harness/G/run_live.py`, `run_demo.py`) | **Runtime** |
| Android network stack: OkHttp interceptors, token refresh authenticator, Retrofit services, `RovaJson`, `safeApiCall` error mapping, DTO-to-domain mappers, `displayState()` | Compiled from `android/core/{model,common,network}` on a plain JVM (no Android SDK) and pointed at the same running server (`TMP/harness/G/kotlin/`) | **Runtime**, JVM only |
| Repositories with Room, DataStore, ViewModels, Compose screens, navigation, device lifecycle | Read in source, with line references | **Static**. Device steps are BLOCKED (TEST-3516) |
| External providers | BestTime disabled with empty keys and a dead URL in every run. Live crowd values came from synthetic cache rows. Google sign-in used a synthetic JWKS through the backend's own `set_jwks` test hook | Mocked |

Two databases were used, both `rova_audit_g` on port 55436, created by the harness and dropped at the end of each run:

- **Live run** (`ROVA_MODE=live`): first empty (journey 23), then loaded with synthetic `TEST AuditG ...` fixtures (15 destinations, synthetic crowd rows and BestTime cache rows) for the crowd journeys.
- **Demo run** (`ROVA_MODE=demo`): loaded with the repository's own demo fixture (`app.demo.seed`, committed Goa open-data snapshot plus simulated users and crowds) for journey 24 and the populated journeys.

API restarts were done between writes and reads to prove persistence (journeys 13, 14, 17).

**No journey is runtime verified end to end.** The best any journey reached is "server plus Android network and mapping at runtime, UI static". A journey is not marked verified because one endpoint answered; each trace below follows the full request sequence the app makes.

### Verification classes used

| Class | Meaning |
|---|---|
| PARTIAL RUNTIME: SERVER + ANDROID NETWORK/MAPPING | The journey's request sequence ran against the real server, and the production Android client stack decoded and mapped the responses over HTTP. UI layers static |
| PARTIAL RUNTIME: SERVER ONLY | The request sequence ran against the real server. Android side static |
| ABSENCE CONFIRMED AT RUNTIME (404) | No screen exists, and the server has no route |
| STATIC ONLY | Source reading only |

## 2. Summary

| S17 | Journey | Outcome | Verification | Where it breaks or degrades | Key findings |
|---|---|---|---|---|---|
| 01 | First launch, location granted | Works with defects | Server only | Live sign-in needs Google OAuth client IDs on both sides; then an empty first session | 2017, 509, 1018, 502, 3000 |
| 02 | First launch, location denied | Works with defects | Server only | A chosen area is a 25 km circle around its point, not the area; the choice can never be cleared | **3502**, 500, 2004, 2010 |
| 03 | Explore, scroll all sections | Works with defects | Server + Android network | Server sections are mapped but never drawn; nothing to scroll | 510, 2016 |
| 04 | Hidden Gems | Deferred | Server only | Intentionally deferred (§31.1) | `TMP/hidden-gems/G.md` |
| 05 | Local Experiences | Not present | Absence confirmed | Excluded by the approved spec; product decision open | 1025, 2009 |
| 06 | Quiet Nearby | Works with defects | Server + Android network | Hero needs a Nearby Favourite (3 users); no default crowd source; alternative distance is from the hero; duplicates | **3500**, **3501**, 1004, 2500, 511, 1002 |
| 07 | Destination, live crowd | Works with defects | Server + Android network | Correct when a BestTime reading exists; BestTime is off by default | 1002, 1010, 524, 514 |
| 08 | Destination, estimated crowd | Works with defects | Server + Android network | No estimate producer by default; Quiet Nearby hides "estimated" | 1002, 513, 525 |
| 09 | Destination, no crowd | **Works** | Server + Android network | Nothing unknown or expired becomes low | 514 (risk only) |
| 10 | Quieter alternative | Works with defects | Server + Android network | Venue-relative levels compared across venues; duplicates; distance from hero | **3500**, **3501**, 1004, 1006 |
| 11 | Search | Works with defects | Server + Android network | Load-more repeats results; 81 to 100 characters refused; no retry | 1012, 528, 529 |
| 12 | Filters and changing locations | Works with defects | Server only | No destination filters; area scope differs by endpoint | **3502**, 2004 |
| 13 | Save and reopen | Works with defects | Server + Android network | Persistence verified across restart; more than 100 saves breaks the full sync | 1000, 516, 517 |
| 14 | Community Footprints | Works with defects | Server + Android network | Chain works; feed empty at launch; no report control; My Footprints page 2 fails | 539, 3001, 1000, 1001 |
| 15 | Community profile and post | Not present | Absence confirmed | No profiles or posts on either side | 508, 1015, 2008 |
| 16 | Refer a Friend | **Broken** | Server only | Android has no screen to enter a creator's code, and the Explore card promises creator-only points to every user (codes are creator-only by approved scope; FINDING-504 corrected in Phase 5 round 1); the backend accepts codes; a referral converts only on a verified paid purchase, which live cannot make | 504, 2002, 2003, 1024, 5500 |
| 17 | Edit profile | **Works** | Server only | Name only by design; persists across restart | 1015 |
| 18 | Pull-to-refresh, valid cache | Works with defects | Server only | Always a full network round trip; Quiet Nearby refresh re-sends `fetch=demand` | 524, 522 |
| 19 | Switching tabs | Not determined | Static only | Needs a device | TEST-3516 |
| 20 | Returning after backgrounding | Works with defects | Static only | Crowd expiry only re-checked on recomposition | 514, 521 |
| 21 | Unreliable connectivity | Works with defects | Server + Android network | Offline mapping and stale cache work; Explore without cache hides its entry points | 2010 |
| 22 | Auth expires | Works with defects | Server + Android network | Refresh and retry verified across the stack; a retried refresh revokes the session | 1019 |
| 23 | Fresh unpopulated database | Works with defects | Server only | Honest empty states everywhere; empty app; Quiet Nearby dead end | 1518, 3000, 3001, 2011 |
| 24 | Representative fixtures | Works with defects | Server + Android network | Everything populated in demo mode; no simulated label on Android | 525, 3000 |

Finding numbers are `FINDING-<n>`. Bold ones are new in this phase.

### Counts

| Outcome | Journeys |
|---|---|
| Works | 2 (09, 17) |
| Works with defects | 17 |
| Broken | 1 (16) |
| Not present | 2 (05, 15) |
| Deferred | 1 (04) |
| Not determined (device needed) | 1 (19) |

| Verification | Journeys |
|---|---|
| Fully runtime verified end to end | **0** |
| Partial runtime: server + Android network/mapping | 12 (03, 06, 07, 08, 09, 10, 11, 13, 14, 21, 22, 24) |
| Partial runtime: server only | 8 (01, 02, 04, 12, 16, 17, 18, 23) |
| Absence confirmed at runtime | 2 (05, 15) |
| Static only (device steps blocked) | 2 (19, 20) |

## 3. Traces

Paths are repo-relative. `A:` = `android/`, `B:` = `backend/app/`.

### S17-01 First launch, location granted (JOURNEY-2001)

1. **UI and gate.** `StartGate.decide` (`A:app/src/main/kotlin/com/rova/app/ui/AppShellViewModel.kt:127-133`) sends a new install to Sign-in, then Intro, Name, Theme and Permissions. Terms and Privacy cannot be opened (FINDING-502, 2005).
2. **Sign-in.** `SignInViewModel` gets a Google ID token from Credential Manager and calls `DefaultSessionRepository.signInWithGoogle` (`A:core/session/.../DefaultSessionRepository.kt:119-120`) → `AuthService.signInWithGoogle` (`A:core/network/.../service/Services.kt:115`) → `POST /api/v1/auth/google` (`B:domains/auth/router.py:17-34`).
3. **Stops here in a live build today.** Both the Android `googleWebClientId` and `ROVA_GOOGLE_OAUTH_CLIENT_IDS` are empty by default, so nobody passes the gate (FINDING-2017, 509, 1018).
4. **With configuration (runtime, TEST-3501):** 200 with `is_new_user=true`, then `PATCH /me` (name) and `PATCH /me/preferences` (theme) succeed. The permissions step only asks the OS; no server call is made.
5. **Explore.** `GET /explore?lat&lon` with coordinates rounded to 3 decimals (`A:core/network/.../mapper/CommonMappers.kt:185-214`). On an empty database the server returns both sections empty with `insufficient_community_signal` and `no_destinations_in_area` (TEST-3500). On a real catalogue the content still lacks photos and descriptions (FINDING-3000).

### S17-02 First launch, location denied (JOURNEY-2002)

1. With no permission and no saved area, `ExploreViewModel.load` (`A:feature/explore/.../ExploreViewModel.kt:104-147`) sets `areaRequired`. No request is sent: `AreaQuery.withPlace(None)` returns null. The server would answer `location_not_provided` if asked (TEST-3500). Quiet Nearby without an origin gets 422 `location_required`, which the app maps to the same "choose an area" state.
2. The user picks an area through `GET /search?type=place`. The choice is stored in DataStore and survives sign-out (FINDING-500). It can never be cleared (FINDING-2004).
3. **Degrades here.** `GET /explore?place_id=` resolves the place to its point and searches 25 km around it (`B:domains/discovery/router.py:57-66,110`; `service.py:472-478`). Demo run (TEST-3513): "South Goa" returned 20 places including 2 tagged North Goa, and no Nearby Favourites, although 6 exist around Palolem, Agonda and Cola in South Goa. Community Footprints uses the same circle; Local Awareness uses the boundary; Quiet Nearby uses the point with 15 km. **FINDING-3502.**

### S17-03 Explore, scroll all sections (JOURNEY-2003)

`ExploreViewModel.load` → `NetworkExploreRepository.explore` (`A:core/data/.../discovery/DiscoveryRepositories.kt:54-70`) → `CachedReads.read` (network first, cache only on failure; `A:core/data/.../cache/CachedReads.kt:55-73`) → `GET /explore` (`B:domains/discovery/router.py:77-157`). The demo run returned 6 Nearby Favourites and 20 Discover items, and the JVM client mapped them (TEST-3510, TEST-3515). **Stops at rendering:** `ExploreHome.sections` (`ExploreViewModel.kt:184-189`) is never drawn; the screen shows the Hidden Gems hero and three cards (FINDING-510, 2016). Plus users also request 50 Hidden Gems to show one (FINDING-536).

### S17-04 Hidden Gems (JOURNEY-2004), deferred

Status UNDER DEVELOPMENT — INTENTIONALLY DEFERRED. Free users get 403 `plus_required`; the demo Plus account got 5 gems. Observations, including gems offered to free users in Quiet Nearby and search, are in `TMP/hidden-gems/G.md`. None is filed as a defect.

### S17-05 Local Experiences (JOURNEY-2005)

Not present on either side. `GET /api/v1/local-experiences` returns 404. The approved repository spec excludes it and Local Awareness replaces it; the audit brief lists it. This is the open product decision in FINDING-1025 and FINDING-2009.

### S17-06 Quiet Nearby (JOURNEY-2006)

Request sequence, as `QuietNearbyViewModel.load` makes it (`A:feature/quietnearby/.../QuietNearbyViewModel.kt:188-259`):

1. `GET /explore` for the area. The hero is the first Nearby Favourite with a credited photo (line 215).
2. `GET /quiet-nearby?destination_id=<hero>&fetch=demand` on the first load of each ViewModel, `fetch=cache` later (lines 155, 216; `A:core/data/.../crowd/CrowdRepositories.kt:91-103`).
3. `GET /destinations/{id}` for each shown alternative without a credited photo, because `QuietAlternative` has no attribution (lines 262-292; FINDING-2500).
4. Up to two more carousel pages with `fetch=cache`, each with its own photo look-ups.

Measured on the sandbox server: 9 requests for one load on the synthetic fixture and 11 on the demo fixture (counts only; latency is not reported).

Server side: `B:domains/crowds/router.py:433-539` → `quiet.candidates` (200 nearest, `B:domains/crowds/quiet.py:53-63`) → `quiet.rank` (lines 66-168) → `engine.conditions_for` (`B:domains/crowds/engine.py:311-348`).

Where it breaks or degrades:

| Point | Effect | Finding |
|---|---|---|
| Hero source | The hero needs a place saved by 3 distinct users. A launch database has none, so the hero card and its controls are missing | 511, 3001 |
| Crowd source | No current crowd source is enabled by default, so every alternative is "unverified" | 1002 |
| Distance | Alternative cards show the distance from the hero as "2.3 km", reading as distance from the user (demo: Cola Beach "2.3 km" is 7.9 km away) | **3500** |
| Duplicates | Two rows for one place can both be shown (demo: "Aguada Beach" twice, 136 m apart) | **3501** |
| Comparison | A contributor estimate is called "verified quieter" than an authorized observation | 1004 |
| Labels | Estimated values on the hero and cards have no "estimated" qualifier | 513 |
| Empty | Empty state has no way to change area | 2011 |

### S17-07 Destination with live crowd (JOURNEY-2007)

`DestinationViewModel` observes `NetworkDestinationRepository.observeDestination` (cached copy first, then network; `DiscoveryRepositories.kt:122-142`) → `GET /destinations/{id}` → crowd from `engine.conditions_for`, which reads the BestTime cache (`B:domains/crowds/besttime/read.py:96-147`). Crowd insights adds `GET /crowds/conditions?destination_id&fetch=demand`.

With a synthetic BestTime live row the chain is correct (TEST-3503, TEST-3508): `status=estimated`, `basis=provider_live`, `source=besttime`, `confidence=null` → `Live(LOW)` with the BestTime credit (`A:feature/destination/.../DestinationScreen.kt:341-356`), and `Unavailable` one second after `valid_until`. With the provider disabled, the demand call returned `unavailable/provider_disabled` and spent nothing.

**Depends on unavailable infrastructure:** BestTime is off by default (FINDING-1002). Once on, every screen open requests `fetch=demand` (FINDING-524) and anonymous callers can trigger it (FINDING-1010).

### S17-08 Destination with estimated crowd (JOURNEY-2008)

Same chain. A contributor estimate (`rova_contributor_sample`) is labelled "Estimated" on the destination page. No producer of such estimates is enabled by default (FINDING-1002). The Quiet Nearby hero and cards show the bare level (FINDING-513). Demo values (`basis=simulated`) carry no "Simulated" label: `CrowdDisplay.simulated` is computed but never read (FINDING-525).

### S17-09 Destination without crowd (JOURNEY-2009)

Works. No row → `unavailable/no_recent_data`; expired row → `unavailable/stale`; typical week only → `Typical(MODERATE)`; provider closed → `Closed`; demo low sample → `unavailable/insufficient_sample`. Android never shows any of them as a current level (TEST-3503, TEST-3508; consistent with Agent E's TEST-2507). The remaining risk is a level with `valid_until=null`, which Android would treat as current forever (FINDING-514); the backend does not emit it (FINDING-2503).

### S17-10 Quieter alternative (JOURNEY-2010)

Same chain as S17-06; tapping an alternative opens the destination (S17-07 to 09). The selection rules held at runtime on 55 demo origins (TEST-3512): every `verified_quieter` was strictly lower than its origin; no closed or out-of-radius place was offered; no unverified place carried a "less crowded" reason. The defects are FINDING-3500, 3501 and 1004. Details: `10-crowd-intelligence/QUIET_ALTERNATIVE_AUDIT.md`.

### S17-11 Search (JOURNEY-2011)

`SearchViewModel` → `NetworkSearchRepository.search` (`DiscoveryRepositories.kt:84-105`) → `GET /search` (`B:domains/discovery/router.py:347-398`). Page 2 repeated 4 of 20 page-1 results (demo; FINDING-1012). An 81-character query got 422 while Android allows 100 (FINDING-528). Errors have no retry (FINDING-529). Alternative names are not searched (FINDING-1517).

### S17-12 Filters and changing locations (JOURNEY-2012)

No destination filters, sorting or suggestions exist (`FEAT-2012`, not present). The only filters are Local Awareness category and Community Footprints sort. Changing to a chosen area re-loads every tab, with the scope problem of FINDING-3502. Returning to device location is impossible (FINDING-2004).

### S17-13 Save and reopen destination (JOURNEY-2013)

1. Bookmark → `DestinationViewModel.toggleWishlist` (optimistic, `DestinationViewModel.kt:117-139`) → `OfflineFirstWishlistRepository.add` writes Room and a pending mutation (`A:core/data/.../wishlist/OfflineFirstWishlistRepository.kt:79-89`).
2. Sync replays `PUT /wishlist/{id}`, then pulls `GET /wishlist?since=` (lines 176-228).
3. Runtime (TEST-3504): PUT 200 twice (idempotent); detail `in_wishlist=true`; **after an API restart** the delta still contains the save; DELETE 204; the next delta carries the tombstone.
4. **Breaks at scale (TEST-3511).** With 101 saves, page 1 returns 100 and page 2 returns HTTP 500 (FINDING-1000). `fetchAll` returns that failure and `pullChanges` applies nothing, so a new device never receives any of the user's saves.
5. Saved rows show no crowd or distance although the server sends crowd objects (FINDING-516). Saves are not pulled after sign-in until a list screen opens (FINDING-517).

### S17-14 Community Footprints (JOURNEY-2014)

Runtime (TEST-3506): consent sent with Android's placeholder version `pending-b13` was accepted (FINDING-503); `POST /footprints` with a fix at the place returned 201, `location_verified=true`, `visibility=community`; another user saw it with no author fields; a reaction sent twice counted once and **persisted across an API restart**; it appeared in My Footprints; the server accepts a flag (204), but Android has no report control (FINDING-539, 2006).

Gaps: the feed is empty for the first users and cannot be seeded truthfully (FINDING-3001); My Footprints fails on page 2 and after a destination is deactivated (FINDING-1000, 1001); owners cannot see their own pending photos (FINDING-512); photo URLs depend on `ROVA_API_BASE_URL` (FINDING-2502).

### S17-15 Community profile and post (JOURNEY-2015)

Not present. `GET /api/v1/users/{id}` and `GET /api/v1/posts` return 404; footprints are anonymous. This blocks the planned ~100 seeded profiles until the product owner chooses a content form (FINDING-1015, 1502, 2008; Workflow 2 decision PD-1).

### S17-16 Refer a Friend (JOURNEY-2016), broken

The Explore card opens the Creator Programme application (FINDING-2003). In live, applying returns 503 `creator_terms_not_published`. Only approved creators get a code. The friend has no screen to enter it: `applyReferralCode` exists (`Services.kt:542`) but nothing calls it (FINDING-2002, 504). The backend side works: in the demo run a newcomer applied the creator's code through the API and got 201. Creator referrals also fail on page 2 (FINDING-1000).

### S17-17 Edit profile (JOURNEY-2017)

Works. `EditProfileViewModel` → `PATCH /me` (`A:core/data/.../account/AccountRepositories.kt:87,169`; `B:domains/users/router.py:39-56`). The name persisted across an API restart in both runs (TEST-3505); an empty name is refused with 422. Only the display name exists (FINDING-1015).

### S17-18 Pull-to-refresh with a valid cache (JOURNEY-2018)

Explore and Quiet Nearby only (other lists have none, FINDING-521). Refresh always makes a full request: `CachedReads.read` is network-first and the server sends no `Cache-Control` or `ETag`; the body says `max_age_seconds=300` (TEST-3500, TEST-3510). Quiet Nearby refresh sends `fetch=demand` again (`QuietNearbyViewModel.kt:183-185`; FINDING-524). Request counts and cost are Agent H's subject.

### S17-19 Switching bottom tabs (JOURNEY-2019)

Static only. Tabs use `saveState`/`restoreState` (`A:app/src/main/kotlin/com/rova/app/ui/RovaAppShell.kt:239-246`), so ViewModels survive, and later Quiet Nearby reloads use `fetch=cache` (`QuietNearbyViewModel.kt:155`). Smoothness and real request counts need a device (TEST-3516 BLOCKED).

### S17-20 Returning after backgrounding (JOURNEY-2020)

Static only. Crowd expiry is evaluated only when a composable recomposes, and only map discovery refreshes on a timer (FINDING-514). Open lists do not refresh (FINDING-521). Drafts are lost on process death (FINDING-532).

### S17-21 Unreliable connectivity (JOURNEY-2021)

Runtime on the JVM client (TEST-3509): a closed port gives `RovaError.Offline` (`A:core/network/.../call/SafeApiCall.kt:72-73`); a missing base URL gives `NotConfigured(api)`. `CachedReads` serves a cached copy as stale for Offline, 5xx and 429 (`CachedReads.kt:193-197`; static). Crowd reads are never cached, so crowd is "unavailable" offline, by design. Explore without a cached copy hides its entry points (FINDING-2010). The offline banner and stale labels need a device.

### S17-22 Continuing after auth expires (JOURNEY-2022)

Runtime across the stack (TEST-3507, TEST-3508, TEST-3515): the production `TokenRefreshAuthenticator` received 401 `token_expired`, called the real `/auth/refresh` once, retried and got 200; the next call needed no refresh. Any other 401 maps to `SessionExpired` and revokes locally; the shell then opens Sign-in with a cleared back stack (`RovaAppShell.kt:127-133`, static). **Degrades:** presenting a spent refresh token returns `refresh_token_reused` and revokes the whole session (FINDING-1019), so a refresh retried after a lost response signs the user out.

### S17-23 Fresh unpopulated database (JOURNEY-2023)

Runtime (TEST-3500): 25 requests, no unexpected status. Every surface returns an explicit empty or unavailable reason, and nothing is invented. The app is empty; Quiet Nearby's empty state is a dead end (FINDING-2011); Offline Maps is empty until packages are built (FINDING-3003). Load-order constraints for seeding are in FINDING-1518.

### S17-24 Representative populated fixtures (JOURNEY-2024)

Runtime (TEST-3510, TEST-3515) with the repository's demo fixture: 303 destinations (301 found by the viewport sweep, 75 with a credited photo), 137 seeded with simulated crowd history (55 had a current level when queried), 52 footprints, 13 tips, notifications and referrals. Every launch surface returned content. Android draws no demo or "simulated" label (FINDING-525). Production has no equivalent content yet (FINDING-3000).

## 4. Additional journeys found by Agent D

| Journey | Outcome | What G checked |
|---|---|---|
| JOURNEY-2025 Sign in with Google | Works with defects | Server runtime with synthetic JWKS (TEST-3501) |
| JOURNEY-2026 Intro and setup | Works | Server PATCHes runtime |
| JOURNEY-2027 Session restore | Not traced by G | Static in D |
| JOURNEY-2028 Sign out | Works with defects | Logout runtime: refresh and access both `session_revoked` (TEST-3507) |
| JOURNEY-2029 Export and delete account | Not traced by G | Agent I's scope |
| JOURNEY-2030 Local Awareness tip | Works with defects | Reads runtime; posting not run |
| JOURNEY-2031 Leave, edit, delete a footprint | Works with defects | Create runtime; edit and delete not run |
| JOURNEY-2032 Points wallet | Not traced by G | |
| JOURNEY-2033 Offline region | Depends on unavailable data | 0 regions without operator-built packages |
| JOURNEY-2034 Plus purchase | Depends on unavailable infrastructure | Live plans return `purchasable=false` |
| JOURNEY-2035 Creator Programme | Broken in live | 503 `creator_terms_not_published` |
| JOURNEY-2036 Notifications and crowd alerts | Works with defects | Inbox read in demo; no push (FINDING-2007) |
| JOURNEY-2037 Deep links | Works with defects (static) | |
| JOURNEY-2038 Theme and appearance | Not traced by G | |
| JOURNEY-2039 Support and licences | Works with defects | Live contact returns null addresses |
| JOURNEY-2040 Change area and return | Broken | FINDING-2004, 3502 |
| JOURNEY-2041 Crowd contribution opt-in | Depends on unavailable infrastructure | 503 without a disclosure version |
| JOURNEY-2042 Navigate | Works (static) | |
| JOURNEY-2043 Crowd map | Depends on unavailable infrastructure | Needs a map style URL |
| JOURNEY-2044 Enter a referral code | Broken | Backend accepts (201); no screen |
| JOURNEY-2045 Report community content | Broken for footprints | Server 204; no Android control |

## 5. What could not be verified

- Anything drawn on screen: layouts, labels, empty and offline states, navigation, tab switching, backgrounding, process death. There is no Android SDK, emulator or device (TEST-3516 BLOCKED).
- Room, DataStore and WorkManager behaviour (wishlist queue replay, sync triggers, cache expiry on disk).
- Real BestTime, Google, Play, FCM and storage behaviour. Only synthetic or disabled providers were used.
- Behaviour on the real venue catalogue. The demo snapshot and synthetic rows stand in for it; the private catalogue dump was not available.
- Latency and frame timing. The harness records sandbox timings in the run files, but they are not measurements of the product and are not reported.
