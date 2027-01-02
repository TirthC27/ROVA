# Geographic radius strategy for quieter alternatives

Agent F. Audit base `main` at `63bcb0e`. Counts come from real catalogue records
(`rova_catalogue_2026-12-26.dump`, India rows extracted in Phase 0) and Agent B's candidate list
(`02-geography/PROPOSED_DESTINATION_SHORTLIST.csv`). Script: `.agents/tasks/rova-regional-destination-audit/agent-f/density.py`
(read only; no database, no network). Every distance in this file is a **straight-line** (haversine) distance between
catalogue points. **No road distance or travel time was computed or obtained**; where travel matters it is named
as a gap. Evidence classes follow section 24 of the task brief.

## 1. Answer

A single radius does not fit the launch footprint. The same 5 km gives a Bengaluru park origin a median of 33
same-type alternatives and a Mumbai beach origin 3. ROVA should choose the search radius from the origin's context
(city, getaway town, excursion) and experience type, with the values in section 4 as starting points. Those values
are a proposal (HYPOTHESIS) calibrated against the counts below (VERIFIED from records), not measured user
behaviour.

## 2. What ROVA does today

| Item | Behaviour | Evidence |
|---|---|---|
| Default radius | 15,000 m; caller may send 500 to 50,000 | `backend/app/domains/crowds/router.py:440` (STATICALLY VERIFIED) |
| Candidate set | the **nearest 200** active records inside the radius, any category | `backend/app/domains/crowds/quiet.py:57`; `perf-batch3` keeps it as `CANDIDATE_LIMIT = 200` (`quiet.py:34`, `87`) |
| Search centre | the origin destination's point when `destination_id` is sent; the user's lat/lon is then ignored | `router.py:453-467` (STATICALLY VERIFIED; same on `perf-batch3`) |
| Proximity score | `max(0, 1 − d / radius)`, weight 0.25 | `quiet.py:129`, `146` |
| Distance type | PostGIS `ST_Distance` on geography from the representative point; not to the boundary, not by road | `backend/app/core/geo.py:13-22`; Agent D `04-location/CURRENT_LOCATION_ARCHITECTURE.md` section 3 |
| Distance returned | `distance_m` and `distance_from_origin_m`, both from the search centre | `quiet.py:147-158` |

### 2.1 The radius is set by density, not by the parameter

With the full catalogue loaded, the 200-record cap binds for **all 51** scenario-A origins and for 113 of 170
computed launch candidates. The 200th record lies 2.7 to 10.8 km from a scenario-A origin (median 4.8 km), so the
15 km default never applies in either city. VERIFIED (computation; column `rova_current_pool_reach_km`).

The cap cuts off real alternatives. Of the 1,258 origin–alternative pairs that survive Agent F's compatibility and quality
filters for the 51 scenario-A origins (section 4 radii), **379 (30 %) lie outside the nearest 200** (a record near several origins counts once per origin) and can never be
offered. Examples: Juhu Beach loses 7 of its 11 beach alternatives (cap reach 6.6 km), Girgaum Chowpatty 7 of 8,
Cubbon Park 41 of 54 parks. VERIFIED (computation, `agent-f/cap_effect.py`).

### 2.2 Distance from the user versus distance from the origin (FINDING-3500)

Re-checked on `main` as far as the radius question needs. STATICALLY VERIFIED:

* When Quiet Nearby has a hero, Android sends `destination_id` only, never the user's position
  (`android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt:96-99`).
* The server then measures from the hero, so `distance_m` equals `distance_from_origin_m` (`quiet.py:157-158`;
  `perf-batch3` `quiet.py:216-217`).
* Android maps `distance_m` to `distanceMeters` (`android/core/network/src/main/kotlin/com/rova/core/network/mapper/CrowdMappers.kt:181`)
  and the tile prints `distanceMeters ?: distanceFromReferenceMeters` as a bare "%1$s km"
  (`android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyScreen.kt:454-455`, `578`;
  `strings.xml:31`). The string "%1$s km from %2$s" (`strings.xml:32`) has no reference in any Kotlin or XML file.
