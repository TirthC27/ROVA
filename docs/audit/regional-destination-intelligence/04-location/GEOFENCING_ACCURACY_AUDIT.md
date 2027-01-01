# Geofencing accuracy audit

Agent D, 2026-12-31. **No accuracy was measured.** No physical device, emulator or field test was run (B-35). Everything below is either a reading of the code (STATICALLY VERIFIED), a calculation on OpenStreetMap-derived catalogue records (ESTIMATED), official documentation (DOCUMENTED) or an illustrative analysis of the section 13 cases. Device detection rates, false-positive rates and real accuracy distributions are UNAVAILABLE.

## 1. Rules that decide a visit

| Rule | Value | Source |
|---|---|---|
| Venue eligible | active, contribution-eligible, `mapped` polygon with high or medium confidence, valid, monitoring radius at most 2,500 m | `backend/app/domains/discovery/geofences.py:31-52`; `core/config.py:83-87` |
| Monitoring circle | centroid; farthest vertex + 50 m, at least 100 m | `geofences.py:41-48` |
| Fix usable | age at most 60 s, accuracy at most 50 m, speed at most 5 m/s (or unknown), not mock | `PresenceEngine.kt:238-245`; `PresenceModels.kt:89-90` |
| Selection | smallest containing polygon; **Uncertain if distance to its edge is less than the reported accuracy**; Uncertain if the next containing polygon is under 1.5 times its area | `VenueShape.kt:151-163` |
| Dwell | inside at candidate start and again at least 240 s later; one retry after 120 s if Uncertain; candidate dies after 30 minutes | `PresenceEngine.kt:306-329`; `config.py:90` |

