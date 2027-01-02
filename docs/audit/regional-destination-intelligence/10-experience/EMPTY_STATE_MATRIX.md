# Empty, error and unavailable state matrix

`main` at `63bcb0e`, 2026-12-31. All rows are STATICALLY VERIFIED from source; no screen was rendered. Quoted text is
the string in the resources today. "Proposed" wording is a draft that needs product-owner approval.

`AF/` = `android/feature/`; `QN/` = `android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/`.
"Honest" asks whether the state can lead a user to a false belief: **Yes** = no false belief, **Partly**, **No**.

## 1. Explore

| Condition | Shown today | Source | Honest | Gap | Proposed |
|---|---|---|---|---|---|
| Normal, any location | Hidden Gems hero, Local Awareness, Footprints, Referral. No places | `AF/explore/.../ExploreScreen.kt:179-196` | Partly | No destinations (FINDING-510) | Destination list from `discover` |
| No permission and no chosen area | "Choose an area to explore" / "ROVA does not know where you are. Allow location in Settings or choose an area." + Choose area | `ExploreScreen.kt:138-149` | Yes | No Settings button; search icon and cards hidden | Keep; list supported areas |
| Location services off or no fix | Same as above | `ExploreViewModel.kt:265-269` | Partly | Says nothing about GPS being off | Name the cause |
| Outside supported area | Same home as normal | `ExploreViewModel.kt:312-317` | No | Implies coverage | "ROVA isn't available around you yet" |
| No destinations in radius (`no_destinations_in_area`) | Same home; reason never read | `BE/domains/discovery/router.py:139`; `toHome` drops empty sections | No | Silent | Render the reason |
| Loading | Skeleton cards | `ExploreScreen.kt:151-162` | Yes | | |
| Offline with cache | Offline banner + cached home; "Saved <time>" | `UiStateContent.kt:44-50`; `ExploreScreen.kt:187-193` | Yes | | |
| Offline, no cache | "You're offline" + retry | `UiStateContent.kt:51-57` | Yes | | |
| Server error | "Something went wrong" replaces the home | `UiStateContent.kt:74-80` | Yes | | |
| Free user taps Hidden Gems | Plus popup | `ExploreViewModel.kt:294-299` | Partly | Largest tile is a deferred feature | Product decision |

## 2. Quiet Nearby

| Condition | Shown today | Source | Honest | Gap | Proposed |
|---|---|---|---|---|---|
| No community favourite (launch default) | Title, "Take me to…", "Nearby Alternatives" tiles. No hero, favourites, map link, insights or alert control | `QN/QuietNearbyScreen.kt:342-461`; `QuietNearbyViewModel.kt:262-267` | Partly | "Alternatives" to nothing | Curated or nearest hero |
| No favourite and no alternative | "No popular places found" / "ROVA has no popular places with crowd data for this area yet." | `QuietNearbyViewModel.kt:296`; `QN/QuietNearbyScreen.kt:254-255` | Partly | Also shown where ROVA does not operate | Unsupported-area or "nothing within 15 km" |
| Alternatives without current evidence (`unverified_only`) | Tiles "No data · N km"; info icon dialog | `QN/QuietNearbyScreen.kt:404-413`, `453-455` | Partly | No banner; heading implies quieter; typical value discarded | Banner and "Typically …" |
| Hero but no alternative | "No alternatives found nearby." | `QN/QuietNearbyScreen.kt:457-459` | Partly | No reason (closed, busy, none similar) | State the reason |
| Alternatives request failed | "Alternatives could not be loaded." | same | Yes | No retry button in the section | Pull to refresh hint |
| Hero with no crowd data | Badge "No data", empty meter | `QN/CrowdViews.kt:86-120` | Yes | | |
| Hero with typical only | "Typically quiet/moderate/busy" + BestTime.app | `CrowdViews.kt:107-108` | Yes | | |
| Live unavailable, typical present | "Typically …" + "Live data temporarily unavailable" | `CrowdViews.kt:111-112` | Partly | UX-07 | Mapped venues only |
| Value expired on screen | Level removed | `CrowdViews.kt:95-96` | Yes | | |
| Refresh failed | "Couldn't refresh. Showing earlier results." | `QuietNearbyViewModel.kt:258-260` | Yes | | |
| No area | "Choose an area" / "ROVA needs your location or a chosen area to show crowd insight. Nothing is assumed." | `QN/QuietNearbyScreen.kt:274-284` | Yes | | |
| Signed out, taps save | "Sign in to save places" | `QuietNearbyViewModel.kt:382-385` | Yes | | |
| Alert without consent | "Crowd alerts need your consent. Turn on crowd alerts in Settings, then try again." | `QuietNearbyViewModel.kt:455-465` | Yes | | |
| No photo | "Photo unavailable" or category artwork | `QN/QuietNearbyScreen.kt` `PhotoOrPlaceholder`; `QN/Postcard.kt:9-24` | Partly | Artwork may read as the place | Mark as illustration or use real photos |

