# Ranking recommendations for quieter alternatives

Agent F. Design proposals for the implementation phase. **Nothing here is implemented.** Items that change what
users see, or change the founder-approved candidate rule (ADR-B034, `docs/ARCHITECTURE_DECISIONS.md:786-787`), are
marked **[product decision]**. Evidence classes follow section 24 of the task brief; every proposal is a
HYPOTHESIS until built and tested.

## 1. Principles

1. **Eligibility before score.** A place that is the same place, a different kind of experience, unreachable in
   practice or closed is not an alternative, however near or quiet. Filter first, then rank.
2. **Claim before order.** Decide what can honestly be said about each candidate (`CROWD_COMPARABILITY.md`
   section 5), then order within each claim tier.
3. **The lowest number is not the best answer.** Crowd readings are venue-relative; they order candidates only
   inside a tier and never across venues as "less crowded".
4. **An honest empty state beats a weak alternative** (`FALLBACK_STRATEGY.md`).

## 2. Why the current weighted sum misleads

Today: `score = 0.45 crowd + 0.25 proximity + 0.20 similarity + 0.10 theme`, proximity `1 − d / 15 km`, similarity
1.0 same category, 0.7 same similarity group, 0.3 otherwise (`backend/app/domains/crowds/quiet.py:129-146`). With no
crowd data every candidate has crowd 0.2. Transparent calculation for Bangalore Palace (`castle`) with distances
from the catalogue:

| Candidate | Category | Distance | 0.45 × 0.2 | 0.25 × proximity | 0.20 × similarity | Score |
|---|---|---|---|---|---|---|
| Maria Sadan | religious_site (group `heritage`) | 0.5 km | 0.090 | 0.242 | 0.140 | **0.472** |
| Tippu's Summer Palace | castle (same category) | 4.8 km | 0.090 | 0.170 | 0.200 | 0.460 |

A convent half a kilometre away outranks the other palace, and the API labels it "Similar type: Religious site"
(`quiet.py:138-140`). In practice Tippu's Summer Palace is never scored at all: the nearest-200 pool around
Bangalore Palace ends at 3.5 km (`ALTERNATIVE_DENSITY_MATRIX.csv`, `rova_current_pool_reach_km`). In the simulation over real records, 52 of 153 first-three slots for scenario-A origins are
unusable for this kind of reason (`QUIET_ALTERNATIVE_AUDIT.md` section 7.3). SIMULATED on VERIFIED records.

## 3. Proposed pipeline

### Stage 0: identity

* Resolve the origin's **place identity**: its own record, its likely duplicates (Agent A groups), its sub-features
  (points inside its polygon, numbered caves) and same-name records within 1 km (3 km for beaches, parks, lakes,
  forts). None of these may be offered as an alternative.
* Collapse candidate duplicates the same way and keep one record per place, the curated one if any.
* Long term the fix is in the catalogue (Agent A `01-catalogue/DUPLICATION_AUDIT.md` section 7). The read-time rule
  is the safety net FINDING-3501 recommends. Backend change, small.

### Stage 1: hard gates (all must pass)

| Gate | Rule | Data today |
|---|---|---|
| Published | Candidate is in the published launch set | No publication flag; Agent B section 5 options |
| Experience compatible | Origin and candidate experience types are compatible (section 4) | Category only; curated `experience_type` needed for flagship and miscategorised records |
| Within context radius | Straight-line distance ≤ the radius for the origin's context and type (`GEOGRAPHIC_RADIUS_STRATEGY.md` section 4) | Yes (PostGIS) |
| Travel feasible | Not across water or a ghat without a reviewed link; extra distance for the user within a bound when the user's position is known | Barrier list to curate; user distance not sent for hero requests (FINDING-3500) |
| Not closed | Not closed now by reviewed hours; not under a seasonal or temporary restriction | Hours are OSM, labelled verified (FINDING-1006); no restriction field |
| Quality | Visit-grade, not a private residence, not a pocket park unless the origin is one, not a numbered sub-feature | Agent A flags exist for MH and BLR |
| Scale | For parks, gardens, lakes and malls: candidate area at least about 10 % of the origin's, or a curated size class within one step | `boundary_area_m2` for mapped records |
| Not the user's chosen destination | Origin itself excluded (already done, `quiet.py:58`) | Yes |