Android defines reported accuracy as a 68 % confidence radius ([Location reference](https://developer.android.com/reference/android/location/Location)), so even a passing edge test leaves a material chance that the true position is outside.

## 2. How much of the catalogue can ever be confirmed (LOC-002)

The edge rule means a venue can be selected only if some point inside it is at least one accuracy radius from every edge. Method: polygons projected to local metres and shrunk inward by the accuracy value (`agent-d/geofence_calc.py`). ESTIMATED; counts of records are exact for the extract.

| | Maharashtra | Bengaluru city |
|---|---:|---:|
| Catalogue records | 4,231 | 1,130 |
| Point-only (never eligible) | 1,513 | 199 |
| Polygons excluded: sensitive or ineligible / over 2,500 m / associated or low | 235 / 52 / 23 | 228 / 0 / 3 |
| **Presence eligible** | **2,408 (56.9 %)** | **700 (61.9 %)** |
| Median eligible polygon area | 4,346 m² | 4,944 m² |

| Reported accuracy | Eligible venues never selectable, MH | BLR |
|---:|---:|---:|
| 10 m | 323 (13.4 %) | 78 (11.1 %) |
| 20 m | 909 (37.7 %) | 283 (40.4 %) |
| 35 m | 1,614 (67.0 %) | 506 (72.3 %) |
| 50 m (the accepted maximum) | 1,939 (80.5 %) | 597 (85.3 %) |

At 10 m accuracy the confirmable core is already under half the polygon for 60.5 % (MH) and 67.3 % (BLR) of eligible venues. Google's guidance puts typical Wi-Fi accuracy at 20 to 50 m and says to assume about 50 m unless indoor positioning is known ([geofencing guide](https://developer.android.com/develop/sensors-and-location/location/geofencing)). At that level most eligible venues cannot produce a presence event.

The rule favours precision over recall on purpose. That is a sound default for publishing claims, but it needs a launch list chosen for polygon size, and a product decision if small venues must count.

## 3. Coverage gaps in the places a traveller would pick (LOC-003)

Eligible venues are dominated by parks (1,592 of 2,408 in MH; 542 of 700 in BLR). ESTIMATED from the extract:

| Type or area | Eligible / records |
|---|---|
| Waterfalls (MH) | 0 / 40 |
| Viewpoints (MH) | 4 / 131 |
| Caves (MH) | 1 / 137 |
| Forts (MH) | 108 / 295 |
| Tourist attractions (MH / BLR) | 31 / 203 and 3 / 27 |
| Religious sites | 0 / 267 and 0 / 233 (excluded as sensitive, by design) |
| Mahabaleshwar rectangle | 0 / 20 |
| Panchgani rectangle | 1 / 12 |
| Matheran rectangle | 1 / 29 |
| Lonavala and Khandala rectangle | 6 / 21 (3 selectable at 50 m) |
| Alibaug rectangle | 3 / 7 (1 selectable at 50 m) |

Rectangles are the hand-drawn ones in `00-preflight/EXISTING_CATALOGUE_STATUS.md` section 5. Church Street, MG Road, Brigade Road, Commercial Street, Linking Road and Colaba Causeway have **no catalogue record**. Marine Drive is point-only. Sanjay Gandhi National Park is excluded (monitoring radius 11,533 m).

## 4. Named venues (catalogue geometry)

| Venue (OSM ref) | Area m² | Circle m | Selectable somewhere inside at reported accuracy | Note |
|---|---:|---:|---|---|
| Juhu Beach (`way/151253238`) | 198,667 | 2,312 | any accepted (up to 50 m) | second "Juhu Beach" record 9 m away |
| Juhu Beach (`way/608429347`) | 42,414 | 219 | any accepted | duplicate name (LOC-008) |
| Girgaum Chowpatty (`way/38718382`) | 82,743 | 446 | any accepted | |
| Gateway of India (`way/28845634`) | 700 | 100 | only better than 10 m | |
| Cubbon Park (`way/22895320`) | 611,971 | 902 | any accepted | |
| Lalbagh (`way/15802464`) | 913,454 | 874 | any accepted | |
| Phoenix Market City Kurla (`way/151889253`) | 36,591 | 301 | any accepted | |
| InOrbit Mall (`way/151848226`) | 15,117 | 174 | 35 m or better | |
| Orion Mall, MH record (`way/416078651`) | 4,054 | 116 | 10 m or better, not at 20 m | |
| High Street Phoenix (`way/113483204`) | 58,145 | 239 | any accepted | categorised `historic_site` |

## 5. Section 13 cases (illustrative analysis, not device tests)

| Case | Discovery / footprint today | Presence engine today | Limitation |
|---|---|---|---|
| A. Road beside Juhu Beach | "Nearby" from a point. Footprint passes within 400 m + accuracy of that point, road included | Road outside polygon gives Outside; near the edge gives Uncertain; speed above 5 m/s rejected (fixtures G04, G05) | Crawling traffic passes the speed filter; an imprecise or wrong fix can land inside. Entering the 2.3 km circle also spends the recheck sequence (section 6) |
| B. Entering a shopping mall | Works as proximity | Needs polygon and fix accuracy smaller than distance to the wall | Indoor accuracy is unknown; small malls rarely confirm; parking and forecourt inside the outline count |
| C. Restaurant inside a mall | Restaurant is not in the catalogue (`venue_rules.yaml:111`) | Attributed to the mall, or nothing | No floor or unit separation; acceptable only if the product presents it as mall presence |
| D. Passing near a large garden | Footprint fails for much of the park interior (section 7) | Outside the polygon is not counted | Someone walking or stuck in traffic **through** the polygon for 240 s is counted. Whether public roads cross a given polygon is a HYPOTHESIS to check per venue. Only two samples are taken |
| E. Extended beach or shopping street | Beach: one point stands for a long shape. Street: no record | Long narrow polygons shrink to a thin or empty core; one 2,312 m circle gives a single ENTER | Streets need a curated corridor polygon; beaches need the duplicate records merged |
| F. Dense area, poor accuracy | Discovery still works (coarse is enough) | Accuracy above 50 m rejected; 35 to 50 m makes 67 to 85 % of venues unselectable | Under-counting, not mis-attribution. Real accuracy in Mumbai or Bengaluru is UNAVAILABLE |
| G. Jitter across a boundary | Not affected | Per venue: one enter check per 30 min, 48 per day; server one record per account, 10 min minimum interval | Counts cannot inflate. A single Outside fix at heartbeat ends local presence; no two-sample hysteresis on exit |
| H. Inside while app closed or backgrounded | No tracking | Geofence broadcasts and WorkManager jobs continue if opted in | Doze, vendor battery managers and force stop delay or stop it (`PRESENCE_DETECTION_AUDIT.md`) |

## 6. Elongated and large venues

A native ENTER fires when the circle boundary is crossed (or once at registration if already inside). If the first polygon check fails, rechecks run at about 4, 15, 30 and 60 minutes and the next sequence is allowed only after 6 hours and only on a new ENTER (`PresenceEngine.kt:188-214,359-409`). Someone who lives, works or waits within the circle and walks onto the beach two hours later gets no check until they leave and re-enter the circle, the geofences are re-registered, or they open the app (LOC-004). STATICALLY VERIFIED from the engine; device frequency UNAVAILABLE.

## 7. Footprint and legacy circle verification (LOC-007)

Footprints are verified as `distance(representative point) <= geofence_radius_m + accuracy` (`backend/app/domains/engagement/router.py:253`), ignoring the stored polygon. The radius is an import default: 400 m for beaches and nature reserves, otherwise 200 m (`venues/upsert.py:213`). Only 20 % of Cubbon Park's polygon and 14 % of Lalbagh's lie within 200 m of their points, so a visitor well inside either park can be told they are not there. 326 (MH) and 119 (BLR) polygons extend beyond their radius (ESTIMATED).

## 8. Boundary behaviour supported

Polygon, multipolygon and holes are supported on both sides (fixtures G07, G08). Overlaps resolve to the smallest polygon; the catalogue has 94 overlapping eligible pairs in MH (86 nested, 11 ambiguous) and 16 in BLR (15 nested, none ambiguous). 240 point-only venues in MH and 45 in BLR sit inside another venue's eligible polygon (105 of the MH ones are caves inside archaeological sites), so visits to them are credited to the container.
