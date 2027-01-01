# Launch scenarios

Agent B. Scenarios are cumulative: B contains A, C contains B. Destination rows are in `PROPOSED_DESTINATION_SHORTLIST.csv` (column `first_scenario`).

## 1. Summary

| Measure | A: concentrated minimum | B: balanced regional | C: expanded |
|---|---|---|---|
| Cities or destination towns | 2 (Mumbai, Bengaluru) | 4 (adds Pune, Lonavala–Khandala) | 11 (adds Thane, Navi Mumbai, Alibaug, Mahabaleshwar–Panchgani, Matheran, Nashik, Chhatrapati Sambhajinagar) |
| Geographic clusters | 4 | 10 (one is the Elephanta day trip) | 19 in region, plus an excursion group |
| Destinations | 54 | 113 | 184 (173 in region, 11 excursions needing approval) |
| Maharashtra / Bengaluru in region | 29 / 25 | 70 / 43 | 121 / 52 |
| Existing catalogue records | 51 | 103 | 170 |
| New candidates | 3 | 10 | 14 |
| Existing in-region records with a polygon | 44 of 51 | 83 of 103 | 112 of 159 |
| Existing in-region records with parsed hours | 10 | 15 | 24 |
| Existing in-region records eligible for first-party contribution | 44 of 51 | 91 of 103 | 145 of 159 |

Counts are VERIFIED from the shortlist and dump. The selection itself is HYPOTHESIS.

## 2. Alternatives

Share of existing in-region records with at least 3 other shortlisted destinations nearby. Straight-line distance, excursions excluded. VERIFIED (computation).

| Test | A | B | C |
|---|---|---|---|
| Any category within 3 km | 47 of 51 | 73 of 103 | 89 of 159 |
| Any category within 5 km | 49 of 51 | 84 of 103 | 115 of 159 |
| Any category within 10 km | 51 of 51 | 97 of 103 | 142 of 159 |
| Same similarity group within 5 km | 23 of 51 | 35 of 103 | 43 of 159 |
| Same similarity group within 15 km | 35 of 51 | 69 of 103 | 94 of 159 |

Breadth lowers the average: each new cluster adds records with fewer neighbours.

**Minimum useful alternatives** (ESTIMATED assumption): 3 published destinations within 5 km in urban clusters, and at least 1 of the same similarity group within 15 km. Getaway clusters need a larger radius and will often fail the like-for-like test. Actual quieter alternatives also need crowd data on both sides, which no scenario has today.

## 3. Content requirements

Assumptions, not measurements: at least 1 licensed photo per destination (3 preferred; Agent G owns the final numbers), one description, one hours review, one pin or boundary check, one duplicate check. `t` = hours per destination, taken as 0.5 to 2 with 1 as the middle case. Effort = N × t.

| | A (N=54) | B (N=113) | C (N=184) |
|---|---|---|---|
| Photos, minimum / preferred | 54 / 162 | 113 / 339 | 184 / 552 |
| Descriptions | 54 | 113 | 184 |
| Initial effort, hours (t = 0.5 / 1 / 2) | 27 / 54 / 108 | 57 / 113 / 226 | 92 / 184 / 368 |
| Quarterly review at an assumed 0.25 h each | 14 | 28 | 46 |

ESTIMATED. Measure `t` on the first 10 records before committing to B.

## 4. Provider data requirements

BestTime coverage is UNAVAILABLE for every destination in both regions. No scenario assumes a match.

| | A | B | C |
|---|---|---|---|
| Venue identity checks, upper bound (one per destination) | 54 | 113 | 184 |
| Bounded venues (mall, museum, gallery, market, religious, zoo, aquarium, theme park, castle, cultural) | 28 | 50 | 66 |
| Open or linear places (park, beach, viewpoint, fort, lake, street, waterfall, attraction and others) | 26 | 63 | 118 |

Recurring use: credits per month = M × r × c_f + L × c_l, where M is the number of successfully mapped destinations (M ≤ N, unknown), r forecast refreshes per month, c_f credits per forecast, L live lookups per month and c_l credits per live lookup. Agents C and H own c_f, c_l and prices. The bounded-venue share is the likely ceiling for good matches (HYPOTHESIS), which is about half of A and a third of C.

## 5. Operations, weaknesses, limits

| | A | B | C |
|---|---|---|---|
| Operational complexity | Low: two cities, few seasonal rules | Medium: monsoon orders at Lonavala, boat access to Elephanta, two Maharashtra cities | High: ferries, train suspensions, several district authorities, field checks in low-data hill areas |
| Expected weaknesses | Few beach-for-beach options; no weekend getaway; Bengaluru dining neighbourhoods missing | Lonavala and suburbs have thin like-for-like alternatives; Pune parks and hills likely without provider data | Many records without any crowd information; Nashik, Thane, Navi Mumbai and Sambhajinagar have no 3 same-group alternatives within 15 km |
| Geographic limits | No Pune, Thane, Navi Mumbai or hill stations; north and east Bengaluru absent | No coast south of Mumbai, no Sahyadri hill stations beyond Lonavala; Koramangala and Whitefield absent | Still excludes Kolhapur, Shirdi, Konkan south of Murud and Vidarbha |
| Premium first-session feel | Achievable if content is complete | Achievable with about twice the work | Unlikely at launch; content and crowd gaps would show |

## 6. Recommendation

Launch A, then B's clusters behind the gates in `REGIONAL_COVERAGE_STRATEGY.md` section 6. A is the smallest footprint here that has dense alternatives in both confirmed regions.

The separate community work targets about 100 profiles. That matches B's size (113). If those profiles must all point at published destinations at launch, either choose B or keep the other profiles unpublished until wave 2. This is a product-owner decision.
