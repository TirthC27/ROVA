# First user experience audit (brief section 19)

Base `main` at `63bcb0e`, audit date 2026-12-31. `origin/android/ui-refresh` (`9302111`) is an ancestor of this
commit, so the screens read here are the current UI-branch screens. **No device, emulator, backend server, database or
provider call was used. Every scenario is a source-reading walkthrough or a labelled offline simulation, not a
device test.**

Companion files: `EMPTY_STATE_MATRIX.md` (every empty and error state), `REGIONAL_USER_JOURNEYS.md` (step-by-step
journeys and simulated lists).

Path prefixes: `BE/` = `backend/app/`; `AF/` = `android/feature/`; `QN/` =
`android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/`; `R/` = this report root.

## 1. Verdict

**No scenario is acceptable for launch as built without conditions. Scenarios 4, 6 and 8 are acceptable with
conditions. Scenarios 1, 2, 3, 5, 7, 9 and 10 are not acceptable.**

| # | Scenario | Verdict | Main reason | Smallest condition to pass |
|---|---|---|---|---|
| 1 | Near Juhu Beach | **Not acceptable** | No destinations on Explore; Quiet Nearby lists places with "No data", starting with Juhu Beach itself | UX-01, UX-02, UX-04, curated content |
| 2 | Central Pune | **Not acceptable** | With wave A only: "No popular places found". With more data: the same defects as 1 | Decide whether Pune is supported; then as 1, or an unsupported-area state |
| 3 | Near Church Street | **Not acceptable** | Church Street is not in the catalogue; a distance list with no crowd data | As 1; add or deliberately omit Church Street |
| 4 | Supported destination, no live observation | **Acceptable with conditions** | The detail page says "Crowd data unavailable" or "Typically …" honestly | Curated photo and description; scheduled typical-week refresh |
| 5 | No other ROVA users nearby | **Not acceptable** | No community favourites means no featured place, no alerts, no crowd badge on Quiet Nearby | A hero that does not depend on other users |
| 6 | Location permission denied | **Acceptable with conditions** | Clear, honest, assumes nothing | Supported areas in the picker; alias search |
| 7 | Outside Maharashtra and Bengaluru | **Not acceptable** | No supported-area state | `R/09-seeding/UNSUPPORTED_LOCATION_EXPERIENCE.md` section 5 |
| 8 | Daily provider budget exhausted | **Acceptable with conditions** | Never shows "quiet"; cached values survive | Honest reason for never-covered venues; sized limits |
| 9 | High-demand weekend | **Not acceptable** | Known-busy places vanish, unknown ones stay, nothing explains it; default caps run out | Busy-state messaging, sized limits, seasonal restrictions |
| 10 | Insufficient data for quieter alternatives | **Not acceptable** | No banner; typical pattern hidden; the user cannot ask about a chosen place | Banner, labels, an entry from the destination page |

The verdicts are judgements (HYPOTHESIS) on top of the statically verified behaviour below. The product owner decides
acceptability.

## 2. The first session every user gets

This path is common to all scenarios (STATICALLY VERIFIED).

1. Google sign-in is required before anything else (`android/app/src/main/kotlin/com/rova/app/ui/AppShellViewModel.kt:129-132`).
2. Intro: "Know the crowds. Find your calm." and "Discover hidden gems."
   (`AF/onboarding/src/main/res/values/strings.xml:6,9`).
3. Name, theme, permissions. A denial never blocks setup
   (`AF/setup/.../SetupPermissionsViewModel.kt`). The theme is also sent as `travel_theme` and changes ranking
   (`android/core/network/.../mapper/AccountMappers.kt:104`).
4. **Explore** shows a title, the Hidden Gems hero and three cards (Local Awareness, Footprints, Referral). It shows
   **no destination and no crowd information** (`AF/explore/.../ExploreScreen.kt:179-196`, `302-344`).
5. **Quiet Nearby** asks `/explore` for community favourites to choose a featured place. A new deployment has none, so
   the tab shows a search pill, the heading "Nearby Alternatives" and tiles (`QN/QuietNearbyViewModel.kt:262-267`;
   `QN/QuietNearbyScreen.kt:342`, `398-416`).

