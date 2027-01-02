# Unfinished interactions (Agent D)

Snapshot `21b66d1`. Static reading only. Paths are under `android/` unless they start with `backend/`. Finding details are in `PRODUCT_FINDINGS.json`.

## 1. Defects and incomplete features

| Interaction | What happens | Evidence | Finding | Sev |
|---|---|---|---|---|
| Tap "Terms" or "Privacy" on sign-in | Nothing | `feature/auth/.../SignInScreen.kt:127-130` | 2005 | P1 |
| Open a privacy policy from Settings | No row | `feature/settings/.../strings.xml:15` (unused string) | 2005 | P1 |
| Return to "near me" after choosing an area | Impossible | `feature/search/.../SearchViewModel.kt:139-148` | 2004 | P1 |
| Enter a friend's referral code | No screen | `core/data/.../PlusRepositories.kt:174-178` | 2002 | P1 |
| Report a community footprint | No control | `core/network/.../Services.kt:434` (uncalled) | 2006 | P1 |
| Receive a push notification | Never arrives | `core/data/.../CachedNotificationRepository.kt:172` (uncalled) | 2007 | P1 |
| Open 3D terrain as a Plus user | Toast "unavailable" | `feature/offlinemaps/.../OfflineViewer.kt:140-146` | 2000 | P1 |
| Open a crowd forecast after buying Plus | "Unavailable" until a model validates | `backend/app/domains/crowds/router.py:353-395` | 2001 | P1 |
| Tap "Refer a Friend" | Creator application, often disabled | `feature/explore/.../ExploreFeatureEntry.kt:37` | 2003 | P2 |
| Search or open cards when Explore has no area or fails | Controls are gone | `feature/explore/.../ExploreScreen.kt:118-127,157-199` | 2010 | P2 |
| Change area from Quiet Nearby empty state | No action | `feature/quietnearby/.../QuietNearbyScreen.kt:202-216` | 2011 | P2 |
| Allow location from a discovery screen | No prompt | `feature/explore/.../ExploreScreen.kt:131-141` | 2012 | P2 |
| Tap a Help topic | Nothing; shows raw code | `feature/support/.../HelpSupportScreen.kt:213-236` | 2013 | P2 |
| See the app icon | Placeholder | `app/src/main/res/mipmap-anydpi/ic_launcher.xml:4-5` | 2015 | P2 |
| Open a footprint or tip link on cold start | Not found | `core/data/.../CommunityRepositories.kt:117-125,217-223` | 2014 | P3 |

## 2. Smaller items (not filed as findings)

| Item | Evidence |
|---|---|
| Wishlist empty-state "Explore" leads to a tab that lists no destinations | `feature/wishlist/.../WishlistScreen.kt:93,162` |
| Footprint submit is disabled until a sticker or photo is chosen, with no hint on the button | `feature/footprints/.../FootprintScreens.kt:452,479` |
| Crowd alert without consent shows a message telling the user to go to Settings; there is no link | `feature/quietnearby/.../strings.xml:40` |
| Rewards use both "FP" and "points" for the same balance | `FootprintScreens.kt` rewards card vs `RewardCatalogue.kt` |
| Opening hours are visible only inside the Place information dialog | `feature/destination/.../DestinationScreen.kt:306-322` |
| "Select area on map" for offline regions is not built (no entry point passes null) | `OfflineMapsViewModels.kt:221-228` |

## 3. Deliberately disabled or gated (not defects)

| Item | Reason |
|---|---|
| Explore shows no Nearby Favourites or Discover sections | Owner rule, `docs/android/OWNER_UI.md:7` |
| No notification bell on main tabs | Owner rule, `docs/android/OWNER_UI.md:6` |
| Bag, book and hotel rewards show "Unavailable" | Seeded disabled with stock 0 (`backend/migrations/versions/20261221_0006_rewards.py:21-25`) |
| Creator applications closed | Terms not published (B-17); the card mismatch is FINDING-2003 |
| Offline route preview has no turn guidance | Stated on screen |
| Public crowd reporting | Disabled pending validation and legal decisions (`docs/BLOCKERS.md` S4-B3) |

## 4. Configuration-gated (need owner input before live use)

| Capability | Missing | Source |
|---|---|---|
| Sign-in | OAuth client IDs (FINDING-2017) | B-01, A-AUTH-01 |
| Purchases | Play products; `billing.channel` defaults to `none` | B-02, `app/build.gradle.kts:105` |
| Push | Firebase project | B-04, A-PUSH-01 |
| Online maps | `maps.styleUrl` and hosting | B-07, B-10 |
| Support email buttons | Owner addresses | B-06 |

## 5. Deferred and excluded

- **Hidden Gems:** under development, intentionally deferred. Not listed as unfinished here; see `TMP/hidden-gems/D.md` and K's status report.
- **Excluded by the approved spec:** Local Experiences, booking, trekking, group travel, AI itineraries, agency portal, public traveller tracking.
- **Not present and not in the approved scope:** community profiles and posts (see FINDING-2008), destination filters, search suggestions, destination sharing.
- **Future ambitions (spec §2):** no UI for any of them was found in the screens or routes read.