**Apply the gates before the candidate cap.** Today the nearest 200 of any category are taken first
(`quiet.py:57`); in scenario A that drops 379 of 1,258 valid origin–alternative pairs (30 %)
(`GEOGRAPHIC_RADIUS_STRATEGY.md` section 2.1). **[product decision]**: changes the frozen candidate rule.

### Stage 2: claim tier

| Tier | Claim (`CROWD_COMPARABILITY.md` section 5) | Required evidence | Current label |
|---|---|---|---|
| 1 | Lower attendance or lower density than the origin | Absolute counts at both, same window; density also needs usable area | `verified_quieter`, after the FINDING-1004 fix |
| 2 | Less busy than usual | Same-venue live vs typical (BestTime delta or contributor hour-of-week baseline) | none today |
| 3 | Low for this place right now | Venue-relative current level `low` | `verified_low` |
| 4 | No current crowd data | – | `unverified` |

Candidates known to be as busy or busier on a comparable basis stay excluded (`quiet.py:97-98`). Candidates with a
current venue-relative `moderate` or `high` stay excluded as today (`quiet.py:116-117`).

### Stage 3: order within a tier

Lexicographic, in this order (each step only breaks ties of the previous one):

1. Experience match strength: same curated experience, then same category, then compatible type.
2. Extra travel for the user (when the user's position is known), else distance from the origin, in bands
   (for example 0-1, 1-3, 3-5 km in cities) so that 200 m differences do not reorder good matches.
3. Evidence freshness and confidence (tier 3 only): newer readings first; BestTime readings have no confidence.
4. Scale similarity.
5. Stable id.

Inside tier 4 a typical-week "usually quiet at this hour" value may order candidates, as today
(`quiet.py:121-127`), and must be labelled "usual pattern, not live" (today's text).

### Stage 4: diversity and output

* At most one record per place (Stage 0).
* At most two alternatives of one category in the first three when other compatible categories qualify.
* Show at most the number the screen can label clearly. Android `main` keeps 10 (`AQ/QuietNearbyViewModel.kt:476`);
  three with reasons is easier to trust. **[product decision]**
* Every alternative carries: claim tier, crowd basis and freshness, distance with its reference ("from you" or
  "from Juhu Beach"), open-status source ("hours from OpenStreetMap" until reviewed), and provider attribution where
  BestTime contributed (`router.py:520-521`).

### Stage 5: paid enrichment

Keep the existing caps (3 slots, 12 credits, one run per origin per hour; `besttime/service.py:70`,
`backend/app/core/config.py:138`). Change only the **input**: enrich candidates that passed Stages 0 and 1, in Stage 3
order. Today the same unusable candidates get first claim (52 of 153 scenario-A targets, `QUIET_ALTERNATIVE_AUDIT.md`
section 7.3). This lowers wasted credits without raising any limit. Implement together with Stage 1.

## 4. Experience compatibility (proposal)

Used by `agent-f/density.py`. Context "urban" for city clusters; "getaway" for hill stations, Alibaug,
Ellora/Ajanta and Elephanta; excursions use the getaway table.

| Origin type (categories) | Compatible in a city | Compatible in a getaway town |
|---|---|---|
| coast (beach, bay) | coast | coast |
| island | island | island |
| green (park, garden, nature reserve, picnic site) | green, lake | green, lake, viewpoint |
| lake | lake, green | lake, viewpoint, waterfall, hill walk |
| mall (shopping_mall) | mall | mall |
| street shopping (market, shopping_district) | street shopping | street shopping |
| indoor culture (museum, art gallery, cultural attraction) | indoor culture | indoor culture |
| heritage (fort, castle, historic, heritage, archaeological site, monument, cave) | heritage | heritage |
| religious (religious_site) | religious, **substitution off by default** (section 5) | same |
| generic attraction (tourist_attraction, landmark) | generic attraction (low confidence; curate) | generic attraction, outdoor scenic |
| scenic (viewpoint, observation deck) | scenic | outdoor scenic (viewpoint, waterfall, lake, hill walk) |
| waterfall | waterfall | outdoor scenic |
| hill walk (mountain peak, mountain pass) | hill walk, scenic | outdoor scenic |
| family entertainment (zoo, aquarium, theme and water park) | family entertainment | family entertainment |
| wild nature (national park) | wild nature, green | wild nature, green |

Differences from ROVA's similarity groups (`venue_rules.yaml:49-91`): religious sites leave `heritage`; markets leave
`culture` and join shopping streets; malls do not match markets; islands do not match beaches. Category is still a
coarse proxy (statues are `monument`; Bandra Fort is stored as `park`); the curated launch set should carry its own
`experience_type`.

## 5. Destinations that should not be substituted

Mark these in the curated set as **non-substitutable**: ROVA offers the origin's better times to visit instead of
another place. **[product decision]** HYPOTHESIS.

* Specific places of worship and pilgrimage (Siddhivinayak, Haji Ali, Mount Mary, ISKCON, Trimbakeshwar, Kasba
  Ganpati and others). A different shrine serves a different purpose. They are also excluded from first-party
  crowd contribution (`crowd_contribution_eligible = false` for sensitive categories, Agent B matrix).
* Flagship, one-of-a-kind sites where the visit is the point: Gateway of India, Elephanta, Ajanta, Ellora,
  Chhatrapati Shivaji Maharaj Terminus, Shaniwar Wada, Bangalore Palace, Vidhana Soudha.
* Event-bound places on event days (Girgaum and Juhu Chowpatty on immersion days, Lalbagh flower shows; Agent B G8):
  the alternative is a different day, not a different place.

## 6. Data the ranking needs (curated launch set only)

| Field | Use | Today |
|---|---|---|
| `experience_type` | Stage 1 and 3 | Category only |
| `size_class` or reviewed area | Scale gate | `boundary_area_m2` for mapped records |
| `non_substitutable` | Section 5 | None |
| Seasonal or temporary restriction (dates, source) | Closed gate | None (Agent B G7) |
| Reviewed opening hours with a status distinct from OSM | Closed gate, "open now" text | OSM hours labelled verified (FINDING-1006) |
| Optional editorial `comparable_to` links | Flagship sites with few peers | None |
| Travel barrier pairs | Travel gate | None |

Curated values must survive OSM refresh. Agent A found that imported columns are overwritten and the admin API
cannot write them (CAT-05, `backend/app/domains/discovery/venues/upsert.py:266-292`). Keep them in a separate
override table or protected columns; Agents A and I own that choice.

## 7. Future compatibility: concentration risk

If many users are sent to the same quiet place, it stops being quiet. Not a launch problem: there is no crowd data
yet and Hidden Gems is **UNDER DEVELOPMENT — INTENTIONALLY DEFERRED**. Advanced visitor redistribution is out of
scope (brief section 5). Keep these options open, at no cost now:

* Return ranked candidates with their tier and order from the server, so a later damping term can change the order
  without an Android change. Today's response already carries `score` and `verification` (`schemas.py:178-195`).
* Count recommendation impressions and selections per destination and local hour as aggregates only (no user id, no
  location), when a product need appears. Nothing is collected today and nothing should be added for launch.
* Prefer rotation among equally good candidates (ties in Stage 3) over always returning the same one.

## 8. Tests to add with the implementation

* Contributor or operator bases on either side never yield `verified_quieter` (replaces the assertion in
  `backend/tests/test_crowds.py:192-211`).
* Mixed bases are never compared.
* "Quieter than usual" appears only with a negative delta or same-hour baseline.
* An origin's duplicate, sub-feature or same-name neighbour is never an alternative.
* A religious site is never offered for a fort or palace.
* Gates run before the cap: with 300 incompatible records nearer than one compatible record, the compatible one is
  returned.
* Enrichment never targets a gated-out candidate.
* Android shows the distance reference for hero requests (FINDING-3500 regression test).

## 9. Decisions for the product owner

1. Change the frozen Quiet Nearby candidate rule to "gates before cap" (Stage 1)?
2. Approve the claim wording in `CROWD_COMPARABILITY.md` section 5, including "Low for this place right now" in place
   of "Quieter than usual for this place right now".
3. Mark pilgrimage and flagship sites as non-substitutable?
4. How many alternatives to show, and whether unverified ones are shown at all when no tier 1 to 3 candidate exists
   (`FALLBACK_STRATEGY.md` case 3).
5. Approve the context radii as starting values (`GEOGRAPHIC_RADIUS_STRATEGY.md` section 4).
