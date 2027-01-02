# Regional coverage strategy: Maharashtra and Bengaluru

Agent B. Audit base `main` at `63bcb0e`. Catalogue: `rova_catalogue_2026-12-26.dump` (see `00-preflight/EXISTING_CATALOGUE_STATUS.md`). Access date for web sources: 2026-12-31 (sandbox clock). Evidence classes follow section 24 of the task brief.

Companion files: `MAHARASHTRA_CLUSTER_PLAN.md`, `BENGALURU_CLUSTER_PLAN.md`, `DESTINATION_CATEGORY_MATRIX.md`, `LAUNCH_SCENARIOS.md`, `PROPOSED_DESTINATION_SHORTLIST.csv`.

## 1. Recommendation

Launch **Scenario A** first: South Mumbai, Bandra–Juhu, Central Bengaluru and Lalbagh–Basavanagudi–Jayanagar. That is 54 destinations, 51 of them existing catalogue records and 3 new candidates (Colaba Causeway, Church Street, MG Road and Brigade Road).

Add Scenario B's Pune, Indiranagar–Ulsoor, Malleshwaram–Sankey and Lonavala–Khandala as a second wave once the gates in section 6 pass. Defer Scenario C.

Reasons:

- In A, 49 of 51 existing records have at least 3 other A destinations within 5 km (47 of 51 within 3 km). VERIFIED (computed from catalogue coordinates, straight-line).
- All 51 can be taken from the catalogue without re-importing, so venue UUIDs stay stable. VERIFIED.
- Content work for A is about half that of B and under a third of C. ESTIMATED (section on content in `LAUNCH_SCENARIOS.md`).
- Provider identity checks are bounded at one per destination, so A has the smallest credit exposure while BestTime coverage is unknown. ESTIMATED.

What A gives up: a user in Pune, Thane or Navi Mumbai sees nothing curated near them, and there is no weekend-getaway content. If the product owner wants Pune at first launch, take B directly and budget roughly twice the content work.

## 2. Method and its limits

| Step | What was done | Limit |
|---|---|---|
| Cluster membership | OSM administrative polygons where `places` has them (Mumbai City, Mumbai Suburban, Thane city, Navi Mumbai, Bengaluru corporations); hand-set circles elsewhere | Circle radii are choices, not sourced boundaries. ESTIMATED |
| "Visit-grade" proxy | A record counts if its category is a travel category, or it is a park or garden with a metadata signal (localised name, alternative name, website or opening hours) or at least 4 ha, or a religious site with a signal | A filter for sizing, not a quality measure. The catalogue has no popularity field. ESTIMATED |
| Shortlist | Editorial selection of catalogue records per cluster | The choice of places rests on general knowledge. HYPOTHESIS. No visitor data was used |
| New candidates | Names not found by name search in the dump | Coordinates left blank. A record may exist under another name. HYPOTHESIS |
| Alternative density | Count of other shortlisted destinations within 3, 5, 10, 15 km, straight line | No road distance or travel time. Says nothing about crowd data |

No curated Maharashtra or Bengaluru list exists in the materials inspected (`00-preflight/EXISTING_CATALOGUE_STATUS.md`). This shortlist therefore replaces no curated choice. If the product owner holds a list outside GitHub, it should take precedence.

## 3. Findings that shape the footprint