## 3. Findings

| Id | Finding | Evidence | Class |
|---|---|---|---|
| UX-01 | Explore shows no destinations to any user (FINDING-510 is still open). The server returns a distance-ranked `discover` section (`BE/domains/discovery/router.py:81-164`) that the screen never draws | `AF/explore/.../ExploreScreen.kt:179-196` | STATICALLY VERIFIED |
| UX-02 | **Quiet Nearby has no featured place at launch.** `nearby_favourites` contains only places that at least 3 distinct users saved or left a community footprint at (`router.py:111-119`; `core/config.py:147`). Without one, the tab has no crowd badge, no navigate button, no Crowd Insights link, no favourites row and therefore no "View on Map", and **no way to create a crowd alert** (the only control is the hero dialog) | `QN/QuietNearbyScreen.kt:309-312`, `342-384`, `417-434`, `541` | STATICALLY VERIFIED |
| UX-03 | **A user cannot ask for quieter alternatives to a destination they chose.** `quietNearby` is called only by the Quiet Nearby tab, with the favourite hero or the user's point. The destination page has no such entry, and the "Take me to…" pill opens the area picker | `QN/QuietNearbyViewModel.kt:267,318`; `QN/QuietNearbyScreen.kt:340`; `AF/destination/.../DestinationScreen.kt:81-88` | STATICALLY VERIFIED |
| UX-04 | Without a hero, "Nearby Alternatives" is a nearest-places list. With no crowd data every candidate scores alike except distance and theme, so it includes the place the user is standing at, duplicate records and sub-features; with the full catalogue it includes uncurated records | `BE/domains/crowds/quiet.py:76-168`; simulation in `REGIONAL_USER_JOURNEYS.md` | STATICALLY VERIFIED / SIMULATED |
| UX-05 | Unverified tiles show "No data" and discard the typical pattern the server sends. The prepared "no verified quieter place" text is not used anywhere | `QN/QuietNearbyScreen.kt:453-455`; `AF/quietnearby/src/main/res/values/strings.xml` `qn_alternatives_unverified_only` has no reference | STATICALLY VERIFIED |
| UX-06 | The destination page never asks for current data. It shows the cache until someone opens Crowd Insights for that place, so a covered but unfetched venue reads "Crowd data unavailable" | `AF/destination/.../DestinationViewModel.kt:135-148` (no `requestCondition`) | STATICALLY VERIFIED |
| UX-07 | When the budget or request limit is hit on a venue that was never matched, the reason becomes `budget_limited`, and the app says "Live data temporarily unavailable" although the venue may never have data | `BE/domains/crowds/besttime/service.py:659,740`; `BE/domains/crowds/router.py:131-135`; `android/core/model/.../Crowd.kt:128-146` | STATICALLY VERIFIED |
| UX-08 | No screen knows which areas ROVA supports | `R/09-seeding/UNSUPPORTED_LOCATION_EXPERIENCE.md` | STATICALLY VERIFIED |
| UX-09 | Promises the first session does not keep: "Know the crowds" (no launch destination has crowd data), "Discover hidden gems" (deferred; Plus-gated), "Crowd and local alerts" and "Turn one on from a place's crowd details" (no such control there) | strings above; `AF/notifications/src/main/res/values/strings.xml:36`; `R/06-recommendations/QUIET_ALTERNATIVE_AUDIT.md` QA-01 | STATICALLY VERIFIED |
| UX-10 | None of the 184 shortlisted records has a photo or a description. Hero and detail show "Photo unavailable"; tiles may show category artwork that a user could take for a photo of the place | `R/09-seeding/REGIONAL_LAUNCH_MATRIX.csv`; `QN/Postcard.kt:9-24`; `QN/QuietNearbyScreen.kt` `PhotoOrPlaceholder` | VERIFIED (catalogue); HYPOTHESIS (user reading) |
| UX-11 | With no area, Explore replaces the whole screen with the area prompt: the search icon and cards disappear, and there is no button to system Settings although the text mentions Settings | `AF/explore/.../ExploreScreen.kt:126-149`, `228-233` | STATICALLY VERIFIED |