## 3. Destination page and Crowd Insights

| Condition | Shown today | Source | Honest | Gap | Proposed |
|---|---|---|---|---|---|
| No cached data | "Crowd data unavailable", empty meter | `AF/destination/.../DestinationScreen.kt:255-261` | Yes | No fetch from this page (UX-06) | Fetch or "Check now" |
| Typical only | "Typically …" · BestTime.app | `DestinationScreen.kt:355-366` | Yes | | |
| Closed | "Closed now" / "Usually closed at this hour" | `android/core/model/.../Crowd.kt:142-146` | Yes | Unreviewed hours feed it (FINDING-1006) | Reviewed hours |
| Temporary provider reason | "Live data temporarily unavailable" | `Crowd.kt:128,143` | Partly | UX-07 | Mapped venues only |
| Expired level | "Out of date" | `DestinationViewModel.kt:65-70` | Yes | | |
| No photo | Placeholder | `DestinationScreen.kt:398-404` | Yes | Not premium | Content |
| No description or hours | About section hidden or "Place information" | `DestinationScreen.kt:192-193`, `295-306` | Yes | Thin page | Content |
| No related places | Section hidden | `DestinationScreen.kt:311` | Yes | | |
| Deleted destination | "This item is no longer available." | `UiStateContent.kt:99` | Yes | | |
| Insights, free user | Compact "Crowd forecasts are part of ROVA Plus" | `CrowdInsightsViewModel.kt:169-176` | Yes | Sells a forecast that does not exist for launch places | Hide where no history |
| Insights, Plus, no history | "There is not enough crowd history for this place yet." | `ci_reason_insufficient_history` | Yes | Paying users get nothing at launch (HYPOTHESIS) | Do not sell until data exists |
| Insights, model failed | "The forecast did not pass ROVA's accuracy checks, so it is not shown." | strings | Yes | | |
| Community presence | Nothing rendered | `InsightsPlace.community` null | Yes | | |

## 4. Search, map and other tabs

| Surface and condition | Shown today | Honest | Gap | Proposed |
|---|---|---|---|---|
| Search, under 2 characters | "Type at least 2 characters." | Yes | No suggestions or supported areas | Show supported areas |
| Search, no match | "No results" | Partly | Same for unsupported and misspelt | "Not on ROVA yet" |
| Search, "Bangalore"/"Bombay" | Unrelated places (SIMULATED, `R/09-seeding/` section 3) | No | No aliases | Alias match |
| Map with no centre | Empty map state | Yes | Reachable at launch only from a destination page | |
| Local Awareness, none | "No tips here yet" / "Nobody has shared a tip for this area yet." | Yes | Certain at launch | Seeded, labelled community content |
| Local Awareness, no area | "Choose an area or allow location to see community tips nearby." | Yes | | |
| Footprints, none | "No footprints yet" / "Nobody has shared a footprint here yet." | Yes | Certain at launch | |
| Hidden Gems, Plus, none | "No hidden gems found in this area yet." | Yes | Deferred feature | |
| Wishlist, none | "No saved places yet" | Yes | | |
| Notifications, none | "No notifications yet. Crowd alerts and account updates appear here." | Partly | Alerts cannot be created at launch (UX-02) | |
| Notification settings, no alerts | "Turn one on from a place's crowd details." | **No** | No such control exists there; only the Quiet Nearby hero dialog | Add the control or change the text |
| Offline maps, none | "No offline maps yet" | Yes | | |

## 5. States that do not exist

| Missing state | Needed by scenario |
|---|---|
| Area not supported / not yet launched | 2, 7 |
| Everything nearby is busy | 9 |
| No quieter place found (checked) vs. no data (unknown) | 10 |
| No similar place nearby | 10 |
| Alternatives closed now | 9, 10 |
| Distance reference ("from you" / "from <area>") | 6, FINDING-3500 |

Proposed wording for these is in `R/06-recommendations/FALLBACK_STRATEGY.md` section 2 and
`R/09-seeding/UNSUPPORTED_LOCATION_EXPERIENCE.md` section 5.
