# Data completeness report

Agent A. All counts are computed from actual records of the canonical dump (India rows), evidence class VERIFIED,
unless marked otherwise. Spatial membership was computed in Python with shapely; no database was created.
Script: `.agents/tasks/rova-regional-destination-audit/agent-a/analyze.py` (git-ignored scratch).

Scopes: **MH** = `admin_region = 'Maharashtra'`. **BLR** = point inside the union of the five Bengaluru City
Corporation polygons. **BLR-out** = inside Bengaluru Urban district but outside those polygons (potential
excursions; product-owner approval needed).

The published `EXISTING_DESTINATION_INVENTORY.csv` holds only the 163 shortlisted catalogue records; the counts in this
report were computed on all 5,491 records of the three scopes, whose full inventory stays local (`PUBLICATION_NOTES.md`). Fourteen names that identify a
private home or a flat address are withheld there (id, coordinates and OSM ref kept; flag
`private_residence_suspect`). Four were withheld in the first pass, six in correction round 1 and four in correction
round 2 (J-33).

## 1. Totals

| Scope | Records |
|---|---|
| All countries in the dump | 1,199,311 |
| India | 34,462 |
| MH | 4,231 |
| BLR | 1,130 |
| BLR-out | 130 |

All are `active`. All ids and OSM refs in the three scopes are unique.

## 2. Missing data

| Field | MH missing (of 4,231) | BLR missing (of 1,130) | BLR-out missing (of 130) |
|---|---|---|---|
| Coordinates | 0 | 0 | 0 |
| Source / source URL | 0 | 0 | 0 |
| Time zone, `place_id` | 0 | 0 | 0 |
| **Photograph** | **4,231** | **1,130** | **130** |
| **Description** | **4,231** | **1,130** | **130** |
| **BestTime identifier** | **4,231** | **1,130** | **130** |
| Parsed opening hours | 3,873 (91.5 %) | 1,059 (93.7 %) | 126 |
| Raw opening hours | 3,754 | 1,033 | 124 |
| Website | 4,148 | 1,070 | 126 |
| Boundary polygon | 1,513 (35.8 %) | 199 (17.6 %) | 19 |
| `locality` | 2,091 (49.4 %) | 0 (by construction) | 14 |

## 3. Validity and freshness

| Check | MH | BLR | BLR-out |
|---|---|---|---|
| Invalid coordinates (out of range or 0,0) | 0 | 0 | 0 |
| Point outside the Maharashtra polygon | 6 (coastal: Nariman Point, Oyster Rock, two beaches, one fort, one mangrove reserve) | - | - |
| OSM object last edited more than 2 years before 2026-12-31 | 3,107 (73 %) | 572 (51 %) | 66 |
| More than 5 years | 1,902 (45 %) | 191 (17 %) | 40 |
| Raw hours that did not parse | 119 | 26 | 2 |

The age of an OSM edit is not proof that a record is wrong. It shows that nobody has revisited the object.

Unparsed hour values include `sunrise-sunset`, spaced split ranges such as `Mo-Su 10:00-13:00, 15:00-18:00`,
free text, and junk (`hsjdh`, `2hrs`). The parser is deliberately strict
(`backend/app/domains/discovery/osm_ingestion.py:48-75`).

Parsed hours carry `hours_verified_at` from the import time, although no person reviewed them
(`venues/upsert.py:211-212`; related: FINDING-1006). `24/7` becomes `00:00-23:59`
(`osm_ingestion.py:52-53`).

## 4. Name and record quality

| Observation | MH | BLR | Evidence class |
|---|---|---|---|
| Primary name has no Latin letters | 82 | 0 (BLR-out 1) | VERIFIED |
| Of those, an English or Latin name exists but search ignores it | 43 | 0 | VERIFIED records, STATICALLY VERIFIED search |
| Name consists only of generic words (`Park`, `Garden`, `Cave`, `.`) | 48 | 6 | VERIFIED |
| Park or garden polygon under 1,000 m² | 272 | 53 | VERIFIED (threshold chosen by this audit) |

Across all three scopes, 124 records are named only by a number (for example `24`) or `Cave N`; most are
individual caves in Mumbai (49), Nashik district and elsewhere in Maharashtra, listed as separate destinations.
The most repeated names are `Nana Nani Park` (44), `Park` (18), `BBMP Park` (18) and `BMC Park` (14).