What already works and should be kept: missing data is never shown as quiet or low
(`android/core/model/.../Crowd.kt:81-98`; `R/05-crowd-intelligence/CROWD_SIMULATION_RESULTS.md` S4), expired values
drop on screen, provider data is credited, location is never assumed, and unverified places are never called quieter.

## 4. Scenarios

Common facts, not repeated below: no launch destination has a BestTime mapping (VERIFIED absence,
`R/06-recommendations/QUIET_ALTERNATIVE_AUDIT.md` QA-01); paid calls happen only on an explicit demand for one venue
(`R/08-costs/PAID_REQUEST_OPTIMISATION.md`); first-party presence contributes nothing to any screen
(`R/04-location/CURRENT_LOCATION_ARCHITECTURE.md` section 4). "Curated set" means only Agent B's shortlisted records
are `active`; publishing is a product decision.

### Scenario 1: new user near Juhu Beach

| Item | Answer |
|---|---|
| Can display today | Explore: the common home, no places. Quiet Nearby: up to 10 nearby tiles (2 visible, swipeable), each "No data" with a distance. Curated wave A: Juhu Beach, Carter Road Beach, ISKCON Juhu, … (SIMULATED) |
| Data required | Published curated records with photo, description and reviewed hours; one record for Juhu Beach (two exist); crowd mapping for any level |
| Backend dependencies | `GET /explore`, `GET /quiet-nearby?lat&lon&fetch=demand`, `GET /destinations/{id}` for photos; PostGIS |
| External request necessary | No. Without a hero there is no origin, so `fetch=demand` cannot spend (`router.py:470`) |
| Expected fallback | Curated nearby places clearly labelled "No crowd data", the place the user is at shown as "where you are", not as an alternative |
| Empty sections | All destination content on Explore; Quiet Nearby hero and favourites |
| Potentially misleading | "Nearby Alternatives" with no reference place; Juhu Beach offered to someone at Juhu Beach; two "Juhu Beach" tiles with the full catalogue; with the mountain theme, Gilbert Hill ranks above the beach the user is at (SIMULATED) |
| Recommended improvements | Show destinations on Explore; give Quiet Nearby a hero from the nearest curated destination; suppress the hero, duplicates and parts from its alternatives |
| Acceptable for launch | **No** |

Beaches are also the weakest case for provider data: 0 of 4 beaches had a forecast in ROVA's own probes
(`R/03-besttime/DESTINATION_TYPE_FEASIBILITY.md`; DOCUMENTED), so a Juhu level may never exist.

### Scenario 2: new user in central Pune

| Item | Answer |
|---|---|
| Can display today | Depends entirely on what is published. Wave A only: Quiet Nearby shows **"No popular places found. ROVA has no popular places with crowd data for this area yet."** (no candidate within 15 km, SIMULATED). Waves A+B or full catalogue: nearest places around Shaniwar Wada with "No data" |
| Data required | A decision on Pune (it is wave B in `R/02-geography/LAUNCH_SCENARIOS.md`); if supported, 15 or more curated records with content |
| Backend dependencies | As scenario 1 |
| External request necessary | No |
| Expected fallback | Not launched: "ROVA isn't available around you yet", with supported areas. Launched: as scenario 1 |
| Empty sections | Explore destinations; Quiet Nearby hero and favourites; under wave A, everything |
| Potentially misleading | "No popular places with crowd data **yet**" reads as a data gap, not as "Pune is not supported". With the full catalogue the fort's own entry garden is offered as an alternative (SIMULATED) |
| Recommended improvements | Unsupported-area state until Pune launches |
| Acceptable for launch | **No** in either case as built |

### Scenario 3: new user near Church Street, Bengaluru