* The model comment says `distance_m` is "from the user's permitted location"
  (`QuietNearbyViewModel.kt:72`), which is false for hero requests.

**FINDING-3500 is still open on `main`.** It applies only when Explore returns a hero (Nearby Favourites). With
no hero, Android sends the user's rounded point (`CrowdRepositories.kt:101-102`) and the bare "km" is correct, but
still straight-line and, under approximate location, unqualified (Agent D LOC-010).

No API path returns both distances for a hero request. Showing "X km from you" for an alternative needs either the
user's point in the request or an on-device calculation from the alternative's `location` (already in the
response, `quiet.py:156`). The choice is the implementation phase's; the label must say which reference it uses.

## 3. Radius evaluation

Counts of **surviving alternatives**: catalogue records within the radius that pass experience compatibility,
travel-feasibility, same-place removal, duplicate collapse and quality filters (definitions in
`QUIET_ALTERNATIVE_AUDIT.md` section 6). Medians over the computed launch candidates of each type. VERIFIED counts;
the filters are HYPOTHESIS rules.

### 3.1 All 170 computed candidates

| Radius | Candidates with ≥ 3 survivors | Candidates with 0 survivors | Median records of any category in radius |
|---|---|---|---|
| 1 km | 38 | 80 | 8 |
| 3 km | 95 | 34 | 57 |
| 5 km | 117 | 21 | 127 |
| 10 km | 142 | 11 | 290 |
| 20 km | 161 | 2 | 596 |
| 30 km | 165 | 0 | – |
| Context radius (section 4) | 152 | 8 | 138 |

A larger radius always raises the count. It does not raise usefulness: at 20 km a Bengaluru park origin has a
median of 151 park alternatives, almost all small neighbourhood parks across the city.

### 3.2 By context and experience type (median survivors at 1 / 3 / 5 / 10 / 20 / 30 km)

| Context | Type | n | 1 | 3 | 5 | 10 | 20 | 30 |
|---|---|---|---|---|---|---|---|---|
| urban | green (park, garden) | 17 | 3 | 14 | 33 | 93 | 151 | 208 |
| urban | lake | 7 | 1 | 6 | 21 | 70 | 165 | 217 |
| urban | mall | 17 | 1 | 6 | 9 | 25 | 66 | 73 |
| urban | indoor culture (museum, gallery, cultural centre) | 18 | 2.5 | 8.5 | 14 | 42.5 | 78.5 | 81.5 |
| urban | street shopping (market, shopping district) | 8 | 0.5 | 5.5 | 11.5 | 28.5 | 37.5 | 42 |
| urban | religious | 14 | 1 | 5.5 | 9.5 | 37 | 63 | 66 |
| urban | heritage (fort, palace, monument, historic) | 14 | 0.5 | 7 | 12 | 22 | 39 | 55 |
| urban | generic attraction | 10 | 1 | 2 | 4 | 7 | 13 | 16.5 |
| urban | coast (beach) | 5 | 0 | 1 | 3 | 8 | 11 | 11 |
| urban | scenic (viewpoint) | 2 | 0 | 0 | 0.5 | 3 | 11 | 20.5 |
| getaway | scenic (viewpoint) | 15 | 2 | 6 | 9 | 15 | 21 | 22 |
| getaway | heritage (forts, caves) | 13 | 0 | 1 | 1 | 2 | 9 | 15 |
| getaway | coast (Alibaug beaches) | 5 | 0 | 0 | 1 | 3 | 5 | 6 |
| getaway | generic attraction | 7 | 0 | 2 | 4 | 10 | 21 | 38 |
| excursion | all 11 Bengaluru excursions | 11 | 0 to 1 | 0 to 1 | 0 to 1 | 0 to 3 | 1 to 7.5 | 3 to 18 |

Full per-candidate values: `ALTERNATIVE_DENSITY_MATRIX.csv`, columns `surviving_1km` to `surviving_30km`. Types with
one candidate (urban waterfall, urban hike, family entertainment, wild nature, getaway green, getaway waterfall)
are in the CSV and omitted here.