Records that are not visitor destinations were found by name search. This list is illustrative, not a full review:

* 11 of 118 `museum` records have a college, school, institute or university in the name.
* A `tourist_attraction` whose name is a flat address (`[withheld-residence-07]`).
* A `shopping_mall` and a `park` named as individuals' homes (`[withheld-residence-12]`, `[withheld-residence-04]`).
* A public figure's private residence listed as a `tourist_attraction` (`[withheld-residence-09]`).
* Housing-society and apartment common areas listed as parks or viewpoints.

Added in correction round 1 (J-33), after a name scan of every `tourist_attraction`, `park` and `shopping_mall`
record for residence words (house, bungalow, residence, villa, mansion, apartment, flat, niwas, bhavan, farm,
cottage, society and similar) and for the possessive or title forms of personal names, followed by a read of the
public OSM tags of the candidates (OpenStreetMap API 0.6, `api.openstreetmap.org`, accessed 2026-12-31):

* Three more `tourist_attraction` records in Mumbai named as public figures' homes (`[withheld-residence-14]`,
  `[withheld-residence-10]`, `[withheld-residence-03]`). VERIFIED from the stored names; OSM tags `[withheld-residence-10]` as
  `building=apartments`.
* A `tourist_attraction` in Mumbai whose name is a family's mansion (`[withheld-residence-13]`). OSM has only a name and
  `tourism=attraction`; that it is a private home is HYPOTHESIS from the name, and the name is withheld as a
  precaution.
* A `park` named as an individual's farm house (`[withheld-residence-01]`). VERIFIED from the stored name.
* A `park` that is a named apartment building (`[withheld-residence-08]`). OSM tags it with a house number and personal
  contact details, which this audit does not reproduce. DOCUMENTED (OSM tags).

Candidates read and kept: names that only honour a person (for example `Dr. Ambedkar Park`), society and
apartment common areas (already covered by the bullet above), and farm or estate names with no residence word
(for example `node/12878347456`, `node/5316062222`), which may be commercial venues. That is a judgement on the name
alone; none of them was checked on the ground.

Added in correction round 2 (J-33). The residence-word scan was extended to all 5,491 inventory records in all 33
stored categories, so every category is now covered, not only `tourist_attraction`, `park` and `shopping_mall`.
The word list was widened to house, bungalow, residence, residency, villa, mansion, apartment, flat, niwas, nivas,
bhavan, sadan, farm house, cottage, kothi, wada, wadi, haveli, home, society, CHS, co-op, tower, heights, enclave,
estate, manzil, mahal, kutir, bangla, ghar, griha, nest, lodge, manor, niketan, nilaya, kunj, dham, palace and
rajwada, plus possessive forms and the OSM subcategory `manor`. It returned 245 records. Each record outside the
three categories scanned in round 1 was read by name, and the public OSM tags of the candidates were read
(OpenStreetMap API 0.6, `api.openstreetmap.org`, accessed 2026-12-31; tags can change):

