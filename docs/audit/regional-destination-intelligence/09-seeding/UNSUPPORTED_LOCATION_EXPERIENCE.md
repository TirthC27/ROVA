# Unsupported location experience

Agent I. `main` at `63bcb0e`. Source reading plus one offline simulation; no device, emulator or database was used. Android paths are under `android/`, backend paths under `backend/app/`. "Outside" means a user who is not near a launch cluster: another state, another country, or an unlaunched part of Maharashtra or Bengaluru.

## 1. Verdict

| Can an outside user... | Today | Class |
|---|---|---|
| Search supported destinations | **Partly.** Search works without location and is global; it matches only the primary `name`, and returns every active record, curated or not | STATICALLY VERIFIED (`domains/discovery/service.py` `search`; `feature/search/SearchViewModel.kt:56-101`) |
| Browse supported cities | **No.** There is no list of supported areas; only typed search over all `places` | STATICALLY VERIFIED (`SearchViewModel.kt:78`; no listing route in `domains/discovery/router.py`) |
| Understand availability | **No.** Neither backend nor app has a concept of a supported area | STATICALLY VERIFIED |
| Avoid misleading empty pages | **No** | STATICALLY VERIFIED, section 2 |
| Understand when live crowd data is unavailable | **Mostly yes** in Quiet Nearby and details; Explore says nothing | STATICALLY VERIFIED, section 4 |

## 2. What an outside user sees

| Surface | Behaviour | Evidence |
|---|---|---|
| Explore, any location | Title, Hidden Gems hero, Local Awareness, Footprints and Referral cards. **No destination list, for anyone** (FINDING-510). The server's `no_destinations_in_area` reason is never read | `feature/explore/ExploreScreen.kt:165-198`; `ExploreViewModel.kt:312-317`; `domains/discovery/router.py:133-141` |
| Explore, location denied | "Choose an area to explore" with a button. Clear and honest | `ExploreScreen.kt:138-149` |
| Quiet Nearby, full catalogue loaded | Uncurated venues around the user, anywhere in 14 countries, presented as nearby alternatives | `domains/crowds/quiet.py:53-63`; dump: 1,199,311 active (VERIFIED) |
| Quiet Nearby, only curated records active | "No alternatives found nearby." with no hint that ROVA does not cover the area | `feature/quietnearby/src/main/res/values/strings.xml:50`; `R/06-recommendations/FALLBACK_STRATEGY.md` section 3 |
| Destination search for an unpublished place | With the full catalogue: found and shown with no photo or description. With curation: "No results" | `feature/search/src/main/res/values/strings.xml` |

## 3. Choosing a supported city by hand

The area picker searches `places` by primary name with trigram similarity; `places` has no alternative names and, for these rows, no population, so equal scores are ordered by id (`domains/discovery/service.py` `search`). The result's representative point becomes the search centre.

Top results, from an offline replica of the ranking over the Phase 0 `places` extract (`.agents/tasks/rova-regional-destination-audit/agent-i/place_search_sim.py`). **SIMULATED**: the replica implements pg_trgm's padding and 0.3 threshold in Python; it was not run in PostgreSQL. Record names are VERIFIED.

| Typed | First result | What goes wrong |
|---|---|---|
| `Bangalore` | `Bangala`, a locality 1,319 km away | No Bengaluru record matches |
| `Bengaluru` | `Bengaluru North` district | Its point is 35 km from central Bengaluru; `Bengaluru Urban` ties and comes second. No plain "Bengaluru" record exists |
| `Bombay` | `Bombawari` | No Mumbai match |
| `Mumbai` | `Mumbai` city | Correct; its point is about 17 km north of CSMT |
| `Pune` | `Pune` district | Its point is about 15 km from central Pune |
| `Lonavala`, `Mahabaleshwar`, `Matheran`, `Alibaug` | unrelated villages or an Odisha district | No record exists |
| `Koramangala` | `Kormangala East` | A near-spelling match; location not checked |

