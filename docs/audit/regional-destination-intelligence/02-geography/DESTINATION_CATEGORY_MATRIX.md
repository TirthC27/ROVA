# Destination category matrix

Agent B. Record counts are VERIFIED from the dump (`00-preflight/EXISTING_CATALOGUE_STATUS.md` section 4). Provider suitability is a HYPOTHESIS pending Agent C and an authorised validation.

## 1. What ROVA does with a category

| Function | Behaviour | Evidence |
|---|---|---|
| Explore and search | All active records are listed; no category is hidden | `discovery/service.py:125-137`, `discovery/router.py:110` |
| Quiet Nearby similarity | Same category scores 1.0, same `similarity_group` 0.7, other 0.3, at a 0.20 weight. Other categories are not filtered out | `crowds/quiet.py:135-142,148` |
| Travel theme | Only `beach` and `mountain` | `users/schemas.py:16`, `venue_rules.yaml` `theme` values |
| First-party crowd contribution | Off for sensitive categories (religious sites, memorials) | `venue_rules.yaml` `sensitive: true`; `crowd_contribution_eligible` |
| Geofence default | 400 m for beach and nature reserve, otherwise 200 m, plus mapped polygon where present | `00-preflight/EXISTING_CATALOGUE_STATUS.md` section 3 |

## 2. Matrix

Priority: **1** launch in A, **2** add in B, **3** later or selective, **X** not available without a new data decision.

| Category asked about | Catalogue category | MH | BLR | Fit with crowd questions | Provider suitability (HYPOTHESIS) | Geofence difficulty | Priority | Note |
|---|---|---|---|---|---|---|---|---|
| Shopping malls | shopping_mall | 218 | 72 | High | Likely the best of the set | Low (buildings); GPS indoors is weak | 1 | |
| Museums, galleries, culture | museum, art_gallery, cultural_attraction | 119 | 81 | High | Plausible | Low | 1 | |
| Markets | market | 195 | 40 | High | Mixed | Medium | 1 | Many are minor vegetable or fish markets; curate |
| Heritage, forts, castles, monuments | fort, castle, monument, historic_site, heritage_site, archaeological_site, landmark | 591 | 80 | Medium to high for ticketed sites | Plausible for ticketed, weak for hill forts and statues | Medium to high | 1 (ticketed), 3 (rest) | Bengaluru's 68 monuments are largely statues |
| Public parks | park | 1,912 | 554 | Medium, only for major parks | Weak for open parks | Medium | 1 (major), X for the long tail | 45 % and 49 % of each region |
| Gardens | garden | 173 | 19 | Medium | Weak to mixed | Medium | 1 (major) | |
| Beaches | beach | 84 | 0 | High demand | Weak; a shack or café is not the beach | High (linear) | 1 (Mumbai), 3 (Alibaug) | |
| Religious destinations | religious_site | 267 | 233 | Real crowds, sensitive | Mixed | Medium | 1 (selected) | No first-party contribution; product decision to publish |
| Tourist attractions | tourist_attraction | 203 | 27 | Varies | Varies | Varies | 1 (selected) | Generic bucket; includes private bungalows and odd entries |
| Viewpoints | viewpoint | 131 | 1 | Medium | Weak | High (points, no polygons) | 3 | 28 of Matheran's 29 visit-grade records |
| Lakes | lake | 21 | 6 | Medium | Weak | High (large area, shore access) | 2 | |
| Waterfalls | waterfall | 40 | 0 | Seasonal, safety-restricted | Weak | High | 3 | Orders may close access |
| Recreational areas | theme_park, water_park, zoo, aquarium, picnic_site, national_park | 63 | 13 | High for ticketed | Plausible for ticketed | Low to medium | 2 | |
| Caves | cave | 137 | 0 | Low per record | Weak | Medium | 3 | Numbered caves of one site need one parent record |
| Shopping streets | shopping_district | 0 | 3 | High | Weak to mixed (a street is not one venue) | High (linear) | 1 as new candidates | Needs product approval and sourced geometry |
| Cafés | none (excluded) | 0 | 0 | High | Likely good | Low | X | `venue_rules.yaml:111` |
| Restaurants | none (excluded) | 0 | 0 | High | Likely good | Low | X | Same |
| Hill stations | none as a destination | – | – | A region, not a venue | Not a venue | – | Cluster, not record | `hill_station` is used only by the Wikidata source |
| Weekend getaways | none | – | – | A trip type | – | – | Cluster tag | Lonavala first |

## 3. Implications

- The categories most likely to have provider data (cafés, restaurants) are absent, and the categories that dominate the catalogue (parks) are the ones least likely to. This raises the risk that launch destinations have no crowd figure. HYPOTHESIS, testable with Agent C's validation plan.
- Every priority-1 category still needs photos and descriptions; none exists today. VERIFIED.
- Bengaluru has no beach- or mountain-theme record. VERIFIED.
- Similarity groups put `religious_site` with `monument` and `fort` (`heritage`), and `market` with `museum` (`culture`). Quiet Nearby can therefore offer a temple for a fort, or a market for a museum, as "similar type". STATICALLY VERIFIED. Agent F should decide whether that is acceptable.