| Item | Answer |
|---|---|
| Can display today | Explore: no places. Quiet Nearby: with the curated set, Saint Mark's Cathedral, Garuda Mall, Museum of Art and Photography, …; with the full catalogue, Shrungar Shopping Center, small galleries and a park (SIMULATED). All "No data" |
| Data required | Church Street itself has no catalogue record (`R/02-geography/PROPOSED_DESTINATION_SHORTLIST.csv` RB-044): owner approval and sourced coordinates, or an explicit omission |
| Backend dependencies | As scenario 1 |
| External request necessary | No on open. Opening Crowd Insights on a place can trigger up to 3 credits |
| Expected fallback | Curated central places, grouped or labelled by type |
| Empty sections | As scenario 1 |
| Potentially misleading | A church, a mall and museums offered as "alternatives" to being on a shopping street; with the full catalogue the nearest 200 reach only 3.0 km (SIMULATED) |
| Recommended improvements | As scenario 1; dining and shopping streets need records or a stated gap |
| Acceptable for launch | **No** |

### Scenario 4: supported destination with no BestTime live observation

| Item | Answer |
|---|---|
| Can display today | Destination page: name, map preview, "Crowd data unavailable", or "Typically quiet/moderate/busy · BestTime.app" when a typical week under 35 days old is cached (`Crowd.kt:128-146`; `DestinationScreen.kt:255-261`). Crowd Insights: the same, plus a Plus prompt or, for Plus users, "There is not enough crowd history for this place yet" (HYPOTHESIS for the reason code at launch; the model needs ROVA history that does not exist) |
| Data required | Mapping and a fresh typical week; photo, description, reviewed hours |
| Backend dependencies | `GET /destinations/{id}`, `GET /crowds/conditions` (cache, then `demand` from the sheet), `GET /crowds/predictions` (Plus) |
| External request necessary | Only when the Insights sheet opens: live, or first mapping (up to 3 credits) |
| Expected fallback | Live if fresh, else labelled typical, else "unavailable". Never a level without evidence |
| Empty sections | Photo, About, often hours; forecast; community band |
| Potentially misleading | UX-06: "unavailable" for a venue that would have data after one fetch. The typical week expires because Android never refreshes it (BT-002) |
| Recommended improvements | Scheduled week refresh; fetch on the destination page or a visible "check now"; "last updated" for an expired week |
| Acceptable for launch | **With conditions**: curated content and BT-002. The honest "unavailable" itself is acceptable; a launch where most places show it is a product decision |

### Scenario 5: no other ROVA users nearby

| Item | Answer |
|---|---|
| Can display today | Catalogue places, provider data where mapped. Local Awareness: "No tips here yet". Footprints: "No footprints yet". Community presence: nothing (display off by default, `core/config.py:102`). Notifications: empty |
| Data required | None from other users for core discovery; that is the design gap |
| Backend dependencies | `nearby_favourites` needs 3 distinct users per place; presence display needs 10 |
| External request necessary | No |
| Expected fallback | A featured place chosen from curation or distance, never labelled a "favourite" it is not |
| Empty sections | Quiet Nearby hero and favourites, alerts, map link, community sections |
| Potentially misleading | Nothing fabricated. The risk is that the product looks empty, which is the opposite of section 2's "populated from the first user session" |
| Recommended improvements | UX-02: fall back to a curated or nearest hero. Do not seed accounts to manufacture favourites (`R/09-seeding/DESTINATION_SEEDING_PLAN.md:123`) |
| Acceptable for launch | **No**. This is the launch-day state for every user |

### Scenario 6: location permission denied

| Item | Answer |
|---|---|
| Can display today | Explore: "Choose an area to explore. ROVA does not know where you are. Allow location in Settings or choose an area." Quiet Nearby: "Choose an area … Nothing is assumed." After choosing, the normal screens around the area's centre (`R/04-location/BATTERY_AND_PRIVACY_AUDIT.md` section 4) |
| Data required | Area records with sensible centres and aliases |
| Backend dependencies | `GET /search?type=place`, then `/explore?place_id` and `/quiet-nearby?lat&lon` |
| External request necessary | No |
| Expected fallback | The current behaviour |
| Empty sections | All of Explore until an area is chosen |
| Potentially misleading | Distances from an area centre print as bare "km" (FINDING-3500). "Bengaluru" resolves to a district 35 km away with 0 launch places in range; "Bangalore" and "Bombay" find unrelated places (`R/09-seeding/UNSUPPORTED_LOCATION_EXPERIENCE.md` section 3; SIMULATED) |
| Recommended improvements | List supported areas first; alias matching; label distances by reference; keep destination search reachable; add the Settings button |
| Acceptable for launch | **With conditions**: the area picker must lead to launched places |