| # | Finding | Evidence |
|---|---|---|
| G1 | The catalogue has no cafés or restaurants. The import rules exclude them (`backend/app/domains/discovery/venues/config/venue_rules.yaml:111`), and shopping streets are almost absent (0 `shopping_district` records in Maharashtra, 3 in Bengaluru). Church Street, MG Road, Commercial Street, Colaba Causeway and Linking Road have no record. The neighbourhood experiences named in the brief (Church Street, Indiranagar, Koramangala) cannot be built from the catalogue as it stands | STATICALLY VERIFIED (rule), VERIFIED (counts and name search) |
| G2 | Publishing a "selected destinations" set has no direct mechanism. Discovery and Quiet Nearby read every `status = 'active'` record (`discovery/service.py:125-137`). Records an administrator deactivates stay inactive on re-import (`venues/upsert.py:8-9,249`), but new OSM objects are inserted as active, so each refresh would publish uncurated venues | STATICALLY VERIFIED |
| G3 | If the full catalogue is loaded, Quiet Nearby's candidate set is the 200 nearest records (`crowds/quiet.py:57`), with no category filter. Around Cubbon Park the 200th record is 2.8 km away, so the 15 km default radius has no effect there. The 200 are led by religious sites (39), monuments (36) and parks (34) | STATICALLY VERIFIED (code), VERIFIED (computation) |
| G4 | Like-for-like alternatives are thin. In A, only 23 of 51 records have 3 same-similarity-group shortlisted alternatives within 5 km, and 35 of 51 within 15 km. Mumbai beaches are the clearest case: the shortlisted beaches are kilometres apart and there are three in A | VERIFIED (computation) |
| G5 | Bengaluru has no record in any category tagged with the `beach` or `mountain` theme, and those are the only two `travel_theme` preferences (`users/schemas.py:16`). The preference changes nothing in Bengaluru | STATICALLY VERIFIED and VERIFIED |
| G6 | BestTime coverage for both regions is unknown. The only recorded probe holds no Maharashtra or Bengaluru venue | UNAVAILABLE; REQUIRES AUTHORISED PROVIDER VALIDATION |
| G7 | The getaway clusters depend on season and official orders. Lonavala has had monsoon prohibitory orders, the Matheran train stops for the monsoon, and Mumbai–Alibaug passenger launches stop too. Nandi Hills was closed for New Year 2027. ROVA has no field for a temporary closure or restriction | DOCUMENTED (sources S2 to S4, S7); VERIFIED (no column) |
| G8 | Demand spikes at named places are large and dated: the Lalbagh Republic Day 2026 show drew over 8 lakh visitors, and police close MG Road, Brigade Road and Church Street on New Year's Eve. Forecasts built on usual weeks should not be presented as current on such days | DOCUMENTED (S5, S6); the forecast limitation is a HYPOTHESIS for Agents C and E |
| G9 | The five "Bengaluru … City Corporation" polygons in the catalogue cover 715.9 km². Reporting on the 2025 notification gives 720.9 km². The 0.7 % difference supports using them as the city boundary; they have not been compared with the gazette map | VERIFIED (area), DOCUMENTED (S1); equivalence remains HYPOTHESIS |

## 4. Why concentration over breadth

A destination is useful at launch when it has content, nearby alternatives and some crowd information. The first two depend on work ROVA controls and the third on a provider whose coverage is unknown (G6). Spreading 113 or 184 destinations over more clusters multiplies content and coverage checks without improving any one user's local result: alternatives only come from the same area.

The catalogue is large (4,231 Maharashtra records, 1,130 in Bengaluru) but parks are 45 % and 49 % of it, and it has no descriptions or photos. Raw counts do not measure readiness. VERIFIED.

## 5. Publication approach

Publish the curated set only (needs a decision, G2). Options, none implemented here:

| Option | Effort | Risk |
|---|---|---|
| Deactivate all non-curated records in the launch regions (uses existing `status`) | No schema change | Every catalogue refresh adds new active records unless a post-import step deactivates them |
| Add a publication flag or a curated-list table and filter discovery on it | Schema and query change | Needs a contract review by the integration work |
| Publish the whole catalogue | None | Unenriched parks and religious sites dominate results (G3); no photo or description anywhere |

The second option is preferred for a durable launch. Agents A and I should confirm it against the schema.

## 6. Acceptance gates

Launch gate for Scenario A:

