# Regional launch strategy

Consolidation of Agents B, F, G, I and the first-user experience owner, after independent review (round 3, APPROVED).
Audit date 2026-12-31 (sandbox clock). Code base `main` at `63bcb0e`. Destination rows: `MASTER_DESTINATION_MATRIX.csv`.
Open choices: `UNRESOLVED_DECISIONS.md`.

## 1. Recommendation

Launch **Scenario A** first: South Mumbai, Bandra–Juhu, Central Bengaluru and Lalbagh–Basavanagudi–Jayanagar, 54
destinations. Add Scenario B (Pune, Lonavala–Khandala, Indiranagar–Ulsoor, Malleshwaram–Sankey, Mumbai suburbs,
Elephanta) behind the gates in section 6. Defer Scenario C. The selection is editorial (HYPOTHESIS): the catalogue has
no popularity data and no visitor data was used. No curated Maharashtra or Bengaluru list was found; if the product
owner holds one outside GitHub, it takes precedence.

Scenario A is not launchable today. None of its destinations has a photo, a description or a BestTime mapping
(VERIFIED), Explore renders no destinations (FINDING-510, STATICALLY VERIFIED), and there is no way to publish a
selected set (STATICALLY VERIFIED).

## 2. Launch scenarios

Scenarios are cumulative. Counts are VERIFIED from the shortlist and catalogue dump; selection is HYPOTHESIS.

| Measure | A: concentrated minimum | B: balanced regional | C: expanded |
|---|---|---|---|
| Cities or towns | 2 (Mumbai, Bengaluru) | 4 (adds Pune, Lonavala–Khandala) | 11 |
| Geographic clusters | 4 | 10 (one is the Elephanta day trip) | 19 in region plus excursions |
| Destinations | 54 | 113 | 184 (173 in region, 11 excursions needing approval) |
| Maharashtra / Bengaluru in region | 29 / 25 | 70 / 43 | 121 / 52 |
| Existing records / new candidates | 51 / 3 | 103 / 10 | 170 / 14 |
| Existing in-region records with a polygon | 44 of 51 | 83 of 103 | 112 of 159 |
| Records with ≥ 3 other shortlisted places within 5 km (any category) | 49 of 51 | 84 of 103 | 115 of 159 |
| Records with 3 same-similarity-group places within 5 km | 23 of 51 | 35 of 103 | 43 of 159 |
| Content effort at 0.5 to 2 h per destination (ESTIMATED) | 27 to 108 h | 57 to 226 h | 92 to 368 h |
| Photos, minimum / preferred | 54 / 162 | 113 / 339 | 184 / 552 |
| Provider identity checks, upper bound | 54 | 113 | 184 |
| Main weakness | No Pune, Thane or hill stations; few beach-for-beach options | Thin like-for-like alternatives in Lonavala and suburbs | Many places with no crowd data; season-bound access |
| Operational complexity | Low | Medium (monsoon orders, boat access) | High (ferries, train suspensions, field checks) |

The community workflow targets about 100 profiles, which matches B's 113. If every profile must point at a published
destination on day one, either launch B or keep the extra profiles unpublished (product-owner decision).

## 3. Geographic clusters

| Order | Cluster | Scenario A rows | Why |
|---|---|---|---|
| 1 | South Mumbai | 19 | Densest supply: museums, heritage, markets, seafront |
| 1 | Central Bengaluru (Cubbon Park, MG Road, Church Street) | 16 | Densest Bengaluru cluster; 13 of 14 existing records have 3 same-group places within 5 km |
| 1 | Bandra–Juhu | 10 | High demand; weak like-for-like alternatives |
| 1 | Lalbagh–Basavanagudi–Jayanagar | 9 | Lalbagh, palaces, temples, food street |
| 2 | Pune, then Lonavala–Khandala | B | Second city and the clearest "avoid the crowd" getaway; Lonavala needs a closure rule first and should not be added between June and September |
| 2 | Indiranagar–Ulsoor, Malleshwaram–Sankey, Mumbai suburbs, Elephanta | B | Indiranagar is thin without cafés |
| 3 | Thane, Navi Mumbai, Alibaug, Mahabaleshwar–Panchgani, Matheran, Nashik, Chhatrapati Sambhajinagar, Koramangala, Whitefield | C | Thin alternatives, season-bound access or thin catalogue |
| Hold | Bengaluru excursions (Nandi Hills, Bannerghatta, Wonderla and others, 11 rows) | – | Outside the city; needs product-owner approval |