### Scenario 7: outside Maharashtra and Bengaluru

| Item | Answer |
|---|---|
| Can display today | Explore: the same home as inside, with no hint. Quiet Nearby: with the full catalogue, uncurated places anywhere the catalogue covers; with only curated records, "No popular places found" |
| Data required | A supported-area list (code, name, aliases, centre, radius or polygon) |
| Backend dependencies | None today; the proposal adds `availability.reason = "area_not_supported"` |
| External request necessary | No |
| Expected fallback | "ROVA isn't available around you yet. Explore Mumbai or Bengaluru." |
| Empty sections | Quiet Nearby |
| Potentially misleading | Silence implies coverage |
| Recommended improvements | `R/09-seeding/UNSUPPORTED_LOCATION_EXPERIENCE.md` section 5 (cited, not repeated) |
| Acceptable for launch | **No** |

### Scenario 8: daily provider budget exhausted

| Item | Answer |
|---|---|
| Can display today | Cached live values until the hour ends; typical week where usable; otherwise "Live data temporarily unavailable" on a demanded venue and "Crowd data unavailable" on cached surfaces. Alternatives still list (`R/06-recommendations/FALLBACK_STRATEGY.md` section 3) |
| Data required | Credit ledger, cache |
| Backend dependencies | Ledger reservation before every paid call (`R/08-costs/BUDGET_PROTECTION_AUDIT.md` sections 1 and 3) |
| External request necessary | None possible until 00:00 UTC (05:30 IST), or the next month for the monthly cap |
| Expected fallback | As today, with an honest reason; never mention money to users |
| Empty sections | Live levels for every venue not cached this hour |
| Potentially misleading | UX-07: "temporarily" for never-covered venues, and for a monthly cap that lasts weeks |
| Recommended improvements | Report `budget_limited` as temporary only for mapped venues; size limits (COST-03: defaults 50 a day, 100 a month would stop on day 2 at 100 DAU, ESTIMATED); merge PRs #11, #13, #14 |
| Acceptable for launch | **With conditions**: sized limits and the wording fix. Trust holds; usefulness falls |

### Scenario 9: high-demand weekend

| Item | Answer |
|---|---|
| Can display today | Mapped venues with a live call: "Busy"/"High" with BestTime credit. Quiet Nearby removes candidates known to be busy or moderate, keeps those without data, and calls a provider "low" only "low for this place" (`BE/domains/crowds/quiet.py:91-116`) |
| Data required | Live or typical values; seasonal and temporary restrictions (not modelled) |
| Backend dependencies | Same endpoints; per-user 30 a day and per-IP 30 an hour trigger limits; shared cache and single flight (100 viewers cost 3 credits, `R/08-costs/PAID_REQUEST_OPTIMISATION.md` section 1) |
| External request necessary | Yes for current levels; bounded by the caps, which a weekend is likely to hit (scenario 8; ESTIMATED) |
| Expected fallback | "Nearby places with crowd data are busy now", then better hours, then unlabelled places marked "No crowd data" |
| Empty sections | Alternatives when everything known is busy and nothing else is in range |
| Potentially misleading | A place with no information is shown in preference to a known-busy one, with no explanation (FALLBACK case 4). Closed or restricted places (monsoon orders, police restrictions, unknown hours) can be recommended (case 5) |
| Recommended improvements | Fallback cases 4 and 5; sized limits and a reserved share; curated seasonal restrictions; typical-week values for planning |
| Acceptable for launch | **No**. Weekends are when users most need the answer |

