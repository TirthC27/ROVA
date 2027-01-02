# Broken connections (Agent G, Phase 3)

Snapshot `21b66d1`. A broken connection is a place where both sides have code for a step, but the step fails, loses information or means different things on each side. Functionality that is missing on one or both sides is in `MISSING_FUNCTIONALITY.md`.

"Runtime" means the failure was reproduced over real HTTP against the audited server in this phase (tests in `TMP/tests/G.json`) or by an earlier agent (test ID given). "Static" means it was read in source.

## 1. Connections that fail

| # | Connection | Android side | Backend side | What happens | Evidence | Finding |
|---|---|---|---|---|---|---|
| 1 | Wishlist full sync for more than 100 saves | `OfflineFirstWishlistRepository.fetchAll` follows `next_cursor` with `limit=100` (`android/core/data/.../wishlist/OfflineFirstWishlistRepository.kt:210-228`) | `GET /wishlist` cursor (`backend/app/domains/engagement/router.py:72-110`) | Page 2 returns HTTP 500. `fetchAll` returns the failure and `pullChanges` (lines 176-208) applies nothing, so a new device receives none of the user's saves | Runtime: TEST-3511 (101 saves, page 2 = 500) | FINDING-1000 (P1) |
| 2 | Page 2 of My Footprints, notifications, creator referrals | `collectAllPages` / load more | Same cursor defect | HTTP 500 on page 2 | Runtime: TEST-1010 to 1013 (B), TEST-2506 (E) | FINDING-1000 |
| 3 | My Footprints after a visited destination is deactivated | `listMyFootprints` | `GET /footprints` | HTTP 500 for that user until the row is fixed | Runtime: TEST-1015 (B), TEST-1507 (C) | FINDING-1001, FINDING-1500 |
| 4 | Retried token refresh | If a refresh response is lost, the client still holds the old refresh token and presents it again on the next 401 (`android/core/network/.../auth/TokenRefreshAuthenticator.kt:44-108`) | Single-use refresh tokens; reuse revokes the session (`backend/app/domains/auth/service.py:108`) | The user is signed out. Reproduced: reuse → 401 `refresh_token_reused`, then the new access token → 401 `session_revoked` | Runtime: TEST-3507; TEST-1021 (B) | FINDING-1019 |
| 5 | Search load-more | `NetworkSearchRepository.search` with `cursor` | Offset cursor over a re-ranked result | 4 of 20 results on page 2 repeat page 1 (demo) | Runtime: TEST-3514; TEST-1018 (B) | FINDING-1012 |
| 6 | Search queries of 81 to 100 characters | Text field allows 100 | `q` max length 80 | 422 `string_too_long` | Runtime: TEST-3514 | FINDING-528 |
| 7 | Sign-in in a live build | `googleWebClientId` empty by default | `ROVA_GOOGLE_OAUTH_CLIENT_IDS` empty by default | Nobody can pass the start gate | Static (config); the backend path itself works at runtime with a configured client ID (TEST-3501) | FINDING-2017, 509, 1018 |
| 8 | Owner's own pending photos | Coil loads image URLs without a bearer token | Pending media visible to the owner only, with a token | Image fails to load for its owner | Static (A) | FINDING-512 |
| 9 | Photo and offline-map URLs | Uses absolute URLs from the server | Built from `ROVA_API_BASE_URL`, default `http://localhost:8000`, unchecked in live | Broken images and downloads if the variable is missed | Runtime (E: TEST-2502); G's runs set it to the local server | FINDING-2502 |
| 10 | Venue crowd contribution opt-in in live | `setLocationAuthorization` with the server's required disclosure version | 503 `location_disclosure_not_configured` when `ROVA_LOCATION_DISCLOSURE_VERSION` is unset (the live default) | Opt-in cannot complete | Runtime: TEST-3500 | FINDING-1018 |

## 2. Connections that carry a different meaning on each side