1. Only curated records are visible in the four clusters.
2. Each published record has a reviewed name, a checked point or boundary, a duplicate check, at least one licensed photo and a short description (Agent G sets the exact bar).
3. An authorised BestTime validation has recorded, per destination, mapped, unmapped or unsupported (Agent C's plan).
4. Destinations without crowd evidence are labelled as such. No "quieter" claim without comparable evidence.
5. Each published destination has at least 3 other published destinations within 5 km, or the UI shows an explicit "no suitable alternative" state.

Entry gate for wave 2: gate 1 to 5 hold for A; the real content hours per destination are measured; the location of Pune users in early demand (searches and place selections, not location history) justifies it; a monsoon or closure handling rule exists before Lonavala is added between June and September.

The threshold of 3 alternatives is an assumption, chosen so at least one survives closed and busier candidates. ESTIMATED.

## 7. Decisions for the product owner

1. Scenario A, or B at first launch?
2. Add cafés and restaurants as curated records? Today's rules exclude them by design. Without them, Church Street, Indiranagar and Koramangala are parks, temples and malls.
3. Add shopping streets (Church Street, MG Road and Brigade Road, Colaba Causeway) as destinations? Scenario A assumes yes.
4. Are Bengaluru excursions (Nandi Hills, Bannerghatta, Wonderla and others) in scope at any stage? None is in A or B.
5. Elephanta Caves and Sinhagad Fort sit outside the city areas but inside Maharashtra. Keep them as day trips in B?
6. Publish religious sites? They are excluded from first-party crowd contribution (`crowd_contribution_eligible = false`).

## 8. External sources

Accessed 2026-12-31. Content was rephrased for compliance with licensing restrictions.

| Id | Title | Publisher | URL | Claim used | Limitations |
|---|---|---|---|---|---|
| S1 | New era for Bengaluru as five corporations replace 18-year-old BBMP | The Hindu | https://www.thehindu.com/news/cities/bangalore/new-era-for-bengaluru-as-five-corporations-replace-17-year-old-bbmp/article70004745.ece | Five corporations formed; area 720.9 km² | News report, not the gazette |
| S2 | Pune: Prohibitory orders imposed in Lonavala, Maval tourist zones till August 31 | Punekar News | https://www.punekarnews.in/pune-prohibitory-orders-imposed-in-lonavala-maval-tourist-zones-till-august-31-to-ensure-monsoon-safety/ | District prohibitory order for monsoon 2025 | News; orders are issued year by year |
| S2b | Lonavala monsoon travel: restrictions lifted | Punekar News | https://www.punekarnews.in/lonavala-monsoon-travel-restrictions-lifted-at-tiger-point-lohagad-pawna-dam-and-other-attractions/ | A 2026 order was imposed on 6 July and later lifted early | Same |
| S3 | Matheran's popular toy train to roll again from November 6 | The Hindu | https://www.thehindu.com/news/national/maharashtra/matherans-popular-toy-train-to-roll-again-from-november-6/article70243095.ece | Train suspended over the monsoon | Dates differ by year |
| S3b | Matheran: Travellers can't take their vehicles in this town | Times of India | https://timesofindia.indiatimes.com/life-style/travel/destinations/travellers-cant-take-their-vehicles-in-this-town-in-india-can-you-take-a-guess/articleshow/131327686.cms | Vehicles are not allowed inside Matheran | Travel feature |
| S4 | Water Sports in Maharashtra | Experience My India (commercial operator) | https://experiencemyindia.com/experiences/water-sports/maharashtra/ | Gateway–Mandwa launches stop each monsoon; Murud-Janjira boats stopped 26 May to 31 August 2026 | Commercial site citing news; confirm with Maharashtra Maritime Board |
| S5 | R-Day flower show at Lalbagh records over 8 lakh visitors | The Hindu | https://www.thehindu.com/news/national/karnataka/r-day-flower-show-at-lalbagh-records-over-8-lakh-visitors-generates-275-crore/article70553848.ece | Over 8 lakh visitors to the January 2026 show | Department figure as reported |
| S6 | Bengaluru New Year's Eve: what shuts when | Deccan Herald | https://www.deccanherald.com/india/karnataka/bengaluru/bengaluru-new-years-eve-what-shuts-when-where-to-go-and-how-to-get-home-4272224 | MG Road, Brigade Road and Church Street closed to vehicles on 31 December; Koramangala closures | One year's arrangements |
| S7 | Nandi Hills shut to visitors to avoid New Year rush | Times of India | https://timesofindia.indiatimes.com/city/bengaluru/karnatakas-nandi-hills-shut-to-visitors-from-thursday-afternoon-to-avoid-new-year-rush/articleshow/137146419.cms | Temporary closure for New Year | One event |
| S8 | Nandi Hills | Chikkaballapur District, Government of Karnataka | https://chikkaballapur.nic.in/en/tourist-place/nandi-hills/ | About 60 km north of Bangalore | Says nothing about restrictions |
| S9 | Ganesh Chaturthi Mumbai 2027 | Experience My India (commercial) | https://experiencemyindia.com/festivals/ganesh-chaturthi-mumbai/ | 4 to 14 September 2027; immersion at Girgaum Chowpatty | Secondary source; confirm with the state holiday notification |
| S10 | Ganpati visarjan processions move towards Juhu Chowpatty | Free Press Journal | https://www.freepressjournal.in/mumbai/ganpati-visarjan-processions-move-towards-juhu-chowpatty-amid-heavy-security-traffic-curbs | Heavy immersion-day crowds and traffic curbs at Juhu | News report of one year |

Not obtained: an official parsed Maharashtra or Karnataka 2027 holiday list, official tourism visitor statistics for any cluster, road travel times.