Consequence for wave reach, straight-line from each place point to shortlisted records (VERIFIED computation on catalogue coordinates, `agent-i/area_reach.py`; assumes only curated records are published):

| Chosen area | Wave A within 15 km (Quiet Nearby default) | Within 25 km (Explore default) |
|---|---:|---:|
| `Bengaluru North` district (first result for "Bengaluru") | 0 | 0 |
| `Bengaluru Urban` district | 23 | 23 |
| `Mumbai` city | 16 | 28 |
| `Mumbai City District` | 27 | 28 |
| `Pune` district, waves A and B | 2 | 15 |
| `Maharashtra` or `Karnataka` state | 0 | 0 |

So the manual path, which is the only path for an outside user, can return nothing even for a launched city.

## 4. Crowd availability

* The server returns `unavailable` with a reason and never turns missing data into "quiet" (`domains/crowds/router.py:159-161`; `R/03-besttime/EXISTING_INTEGRATION_AUDIT.md` section 5).
* Quiet Nearby shows "Crowd data unavailable" or "No data" (`strings.xml:27`; `R/06-recommendations/FALLBACK_STRATEGY.md`).
* At launch that is every destination, because none is mapped (VERIFIED absence).
* Estimated values can appear unqualified (FINDING-513, integration audit; not re-checked here).

## 5. Proposed experience (not implemented; wording needs approval)

One supported-area list drives everything: code, name, aliases, centre, radius or polygon, and published count.

| Situation | Show | Do not |
|---|---|---|
| Location or chosen area inside a supported area | Normal experience | |
| Outside all supported areas | "ROVA isn't available around you yet. Explore Mumbai or Bengaluru." with one button per supported area | Show uncurated nearby venues or an empty list |
| Inside Maharashtra or Bengaluru but not a launched cluster | "No ROVA destinations here yet. Closest supported area: Mumbai (South Mumbai, Bandra-Juhu)." | Imply the whole state is covered |
| Area picker, empty query | The supported areas first | Require typing |
| Query matching an alias (Bangalore, Bombay, neighbourhood names) | The supported area first | Rank administrative districts above it |
| Name of an unlaunched town | "ROVA doesn't cover Lonavala yet." | Offer a same-sounding village |
| Destination search, no match | "Not on ROVA yet." | |
| Browsing a supported city from far away | Destinations, with distance labelled from the area centre or omitted | Label it distance from the user (FINDING-3500) |
| Crowd data missing | "No live crowd data" plus typical pattern only when it exists and is labelled | "Quiet" |
| Location permission denied | Keep the current choose-area screen, with supported areas listed | Assume a city |

Smallest build, in order:

1. Android shows the supported areas in the picker and in the no-area state (a fixed list of wave A areas with sensible centres). No contract change.
2. The server adds `availability.reason = "area_not_supported"` when the origin is outside. `reason` is a free string in the contract (`contracts/openapi.yaml`, `Availability`), so the schema does not change; clients must be taught to read it.
3. Explore and Quiet Nearby render that state.
4. A supported-areas endpoint, only when the list must change without an app release (contract addition).

No user location needs to be stored for any of this. Counting requests by unsupported area to plan expansion would be new analytics and needs a privacy decision.

## 6. Acceptance tests

| # | Test | Pass |
|---|---|---|
| 1 | Simulated location outside India | Outside-area message; no destination list |
| 2 | Location in an unlaunched Maharashtra town | Unlaunched-area message with a supported option |
| 3 | Permission denied | Choose-area screen lists supported areas |
| 4 | Type Bangalore, Bengaluru, Bombay, Mumbai | Supported area ranks first; its destinations appear in Explore and Quiet Nearby |
| 5 | Pick each supported area | At least 3 destinations on both screens |
| 6 | Search a published destination from outside | Found; details open; no distance claim |
| 7 | BestTime disabled | Every surface says crowd data is unavailable; none says quiet |
| 8 | Offline with no cache | Offline state, not "no destinations" |