| # | Field or parameter | Android reads it as | Backend means | Effect | Evidence | Finding |
|---|---|---|---|---|---|---|
| 11 | `QuietAlternative.distance_m` when the request has `destination_id` | Distance from the user (`AlternativeItem.distanceMeters`, `QuietNearbyViewModel.kt:66-69`; mapped at `CrowdMappers.kt:181`; printed as "X km" at `QuietNearbyScreen.kt:518`) | Distance from the request origin, which is the hero place (`backend/app/domains/crowds/quiet.py:157`, `router.py:452-467`) | Demo: Cola Beach shown "2.3 km" is 7.9 km from the user | Runtime: TEST-3502, 3510, 3512; JVM decode TEST-3508, 3515 | **FINDING-3500** |
| 12 | `place_id` (chosen area) | One area, the same everywhere | Explore and community footprints: point plus radius (`discovery/router.py:57-66`, `engagement/router.py:393-397`); Local Awareness: the boundary (`local_awareness.py:168-170`); Quiet Nearby without a hero: Android sends the point with 15 km | "South Goa" includes 2 North Goa places and none of its southern beaches | Runtime: TEST-3513 | **FINDING-3502** |
| 13 | `verification = verified_quieter` | "Quieter Alternative" label | Lower level, where levels are relative to each venue's own history | A quieter-than claim across venues on incomparable scales | Runtime: TEST-3502; TEST-1016 (B) | FINDING-1004 |
| 14 | Opening hours `status = verified` | Destination shows "Open now"/"Closed now"; Quiet Nearby excludes "closed" places | Any parsed OpenStreetMap value is stamped verified at import | Unchecked hours presented and used as verified | Runtime: TEST-3502 ("Open now (verified hours)" reason); static (B, C) | FINDING-1006, FINDING-1512 |
| 15 | Consent `policy_version` | Sends placeholder `pending-b13` | Accepts any value | Consents recorded against a non-existent policy text | Runtime: TEST-3506 | FINDING-503 |
| 16 | Server error codes | Some codes collapse: invalid referral code → "not found"; suspended account → "session expired" | Distinct codes | Misleading messages | Runtime mapping (E: TEST-2508) | FINDING-2504 |

## 3. Data the server sends that the app drops

| # | Data | Where it is lost | Effect | Evidence | Finding |
|---|---|---|---|---|---|
| 17 | Explore `nearby_favourites` and `discover` sections | Mapped into `ExploreHome.sections` (`ExploreViewModel.kt:184-189`), never drawn | Explore shows no destinations | Runtime decode: TEST-3515 (6 + 20 items mapped) | FINDING-510 |
| 18 | Crowd object on each wishlist entry | Wishlist rows mapped with `CrowdCondition.unavailable` | Saved places show no crowd | Runtime: TEST-3504 (2 of 2 entries carried crowd) | FINDING-516 |
| 19 | `environment.simulated_data` and `basis = simulated` | `showDemoRibbon` and `CrowdDisplay.simulated` computed, never rendered | Demo data looks real | Runtime: TEST-3510, 3515 (`basis=SIMULATED` reached the domain) | FINDING-525 |
| 20 | Quiet Nearby `reasons[].text` | Mapped into `AlternativeItem.reasons`, not drawn on the card | Server explanations ("Open now (verified hours)", "Typically quiet at this hour") never reach the user | Static: `QuietNearbyScreen.kt:509-533` has no reason text | none filed (no harm found); noted in `QUIET_ALTERNATIVE_AUDIT.md` |
| 21 | Photo attribution for alternatives | Not in the contract, so Android hides the photo and fetches each destination again | 3 extra requests per Quiet Nearby page | Runtime: TEST-3502 (9 requests per load), TEST-3510 (11) | FINDING-2500 |

## 4. Connections with a working backend and no Android caller

These are complete on the server and declared in the Android client, but no screen reaches them. Each one is the break point of a user journey.

| Operation | Backend at runtime | Android | Journey | Finding |
|---|---|---|---|---|
| `POST /creators/referrals` (enter a referral code) | 201 for a creator's code (demo, TEST-3510) | `applyReferralCode` declared (`Services.kt:542`), no caller | S17-16, JOURNEY-2044 | FINDING-2002, 504 |
| `POST /footprints/{id}/flags` (report a footprint) | 204 (TEST-3506) | `flagFootprint` declared (`Services.kt:435`), no caller | S17-14, JOURNEY-2045 | FINDING-539, 2006 |
| `PUT /devices/push-token` | Implemented (B) | Declared, never called | JOURNEY-2036 | FINDING-2007, 505 |
| `GET /crowds/typical-week`, `/crowds/heatmap`, `/destinations/{id}/boundary`, `/footprints/community/summary` | Implemented (B, E) | Declared, not reached | n/a | see `05-contracts/UNUSED_ENDPOINTS.md` |