* Four `castle` records whose names state an individual's house, all in Maharashtra outside the launch clusters:
  `[withheld-residence-02]` (a person's name plus "house"; OSM `historic=manor`), `[withheld-residence-05]` and
  `[withheld-residence-06]` (a given name plus a word for house; OSM `historic=castle`, both in Nagpur) and
  `[withheld-residence-11]` (a family name plus "Villa"; OSM `historic=castle` and a house number). The stored names are
  VERIFIED. None of the four carries a `heritage`, `wikidata`, `wikipedia`, `tourism`, `building` or
  `start_date` tag, so OSM gives no reason to treat any of them as a public heritage site (DOCUMENTED, OSM tags).
  That they are private homes is HYPOTHESIS from the names. For `[withheld-residence-02]` and `[withheld-residence-11]` the OSM
  account that created the node has a display name sharing a word with the record name, which suggests a mapper
  tagging a family home (HYPOTHESIS; the account names are not reproduced). The names are withheld.

Candidates read and kept in round 2: named multi-occupancy buildings and housing societies typed `castle`,
`viewpoint`, `theme_park` or `market` in Mumbai, Mira-Bhayander and Amravati (for example `node/14489808501`,
`node/14500442901`, `[withheld-residential-building-01]`, `[withheld-residential-building-02]`, `[withheld-residential-building-03]`, `[withheld-residential-building-04]`). Their OSM tags
carry street addresses but no personal contact tags, and Agent A's rule keeps building names; they are non-visitor
records for deactivation with CAT-09. Also kept: convents and religious houses (`bhavan`, `nivas`, `sadan`,
`nilaya`), palaces and wadas that are museums or forts, a garden named after an office (`[withheld-residential-building-08]`), and
`[withheld-residential-building-05]` (a family name or the village-office title Patil plus "Wada", OSM `historic=monument`) and
`[withheld-residential-building-07]` (a family name only, OSM `historic=manor` and `access=permissive`). The last two are the
closest calls: neither name states an individual's house, but either may be a family home (HYPOTHESIS). Nothing was
checked on the ground.

The records in the last four bullets of the first list, and every record in the second and third lists, are a
privacy and safety risk if recommended.

## 5. Coverage of well-known places (name probe)

Method: substring search over `name`, `alt_names` and `localized_names`, plus a coordinate window of about
±330 m around approximate positions chosen by the auditor. The probe list is the auditor's choice, so it is not
a coverage percentage. Absence means no matching record in the dump; it does not mean the place lacks an OSM object.

| Result | Places |
|---|---|
| Present under the usual name | Gateway of India, Marine Drive, Juhu Beach, Girgaum Chowpatty, Elephanta, Sanjay Gandhi National Park, Kanheri, Shaniwar Wada, Sinhagad Fort, Aga Khan Palace, Bhushi Dam, Tiger Point, Karla and Bhaje caves, Ajanta, Ellora, Cubbon Park, Lalbagh, Bangalore Palace, Vidhana Soudha, Tippu's Summer Palace, Ulsoor Lake, V. V. Puram Food Street, UB City |
| Present but hard to find by the common name | Bull Temple (stored as `Shri Doddabasavanna Temple`); K R Market (`City Market` / `Krishna Rajendra City Market`); Pratapgad fort (primary name in Devanagari) |
| No record found | Siddhivinayak Temple (Prabhadevi), Dagdusheth Halwai Ganpati (Pune), Mahabaleshwar Temple, Mahalakshmi Temple (Mumbai), Colaba Causeway, Kolaba Fort (Alibaug), Charlotte Lake (Matheran), Mapro Garden, Church Street, Commercial Street, Brigade Road |
| Outside Bengaluru city and district (excursion class) | Wonderla (`Wonderla Amusement Park`), Nandi Hills (stored as `Nandi Durga`, `Sunrise Viewpoint`, `Tippu Drop`) |

Likely reasons, HYPOTHESIS because the source tags are not stored: religious sites are imported only with a
notability tag or a footprint of at least 2,000 m² (`venue_rules.yaml:21-22,91-93`), and no rule imports streets
(the only area-like category is `shopping_district`: 0 in MH, 3 in BLR).

## 6. Count by city (`locality` as stored)

MH, 163 distinct values including null; the largest:

| Locality | Records | Locality | Records |
|---|---|---|---|
| (null) | 2,091 | Vasai-Virar | 92 |
| Mumbai | 993 | Pune | 79 (+25 `pune`, +3 `PUNE`) |
| Navi Mumbai | 183 | Mira-Bhayander | 64 |
| Nagpur City | 131 | Amravati | 62 |
| Thane | 129 | Nashik | 7 (+3 `nashik`) |

`locality` is unusable for Pune and Nashik. BLR by city corporation: Central 328, West 248, South 233, North 182,
East 139 (1,130 in total).

## 7. Count by district and cluster

District membership uses the `places` polygons (VERIFIED). Cluster rectangles for Lonavala-Khandala,
Mahabaleshwar, Panchgani, Matheran and Alibaug are hand drawn (ESTIMATED).

| MH district | Records |
|---|---|
| Mumbai City + Suburban | 992 |
| Pune | 785 |
| Thane | 507 |
| Nashik | 237 |
| Raigad | 206 |
| Satara | 101 |
| All other districts | 1,403 |

| Cluster | Records | Parks and gardens | With parsed hours | With mapped boundary |
|---|---|---|---|---|
| Mumbai (city polygon) | 992 | 600 | 141 | 727 |
| Navi Mumbai | 183 | 138 | 12 | 154 |
| Thane city | 129 | 85 | 22 | 95 |
| Rest of Pune district | 768 | 463 | 88 | 516 |
| Lonavala-Khandala (ESTIMATED) | 21 | 8 | 1 | 7 |
| Matheran (ESTIMATED) | 29 | 2 | 0 | 1 |
| Mahabaleshwar (ESTIMATED) | 20 | 0 | 0 | 0 |
| Panchgani (ESTIMATED) | 12 | 0 | 1 | 1 |
| Alibaug (ESTIMATED) | 7 | 2 | 0 | 3 |
| BLR Central | 328 | 99 | 22 | 219 |
| BLR West | 248 | 143 | 10 | 210 |
| BLR South | 233 | 142 | 14 | 202 |
| BLR North | 182 | 109 | 15 | 170 |
| BLR East | 139 | 80 | 10 | 127 |

The remaining MH records are in the rest of Thane (195), Raigad (166), Nashik (237) and Satara (69) districts and
elsewhere (1,403).

## 8. Count by category

| Category | MH | BLR | BLR-out | Category | MH | BLR | BLR-out |
|---|---|---|---|---|---|---|---|
| park | 1,912 | 554 | 62 | historic_site | 22 | 4 | 0 |
| fort | 295 | 2 | 2 | lake | 21 | 6 | 1 |
| religious_site | 267 | 233 | 35 | landmark | 20 | 0 | 0 |
| shopping_mall | 218 | 72 | 3 | mountain_peak | 19 | 0 | 0 |
| tourist_attraction | 203 | 27 | 4 | cultural_attraction | 17 | 27 | 0 |
| market | 195 | 40 | 5 | art_gallery | 16 | 25 | 0 |
| monument | 180 | 68 | 1 | water_park | 13 | 0 | 0 |
| garden | 173 | 19 | 5 | zoo | 8 | 0 | 3 |
| cave | 137 | 0 | 0 | aquarium | 7 | 6 | 1 |
| viewpoint | 131 | 1 | 1 | island | 7 | 0 | 0 |
| museum | 86 | 29 | 3 | picnic_site | 6 | 1 | 0 |
| beach | 84 | 0 | 0 | national_park | 6 | 0 | 0 |
| nature_reserve | 47 | 1 | 0 | mountain_pass | 2 | 0 | 0 |
| waterfall | 40 | 0 | 1 | observation_deck | 2 | 0 | 1 |
| archaeological_site | 39 | 1 | 0 | heritage_site | 1 | 3 | 0 |
| castle | 34 | 2 | 0 | shopping_district | 0 | 3 | 0 |
| theme_park | 23 | 6 | 2 | | | | |

## 9. What a user's first list would contain (SIMULATED)

Method: the 20 nearest active records within 25 km, emulating `GET /explore` discover and `GET /destinations`
on `main` without favourites, theme or crowd data; haversine distance; origins chosen by the auditor.
Script `agent-a/probe.py`.

| Origin | Within 1 km | Within 5 km | Within 25 km | Distance to 200th nearest | Parks/gardens in first 20 |
|---|---|---|---|---|---|
| Bengaluru, MG Road | 43 | 370 | 1,251 | 2.96 km | 2 |
| Indiranagar | 22 | 256 | 1,244 | 4.5 km | 14 |
| Koramangala | 19 | 261 | 1,248 | 4.6 km | 14 |
| Jayanagar | 28 | 307 | 1,249 | 4.0 km | 13 |
| Whitefield | 6 | 41 | 1,095 | 11.8 km | 9 |
| Mumbai, CSMT | 25 | 154 | 836 | 8.6 km | 4 |
| Bandra West | 20 | 171 | 1,318 | 5.6 km | 10 |
| Navi Mumbai, Vashi | 14 | 70 | 1,403 | 8.3 km | 13 |
| Pune, Shivajinagar | 7 | 171 | 608 | 5.6 km | 10 |
| Lonavala | 5 | 12 | 74 | fewer than 200 | 8 |
| Mahabaleshwar | 5 | 14 | 65 | fewer than 200 | 0 |
| Matheran | 4 | 32 | 160 | fewer than 200 | 2 (18 viewpoints) |

`GET /explore` takes only the nearest 200 rows before applying favourites and theme
(`backend/app/domains/discovery/router.py:110-133`), so in dense areas nothing beyond roughly 3 to 9 km can
appear there, whatever `radius_m` says.