Performance under a weekend load was not tested (no database). The cached-read figures in
`R/08-costs/PAID_REQUEST_OPTIMISATION.md` section 3 are ROVA's own records (DOCUMENTED).

### Scenario 10: insufficient data for reliable quieter alternatives

| Item | Answer |
|---|---|
| Can display today | Server: `availability = unverified_only`. Android: "Nearby Alternatives" tiles with "No data" and an info dialog ("No data means there is no recent, reliable crowd reading … may be just as busy."); or "No alternatives found nearby." (`QN/QuietNearbyScreen.kt:398-461`) |
| Data required | Current evidence on both places to claim "quieter"; BestTime levels are venue-relative and never comparable across venues (`R/06-recommendations/CROWD_COMPARABILITY.md`) |
| Backend dependencies | `GET /quiet-nearby`; 10 of 51 wave A destinations have no compatible curated alternative at all (QA-09) |
| External request necessary | Optional: with a hero, up to 12 credits; without one, none |
| Expected fallback | `R/06-recommendations/FALLBACK_STRATEGY.md` section 4: better time here, crowd alert, labelled compatible places, honest empty state |
| Empty sections | Any verified alternative (every launch destination today) |
| Potentially misleading | The tab name and heading imply the listed places are quieter; the only warning is behind an info icon |
| Recommended improvements | Visible banner (`qn_alternatives_unverified_only`), show "Typically …", add "Quieter nearby" to the destination page, at most three tiles |
| Acceptable for launch | **No** as built. Acceptable with conditions once the banner and labels exist |

This is not an edge case: it is the only case at launch (`FALLBACK_STRATEGY.md` section 1).

## 5. Recommended improvements, in order

Recommendations only; nothing was implemented. Items marked **[PO]** change what users see and need the product owner.

| # | Change | Fixes | Size (judgement) |
|---|---|---|---|
| 1 | **[PO]** Show curated destinations on Explore (the server already sends `discover`) | UX-01; scenarios 1-3 | Android only |
| 2 | **[PO]** Quiet Nearby hero from curation or the nearest destination when there are no favourites | UX-02; scenarios 5, 1-3 | Android, or server ranking |
| 3 | **[PO]** "Quieter nearby" entry on the destination page | UX-03; scenario 10 | Android; contract already supports `destination_id` |
| 4 | Publish only curated, de-duplicated records; exclude parts of the origin | UX-04 | Curation and a server rule |
| 5 | **[PO]** Unverified banner, typical-pattern text on tiles | UX-05; scenario 10 | Android |
| 6 | **[PO]** Supported-area list and unsupported-area state | UX-08; scenarios 2, 7 | Android first, then server reason |
| 7 | Scheduled typical-week refresh; honest budget reason for unmatched venues | UX-06, UX-07; scenarios 4, 8 | Backend |
| 8 | Photos and descriptions for the launch set | UX-10 | Content work (`R/07-enrichment/`) |
| 9 | **[PO]** Align onboarding and notification copy with launch reality | UX-09 | Strings |
| 10 | Authorised BestTime coverage validation before promising levels | All crowd states | `R/03-besttime/CONTROLLED_VALIDATION_PLAN.md`; paid, founder approval |

Items 1 to 3 matter most: without them a user can neither see a destination on the first screen nor ask ROVA's main
question about one.

## 6. Open product decisions

1. Which clusters are published at launch, and is Pune one of them?
2. May Quiet Nearby feature a place that is not a community favourite, and under what heading?
3. Should unverified places be listed at all under "Quiet Nearby"?
4. Is a launch where most destinations say "Crowd data unavailable" acceptable?
5. Is mandatory Google sign-in before any content intended?

## 7. Limits

* No screen was rendered. Layout statements come from Compose source.
* Lists in the journeys are a replica of the ranking over the Phase 0 catalogue extract, with no opening hours and no
  crowd data (SIMULATED). The script is
  `.agents/tasks/rova-regional-destination-audit/agent-x/first_user_sim.py`.
* Backend and Android tests were not run (no PostgreSQL, no Android SDK; `R/00-preflight/RESEARCH_LIMITATIONS.md`).