### 3.3 The brief's scenarios

| Scenario | Real launch example | What the counts show | Radius implication |
|---|---|---|---|
| Crowded beach | Juhu Beach (RB-007) | Same-type alternatives are linear along the coast: Danda 2.4 km, Versova 3.3 km, Carter Road 3.7 km, then Madh, Mahim and Aksa 6.6 to 9.7 km. 11 survive at 20 km; 3 at 5 km | Coast needs about 10 to 20 km in Mumbai. Straight line across a creek or bay understates travel (Versova ↔ Madh) |
| Crowded café | none | The catalogue has no café or restaurant records; the import rules exclude them (`backend/app/domains/discovery/venues/config/venue_rules.yaml:111`; Agent B G1) | UNAVAILABLE. A café alternative is a walk-scale decision; about 1 km would be the natural scale (HYPOTHESIS) |
| Crowded mall | Jio World Drive (RB-006); Garuda Mall (RB-032) | Bandra-Kurla: 4 malls within 5 km, nearest 3.5 km. Central Bengaluru: 23 within 5 km, nearest 0.2 km | 5 km in cities; 3 km would leave BKC with one |
| Crowded public garden | Cubbon Park (RB-031); Lalbagh (RB-048) | 54 and 50 parks survive at 5 km, but only 7 and 2 have a mapped area of at least 10 % of the origin's (Cubbon's 61 ha polygon: Lalbagh 91 ha at 2.9 km, Ulsoor Lake 38 ha at 3.1 km; Lalbagh: Cubbon Park, Dr Rajkumar Park 13 ha) (`agent-f/scale_check.py`) | Radius is not the limit; scale comparability is. 5 km with a size rule |
| Crowded hill station | Matheran (Monkey Point RB-139), Lonavala (Lion Point RB-060) | Inside the town: 27 viewpoints within 10 km of Monkey Point, 8 of Lion Point. Another hill station is a different trip (Lonavala to Matheran is over 20 km straight-line through the ghats) | Alternatives inside the town within about 10 km. A different hill station is not a "nearby alternative"; town-level crowding (traffic, toy train) is not a venue measure |
| Crowded heritage destination | Shaniwar Wada (RB-090); Gateway of India (RB-016); Elephanta Caves (RB-069) | Shaniwar Wada: 15 survive at 10 km, 12 of them statues or generic attractions (`surviving_monument_or_generic_attraction`), real peers Pataleshwar 1.0 km, Aga Khan Palace 6.2 km. Gateway: 17 of 29 statues. Elephanta: 68 of 72 compatible records within 20 km are on the mainland across the harbour; 1 survivor, a cannon on the island | 10 km in cities, 20 km for getaway heritage; category alone over-counts heritage peers; islands have no nearby alternative |

Evidence: VERIFIED (records, straight-line counts); experience judgements HYPOTHESIS.

## 4. Proposed context radius

Search radius from the origin, straight-line, before ranking. Values are starting points to test with the curated
set and with real usage, not universal rules. HYPOTHESIS; the row "Basis" gives the computed evidence.

