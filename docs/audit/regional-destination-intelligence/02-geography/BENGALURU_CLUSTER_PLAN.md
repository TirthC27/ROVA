# Bengaluru cluster plan

Agent B. Sources (S1 to S10) are listed in `REGIONAL_COVERAGE_STRATEGY.md` section 8. "Inside the city" means inside the union of the five corporation polygons (finding G9).

## 1. Catalogue supply by cluster

VERIFIED counts; circle geometry and the "visit-grade" proxy are ESTIMATED choices. Circles can overlap and do not cover the whole city (1,130 records).

| Cluster | Geometry used | Records | of which parks | Visit-grade | With polygon | Parsed hours | Contribution-eligible |
|---|---|---|---|---|---|---|---|
| Central (Cubbon Park, MG Road, Church Street) | 2.5 km around 77.598, 12.973 | 175 | 26 | 138 | 108 | 13 | 106 |
| Lalbagh–Basavanagudi–Jayanagar | 3 km around 77.582, 12.940 | 132 | 53 | 106 | 96 | 3 | 94 |
| Indiranagar–Ulsoor | 2.5 km around 77.632, 12.978 | 86 | 34 | 68 | 59 | 7 | 62 |
| Koramangala | 2.5 km around 77.623, 12.934 | 59 | 31 | 40 | 52 | 3 | 44 |
| Whitefield | 4 km around 77.741, 12.964 | 35 | 20 | 22 | 28 | 7 | 33 |
| Malleshwaram–Sankey | 3 km around 77.575, 13.005 | 113 | 38 | 89 | 76 | 4 | 90 |

No description, photo or BestTime mapping exists for any record.

`places` has area polygons for Indiranagar, Whitefield and "Jayanagar East", and none named Koramangala. "Jayanagar East" is centred near 77.606, 12.921, which is why this plan uses its own circle for the Lalbagh–Jayanagar area.

## 2. Cluster evaluation

Weekday, weekend and seasonal entries without a source are HYPOTHESIS.

| Cluster | Concentration and usefulness | Alternatives (shortlist) | Connectivity (straight line) | Weekday vs weekend | Season, holidays, festivals | Crowd feasibility | Catalogue | Content effort | Maintenance |
|---|---|---|---|---|---|---|---|---|---|
| Central | Densest cluster: museums, Cubbon Park, Vidhana Soudha, malls, markets. High | 13 of 14 existing records have 3 same-group within 5 km | Compact; 2.8 km to Lalbagh | Office weekdays, leisure weekends | New Year's Eve closures on MG Road, Brigade Road, Church Street (S6) | Museums and malls plausible; park and streets doubtful. Coverage UNAVAILABLE | Good for institutions; no streets, cafés or restaurants | Medium (16 in A including 2 new) | Low |
| Lalbagh–Basavanagudi–Jayanagar | Lalbagh, palaces, fort, temples, food street, markets. High | 5 of 9 have 3 same-group within 5 km | Adjacent to Central | Weekend and morning peaks | Lalbagh flower shows in January and August draw very large crowds (S5) | Ticketed sites plausible | Good | Medium (9 in A) | Low, plus two show periods |
| Indiranagar–Ulsoor | Known for dining and shopping, which the catalogue does not hold | 2 of 6 have 3 same-group within 5 km | 3 to 4 km from Central | Evening and weekend | New Year's Eve gathering area (S6) | Low for parks | Weak without cafés and 100 Feet Road | Medium (7 in B) | Medium (cafés change often) |
| Malleshwaram–Sankey | Bangalore Palace sits nearby; Sankey Tank, ISKCON, markets, galleries, Orion Mall | 5 of 8 have 3 same-group within 5 km | 3 to 4 km from Central | Temple and market peaks | Festival days at temples and markets | Malls and temples plausible | Good | Medium (8 in B) | Low |
| Koramangala | Dining and nightlife; catalogue has malls, parks, 2 museums | 1 of 4 within 5 km | About 5 km from Central | Evening and weekend | New Year road closures (S6) | Low | Weak; no area record | High for little result without cafés | Medium |
| Whitefield | Tech corridor; malls and ParSEC | 0 of 4 within 5 km | About 15 km from Central | Weekend malls | – | Malls plausible | Thin | Low (4) | Low |

Parks and public attractions across the city (Cubbon Park, Lalbagh, Sankey Tank, Ulsoor Lake) sit inside the clusters above; they are not a separate cluster.

## 3. Staging

| Stage | Clusters |
|---|---|
| A (launch) | Central, Lalbagh–Basavanagudi–Jayanagar (Bangalore Palace included with Central) |
| B (wave 2) | Indiranagar–Ulsoor, Malleshwaram–Sankey |
| C (later) | Koramangala, Whitefield |

The brief lists Church Street, MG Road, Indiranagar, Koramangala, Jayanagar and Whitefield separately. Church Street and MG Road are inside Central. Koramangala and Whitefield are deferred for thin catalogue supply, and Koramangala should move up if the product owner approves curated cafés.

## 4. Potential excursions (outside city boundaries, product-owner approval required)

These are not part of the confirmed launch geography. The shortlist marks them `BENGALURU_EXCURSION_REQUIRES_OWNER_APPROVAL` and places them in Scenario C. Distances are straight-line from Vidhana Soudha. VERIFIED from catalogue coordinates. 243 catalogue records lie outside the city polygons within 70 km (excluding Maharashtra); 143 pass the visit-grade proxy.

| Candidate | Catalogue record | Approx. distance | Note |
|---|---|---|---|
| Nandi Hills | `Nandi Durga` (castle) | 44 km (district site says about 60 km by road, S8) | Closed to visitors at New Year 2027 (S7) |
| Bannerghatta Zoo | `Bannerghatta Zoo` | 20 km | |
| Bannerghatta National Park | relation record | 50 km (centroid of a large area) | |
| Wonderla | `Wonderla Amusement Park` | 26 km | Ticketed |
| Savanadurga | viewpoint node | 33 km | Point only |
| Thottikallu falls | waterfall | 20 km | Seasonal |
| Hesaraghatta Lake | lake | 23 km | Water level varies |
| Makalidurga | peak | 51 km | Trek; permit rules not checked |
| Shivagange | viewpoint | 45 km | |
| Janapada Loka | tourist attraction | 48 km | |
| Muthyala Maduvu | tourist attraction | 34 km | Seasonal |

## 5. Gaps to close before the Bengaluru launch

- No record for Church Street, MG Road, Brigade Road, Commercial Street, Indiranagar 100 Feet Road or Jayanagar 4th Block. VERIFIED (name search).
- Overlapping records to merge or group: Lalbagh Glasshouse inside Lalbagh; Sankey Tank and Sankey Tank Park; `Krishna Rajendra City Market` and `City Market`; two records named Indiranagar Park. VERIFIED.
- 288 of 1,130 city records are not eligible for first-party crowd contribution (sensitive categories). VERIFIED.