"Inside Bengaluru" means inside the five corporation polygons. Equivalence with the legal city boundary rests on a
0.7 % area match with a news report (HYPOTHESIS, review finding J-35). It affects only excursion classification.

## 4. Destination categories

Scenario A by category: parks 8, museums 8, religious sites 7, shopping malls 4, tourist attractions 4, shopping
districts 4, beaches 3, cultural attractions 3, lakes 2, heritage sites 2, markets 2, castles 2, and one each of
viewpoint, monument, art gallery, zoo and fort.

Priority for crowd questions (HYPOTHESIS): malls and museums first (likely provider coverage), then selected
religious sites, ticketed heritage and major parks, then beaches and seafront (high demand, unlikely provider
coverage). Cafés and restaurants are excluded from the catalogue by rule (`venue_rules.yaml:111`), and Church Street,
MG Road, Commercial Street and Colaba Causeway have no record. Adding them is a product-owner decision.

**Minimum useful catalogue size** (brief question 7): no measured minimum exists. Scenario A's 54 is the smallest
footprint this audit found with dense alternatives in both regions (HYPOTHESIS). On the stricter test, only 11 of 51
existing A destinations have 3 or more experience-compatible curated alternatives, 30 have 1 or 2 and 10 have none
(`QUIET_ALTERNATIVE_STRATEGY.md`).

## 5. Seasonal and event constraints

Lonavala has had monsoon prohibitory orders, the Matheran toy train and Gateway–Mandwa launches stop in the monsoon,
police close MG Road, Brigade Road and Church Street on New Year's Eve, and Lalbagh's January 2026 flower show drew
over 8 lakh visitors (DOCUMENTED, `RESEARCH_SOURCES.md` G2 to G9). ROVA has no field for a temporary closure or
restriction (VERIFIED). Today the only lever is setting a record inactive.

## 6. Stages and acceptance criteria

Thresholds are proposals (HYPOTHESIS) for the product owner to fix.

| Stage | Scope | Accept when |
|---|---|---|
| 0 Preconditions | Nothing published | Owner decisions on publication, streets, religious sites and photo-less publication; dump restored in a non-production database; import command and publication filter built (`DESTINATION_SEEDING_READINESS.md`) |
| 1 Pilot | 10 records across the four A clusters | Dry run, apply, verify and rollback pass; content hours per record measured |
| 2 A closed test | 54 | Every published record has a reviewed name and point, one record per place, a description, a credited photo, reviewed or cleared hours and a recorded BestTime state; Explore lists destinations; outside-area messaging works |
| 3 A public | 54 | Each published destination has 3 published destinations within 5 km or shows an explicit "no similar place" state; no "quieter" wording without comparable evidence; a named owner for closures |
| 4 B | +59 | Stage 3 criteria hold for A; pre-monsoon closure rules exist for Lonavala |
| 5 C | +71 | Demand and crowd-coverage evidence |

If BestTime coverage proves poor, A can still ship as discovery with an honest "no crowd data" state, but it cannot
claim to answer "how crowded is it?". That is a product-owner decision.

## 7. Users outside the supported areas

Today there is no supported-area concept. Explore shows no hint, Quiet Nearby lists uncurated venues or "No popular
places found", and typing "Bangalore" or "Bombay" in the area picker finds unrelated places (SIMULATED,
`09-seeding/UNSUPPORTED_LOCATION_EXPERIENCE.md`). "Bengaluru" resolves to a district whose point is 35 km from the
centre, with no Scenario A place within 25 km.

Recommended (brief question 26): a supported-area list (name, aliases, centre, radius) shown in the picker; the
message "ROVA isn't available around you yet. Explore Mumbai or Bengaluru."; "Not on ROVA yet" for unmatched search;
and `availability.reason = "area_not_supported"` from the server (the field is a free string, so the schema does not
change). Wording needs product approval.

## 8. Launch readiness verdicts

| Area | Verdict | Why | Smallest actions to READY WITH CONDITIONS |
|---|---|---|---|
| Maharashtra launch | **NOT READY** | 4,231 records, none curated or enriched, no BestTime mapping, Explore shows nothing | Publish the curated A set; add content; render destinations on Explore; run the BestTime validation or accept "no crowd data" in writing |
| Bengaluru launch | **NOT READY** | Same, for 1,130 records | Same; add or deliberately omit Church Street and MG Road |

Sources: `02-geography/`, `06-recommendations/`, `07-enrichment/`, `09-seeding/`, `10-experience/`, `11-review/`.