| Context | Experience type | Radius | Basis |
|---|---|---|---|
| City (Mumbai, Pune, Thane, Navi Mumbai, Nashik, Bengaluru) | mall, indoor culture, park and garden, lake, religious, generic attraction, viewpoint | 5 km | Median survivors 4 to 33 at 5 km; at 3 km malls and attractions drop to a median of 2 to 6, and 34 of all 170 candidates have none at 3 km against 21 at 5 km |
| City | market, shopping street | 3 km | Neighbourhood shopping; median 5.5 at 3 km. Two markets (Mahatma Phule Mandai, Madiwala) have none at 3 km, which is the honest answer |
| City | heritage | 10 km | Median 7 at 3 km but mostly statues; at 10 km real peers appear (Aga Khan Palace for Shaniwar Wada) |
| City | beach, coast | 20 km | Median 3 at 5 km, 8 at 10 km, 11 at 20 km; the 13 Mumbai beach records span about 28 km north to south (Girgaum Chowpatty to Manori Aum Beach, straight line) |
| City | zoo, theme park, aquarium | 15 km | Few per city; median 1 at 5 km |
| City | national park, waterfall, hill walk | 20 km | Edge-of-city nature; few peers |
| Getaway town (Lonavala, Matheran, Mahabaleshwar, Alibaug, Ellora/Ajanta, Elephanta) | viewpoint, waterfall, lake, generic | 10 km | Keeps alternatives inside the town: median 15 viewpoints at 10 km |
| Getaway town | heritage, coast | 20 km | Hill forts median 2 at 10 km, 9 at 20 km; Alibaug beaches 3 at 10 km, 5 at 20 km |
| Excursion (outside Bengaluru city, needs product-owner approval) | all | 30 km | At 10 km most have 0 to 3; at 30 km 3 to 18. A switch at this scale is a different trip |

Additional rules (HYPOTHESIS):

1. **Cap after filtering, not before.** Select compatible, quality-passing candidates inside the radius, then take
   the nearest N. Today the nearest 200 of any category are taken first (`quiet.py:57`), which drops 30 % of
   valid scenario-A alternatives (section 2.1).
2. **Travel feasibility gate.** Straight line is acceptable inside one city block of land. It is not acceptable
   across water (Elephanta, Alibaug from Mumbai, harbour crossings) or up and down ghats. Until travel time is
   available, keep a short reviewed list of barrier pairs for the curated set (Agent F's script uses one such rule
   for Mumbai ↔ Raigad and the Elephanta island box; ESTIMATED). Road travel time is UNAVAILABLE in this audit; any
   routing source would be a new dependency and is out of scope.
3. **User distance cap.** When the user's position is known, drop alternatives that add more than a set extra
   distance over going to the origin (for example "no more than 1.5 × the user's distance to the origin, or origin
   distance + 3 km in a city"). Values to be tested. ROVA has no field for this today (`extraTravelMinutes` is
   always null, `android/core/network/src/main/kotlin/com/rova/core/network/mapper/CrowdMappers.kt:185-186`).
4. **Labels.** Every distance on screen names its reference ("2.3 km from Juhu Beach", "1.1 km from you") and, under
   approximate location, says so (Agent D LOC-010).
5. **No alternative is better than a far one.** When the context radius holds no survivor, show the fallback in
   `FALLBACK_STRATEGY.md` rather than widening silently.

## 5. With only the curated set published

Agent B recommends publishing only curated destinations (`02-geography/REGIONAL_COVERAGE_STRATEGY.md` section 5).
Then the pool is the shortlist itself. For the 51 scenario-A records (columns `curated_pool_surviving_*`):

| Radius | ≥ 3 curated alternatives | 1 to 2 | 0 |
|---|---|---|---|
| 5 km | 11 | 31 | 9 |
| 10 km | 23 | 23 | 5 |
| 20 km | 27 | 20 | 4 |
| Context radius (section 4) | 11 | 30 | 10 |

VERIFIED (computation). With curation, the limit is the size of the list, not the radius: widening to 20 km still
leaves 24 of 51 with fewer than 3. Agent B's gate 5 ("at least 3 other published destinations within 5 km, or an
explicit no-alternative state") is met for most records on any-category counts, but only 11 of 51 meet it with
experience-compatible alternatives. See `QUIET_ALTERNATIVE_AUDIT.md` section 7 for the destinations affected.

## 6. Limits

* Straight-line distance only; travel time, transit, parking and road closures are not modelled.
* Points are representative points; large places (Sanjay Gandhi National Park, Cubbon Park) are measured from one
  point, not the nearest gate.
* The radius values are not validated with users. They should be revisited once real Quiet Nearby usage exists.
* Excursion candidates use records outside Agent A's inventory; their quality flags are only partly assessed
  (`flags_fully_assessed = False` in the matrix).
