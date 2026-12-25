# `heritage=2` audit: United States and France (rules v4)

Date: 2026-12-25. Database: development catalogue in the Kiro Cloud sandbox (no production database exists).
Rules: version 3 (digest `2aea78427cb7`) → version 4 (digest `b49e59a72c6f`) → version 5 (digest `1b98e37ef4f3`,
curated review, [below](#curated-review-rules-v5-2026-12-25)). Correction record:
[`heritage2_correction.json`](heritage2_correction.json).

## Why

The `heritage=2` rule (national-level heritage) was audited in India, Malaysia/Singapore and Great Britain only
(README.md, "Known limitations"). The United States and France were refreshed with v3 in B-33 without that
audit. In both countries `heritage=2` comes from a large national register: the US National Register of Historic
Places (`heritage:operator=nrhp`, about 97,000 listings) and the French monuments historiques
(`heritage:operator=mhs`).

## Method (no re-import, no extract download)

1. Exported the 1,329 active `heritage_site` venues of the US (333) and France (996) from the database.
2. Fetched their current OSM tags with the OSM API 0.6 multi-fetch (`/api/0.6/{nodes,ways,relations}?…=ids`,
   400 ids per request). Then did the same for the 1,046 `heritage_site` venues of the other 12 countries and the
   71 merged OSM refs of all these venues, to measure the effect of any rule change everywhere. Later also the
   5,877 merged refs of active venues in dedup-compatible categories (museum, castle, monument, religious site,
   tourist attraction …), to find excluded objects inside other venues' groups. In total 27 requests and 8,322
   objects, a light one-off read. Bulk extraction still uses the Geofabrik extracts only.
3. Checks before changing anything: all 2,375 audited rows have the same OSM version as the database (no drift
   since import). Rules v3 classifies 2,371 of them as `heritage_site`. The other 4 are dedup groups whose
   category comes from a merged object, and those merged objects classify as `heritage_site`.
4. Classified each object with the rule that matched it. `heritage=2` was the deciding rule for 317 US and 608
   French venues; the others matched `heritage=1` (UNESCO) or `tourism=attraction` and are out of scope.
5. Reviewed the tags of all 925 `heritage=2` venues by group (settlement, road, landuse, building type, function
   tags, NRHP vs MH). Wrote v4 exclusions for the groups that are not visitor destinations, then re-ran v3 and v4
   on all 2,375 rows and 71 merged refs and reviewed every venue whose result changed. Exclusions with
   collateral damage were removed or narrowed (list below).
6. Applied the v4 result to the changed rows in one guarded transaction (it aborts unless exactly the expected
   rows are active `heritage_site`). Excluded venues became `status = inactive`, `inactive_reason =
   source_removed`. That is what a v4 re-import writes for a venue that no longer classifies, and an import can
   reactivate them if their tags change.

Why this needs no re-import: v4 changes only the `unless` list of the second-to-last rule. A stricter `unless`
can only remove venues from that rule, and a removed venue falls through to the last rule (`tourism=attraction`)
or to nothing. So the only rows v4 can change are those the `heritage=2` rule matches today, and all of them were
classified directly from their OSM tags. Two indirect effects were checked as well:

* Dedup groups. Of the 5,877 merged refs of other compatible venues, exactly one changes under v4: the
  `place=hamlet` node merged into Canterbury Shaker Village (handled below).
* Type B boundaries. An excluded polygon becomes a non-venue outline that the next import may attach to a point
  venue inside it, but only with name or building-type evidence. 152 of the 181 deactivated venues have a
  polygon. Exactly 4 active point venues lie inside one: "Archway" (Portsmouth Olde Towne Historic District),
  "Warner House Museum" (MacPheadris–Warner House), and "Robeby Museum" and "Rokeby Museum Special Collections
  Library" (Rokeby). At most these 4 can gain a boundary on the next refresh.

## Findings and corrections

| Pattern (first matching v4 exclusion) | US | FR | GB | ES | IN | NL | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Plain NRHP building (`building=yes`, no amenity/tourism/attraction/leisure/man_made/opening_hours/fee tag) | 108 | | | | | | 108 |
| Residential area or working farm (`landuse` residential, farmyard, farmland, orchard) | 7 | 7 | 2 | | | | 16 |
| Settlement or neighbourhood (`place` town, village, hamlet, neighbourhood, city_block …) | 10 | | | 2 | | 1 | 13 |
| Road segment with a TIGER street name (`highway` + `tiger:name_base`, e.g. "Mill Street" on a listed bridge) | 13 | | | | | | 13 |
| Historic district (`protected_area=historic_district`) | 11 | | | | | | 11 |
| Private club (`club=*`) | 1 | | 4 | | 1 | | 6 |
| Road that is not a bridge (e.g. "Rue Voie Romaine", "Camino Real") | 1 | 2 | | 2 | | | 5 |
| Care home, outreach centre, TV studio (`amenity` social_facility, studio) | 3 | | 1 | | | | 4 |
| Demolished or destroyed (`demolished`, `demolished:building`, `destroyed:building`) | 2 | 1 | | | | | 3 |
| Hospital (`healthcare=*`), tourist office, warehouse | 1 | 2 | | | | | 3 |
| **Total** | **157** | **12** | **7** | **4** | **1** | **1** | **182** |

182 venues changed: 181 deactivated, plus Gorman Heritage Farm (US), which carries `tourism=attraction` and
became `tourist_attraction`. One more venue changed through a merged ref: Canterbury Shaker Village (US). Its
group took `heritage_site` from a merged `place=hamlet` node that v4 excludes. The primary way is
`tourism=attraction`, so the venue is now `tourist_attraction`.

Totals: **181 deactivated, 2 reclassified** (`heritage2_correction.json`). Active venues went from 1,199,403 to
**1,199,222**, and `heritage_site` from 2,375 to 2,192.

In the countries outside the audit, v4 removes only clear non-venues: private members' clubs (Athenaeum,
Oriental Club, Annabel's, East India Club, Bangalore Club), a care home (Nynehead Court), almshouses and a
farmyard mapped as `landuse`, two Spanish towns (Simancas, Tordesillas), a Roman road and a Delft neighbourhood.
AU, CA, DE, IT, MY, PH and SG are unchanged.

Examples of corrected false positives: "Anthony Massad Three-Decker", "Fowler Apartments", "Karl Mathie House"
(private homes); "Spectrum Networks" (TV studio); "Dimeling" (nursing home); "CINCPAC Fleet Headquarters"
(military); "Savanna-Sabula Bridge" (demolished 2018); road segments named "Southeast 10th Avenue", "Mill
Street" or "South Cherry Street"; "Port Norfolk Historic District" (residential
neighbourhood); "Deadwood" and "Port Gamble" (towns, which ROVA models as places); "Hôpital Esquirol" (working
hospital); "Office de Tourisme"; six French working farms.

### Kept on purpose

* French monuments historiques mapped as plain buildings (`building=yes`): townhouses, half-timbered houses,
  châteaux, abbeys, market halls, gates. 192 of the 608 are like this. In the sample they are heritage
  that visitors view from the street or visit, and the French Wikipedia covers only part of the register, so a
  Wikipedia article is still a signal there. The NRHP exclusion therefore applies only to
  `heritage:operator=nrhp`/`nhl`.
* Bridges named as bridges, including road bridges ("Pont Vieux", "Eads Bridge", "Bewdley Bridge"), footbridges,
  paths and pedestrian squares, NRHP buildings with a function tag (Ryman Auditorium `amenity=theatre`, Porter
  Turret Observatory `man_made=observatory`, Historic Carousel #72 `attraction=carousel`), cemeteries, stadiums
  and NPS historic sites.
* Exclusions tried and dropped because they removed real destinations: `building` university/college/government
  (McEwan Hall, Ridderzaal, La Petite Écurie, the Edinburgh General Register House), `leisure=sports_centre`
  (Moseley Road Baths, Piscine des Amiraux, Stade Le Corbusier), `amenity=conference_centre` (Mary Ward House,
  Couvent des Jacobins), and `highway` + `bridge:name` (it removed Bewdley Bridge, The Old Bridge, Pont Treseli,
  Eugene Covered Bridge).

### Known trade-offs and residual errors

* **Under-tagged US house museums.** v4 excluded some museums mapped only as plain NRHP buildings. The v5 curated
  review restored the 10 with official evidence of public access that no other venue represents; 10 more were
  already represented by a separate museum or historic-site venue (see [Curated review](#curated-review-rules-v5-2026-12-25)).
  Unreviewed plain NRHP buildings stay excluded.
* **Residual false positives (resolved in v5).** The 16 road segments and occupant-named buildings that tags
  could not separate are excluded by the v5 curated list.
* **Primary-object corrections (resolved in v5).** Château de la Chipaudière and Houblon's Almshouses were
  updated directly (below).
* `heritage=1` (UNESCO) was not in scope. It also admits a few whole towns (for example "Vichy", "Provins").

## Rule language change

A rule's `unless` entries may now use `"!*"` for "key absent". For example, `{building: "yes", amenity: "!*"}`
means a building with no `amenity` tag. `"!*"` is accepted only as the single value of a key inside a rule's
`unless` entry, and each entry needs at least one key that must be present. It is rejected in `match` because
the C++ pre-filter needs present keys. It is also rejected in a list and in exclusions. Code:
`app/domains/discovery/venues/config.py`. Tests: `test_absent_value_semantics_and_validation`,
`test_heritage2_v4_exclusions`, `test_heritage2_v4_keeps_visitor_destinations` in
`backend/tests/test_venue_corrections.py`.

## Effect on refreshes

The rules digest changed (v4, then v5), so the scheduler (`schedule.py`) considers every extract due on its next
run. The corrections above already give the database the v5 result for every affected row, so that refresh changes
nothing for them, apart from at most 4 possible Type B boundary additions (above) and the locality/timezone
lookups of the 2 corrected rows. In production there is no catalogue yet: the first import runs with v5.

## Derived artefacts updated

* `COVERAGE_REPORT.md` / `coverage_report.json`: counts regenerated after v5. The query benchmark was not re-run:
  187 fewer active venues (0.016 %) do not change query plans.
* ROVA-OpenData export regenerated after v5 (19:46 UTC), validated (ok, counts equal to the database) and
  reproduced (FR, GB, SG byte-identical). Superseded exports: manifests in `open_data_history/`.

## Curated review (rules v5, 2026-12-25)

Owner request: restore only removed sites that are independently verified public attractions, exclude the
remaining questionable venues, and apply the two pending primary-object corrections, all without country
re-imports. Rules v5 (digest `1b98e37ef4f3`) adds two curated entries keyed by Wikidata id (one by `wikipedia`
where OSM has no `wikidata` tag), both limited to `heritage=2` objects. The general v4 exclusions, including
the plain NRHP building exclusion, are unchanged.

Impact check before applying: v4 and v5 were run on all 8,322 fetched OSM objects. Exactly the 26 objects below
change result; nothing else does.

### Removed sites reviewed (25)

Evidence was collected from the operator's own website (state historic sites agencies, the National Park Service,
the museum or its nonprofit), fetched 2026-12-25. A site was restored only if (1) an official source shows the
public can visit (published hours, public tours or bookings, or for the bridge a county visitor route), and (2) no
other active venue already represents it nearby.

| Site | Verdict | Decision | Official source / reason |
|---|---|---|---|
| Alexander Campbell Mansion | verified_public | **Restored** (`heritage_site`) | <https://discipleshistory.org/about/tour-campbell-mansion/> |
| Arvada Flour Mill | verified_public | **Restored** (`heritage_site`) | <https://historyarvada.org/visit-us/> |
| Boyhood Home of Sinclair Lewis | verified_public | **Restored** (`heritage_site`) | <https://www.sinclairlewisfoundation.org/boyhood-home> |
| Buccleuch Mansion | verified_public | **Restored** (`heritage_site`) | <https://www.jerseybluedar.org/visit.html> |
| Governor's Mansion | verified_public | **Restored** (`heritage_site`) | <https://gov.texas.gov/first-lady/tours> |
| Historic General Dodge House | verified_public | **Restored** (`heritage_site`) | <https://www.dodgehouse.org/visit-tours-admissions/> |
| Jackson / Rockport Bridge | verified_public | **Restored** (`heritage_site`) | <https://www.coveredbridges.com/covered-bridges-list/jackson-covered-bridge-28> |
| Joseph Priestley House | verified_public | **Restored** (`heritage_site`) | <https://joseph-priestley-house.org/visit/> |
| Muscle Shoals Sound Studio | verified_public | **Restored** (`heritage_site`) | <https://muscleshoalssoundstudio.org/pages/visit> |
| Wentworth-Gardner House | verified_public | **Restored** (`heritage_site`) | <https://www.wentworth-gardner.org/visit> |
| Bernhard Warkentin Homestead | unverified | Not restored: unverified | Private farm; no operator, hours or tours found |
| Daniel Webster Family Home | not_public | Not restored | Now a veterans housing campus; no tours |
| George W Norris Home | verified_public | Not restored: already represented | Active venue nearby: Senator George Norris State Historical Site (38 m) |
| Hollenberg Pony Express Station | verified_public | Not restored: already represented | Active venue nearby: Hollenberg Pony Express Station Visitor Center (247 m) and Hollenberg Station State Historic Site |
| MacPheadris–Warner House | verified_public | Not restored: already represented | Active venue nearby: Warner House Museum (museum, 3 m) |
| Marland Mansion | verified_public | Not restored: already represented | Active venue nearby: Marland Manson (castle, 20 m) |
| Moffatt-Ladd House | verified_public | Not restored: already represented | Active venue nearby: Moffatt-Ladd House Museum (museum, 117 m) |
| Northeast Entrance Station | verified_public | Not restored: already represented | Active venue nearby: Northeast Entrance Station (historic_site, 136 m) |
| Old Koloa Sugar Mill | verified_public | Not restored: evidence too weak | Only an NPS page last updated 2019; no current operator or access page |
| Old State Capitol | unverified | Not restored: unverified | Museum moved out; building is Georgia Military College; no fetchable official access page |
| Redcliffe Plantation | verified_public | Not restored: already represented | Active venue nearby: Redcliffe Plantation State Historic Site (117 m) |
| Rokeby | verified_public | Not restored: already represented | Active venue nearby: Robeby Museum (museum, 13 m) |
| Sequoyah's Cabin | verified_public | Not restored: already represented | Active venue nearby: Sequoyah’s Cabin Museum (86 m) and Sequoyah's Cabin (museum, 333 m) |
| Traveller's Rest | not_public | Not restored | Private property on a private lane |
| Wentworth–Coolidge Mansion | verified_public | Not restored: already represented | Active venue nearby: Wentworth Coolidge State Historical Site (104 m) |

Several restored sites are seasonal or by reservation (Joseph Priestley House, Wentworth-Gardner House, Boyhood
Home of Sinclair Lewis, Buccleuch Mansion, Arvada Flour Mill, Alexander Campbell Mansion, Governor's Mansion). The
catalogue does not claim opening hours for them (OSM has none), so the app shows hours as unknown.

### Questionable venues excluded (16)

Each of these is listed heritage, but the OSM object is either a road segment named after the road (the listed
bridge carries its own `bridge:name`) or a building named after the office that occupies it. Whether the public can
visit could not be established from the data, so v5 excludes them (`curated_unsuitable`, Wikidata ids in
`venue_rules.yaml`) and the development database marks them inactive (`source_removed`).

| Country | OSM object | Name in OSM | Listed as (Wikipedia) |
|---|---|---|---|
| FR | `relation/2089489` | Hôtel de la Préfecture | fr:Hôtel de préfecture du Calvados |
| FR | `way/35378763` | Rue Saint-Antoine | fr:Pont Saint-Antoine (Clisson) |
| FR | `way/39609222` | Hôtel de la Préfecture | fr:Hôtel de Klinglin |
| FR | `way/40280903` | Haras national de Strasbourg | fr:Haras national de Strasbourg |
| FR | `way/62264552` | France 3 Alsace | fr:Maison de la Radio (Strasbourg) |
| FR | `way/74179638` | Conseil Départemental des Deux-Sèvres | fr:Caserne Duguesclin |
| FR | `way/74630231` | Hôtel de Police | fr:Quartier de Noailles (Versailles) |
| FR | `way/79758303` | Chambre de commerce et d'industrie (CCI) | fr:Hôtel de la Bourse |
| FR | `way/124979471` | Tribunal de commerce | fr:Tribunal de commerce |
| FR | `way/153704783` | Service Inter-régional de Traitement de l'Information | fr:Service inter-régional de traitement de l'information |
| US | `way/49820094` | Adams Avenue | en:Adams Avenue Bridge |
| US | `way/55743514` | Gray Hill Road | en:Factory Bridge |
| US | `way/258798285` | Battle Creek Road | en:Coyote Creek Bridge |
| US | `way/487161370` | Main Street | en:Bridge No. 2305 |
| US | `way/512992279` | South Street | en:South Street Bridge (Poultney, Vermont) |
| US | `way/756455789` | US Highway 281 | en:US 281 Bridge at the Brazos River |

### The two pending primary-object corrections (applied)

Both used one OSM API read each (`way/94684671/full`, `node/1634148645`, plus one small `map` read to check for a
Type B outline). The values match what a re-import with v5 produces for the group:

| Venue | Before | After |
|---|---|---|
| Château de la Chipaudière (FR) | `heritage_site`, primary `way/305880268` (`landuse=residential` estate, 87,506 m²) | **Malouinière de la Chipaudière**, `castle` / `manor`, primary `way/94684671` (`historic=manor` building), mapped boundary 458 m², location on the building |
| Houblon's Almshouses (GB) | `heritage_site`, primary `way/835440208` (`landuse=residential`, 920 m²) | `monument`, primary `node/1634148645` (`historic=monument`), point only: the only nearby outlines are named shops and unnamed houses, so no Type B boundary applies |

The old primary refs stay as `merged` refs of the same destinations, so stable ids are kept if they qualify again.
Place, locality, region and timezone were kept: the importer had merged each new primary into the same group (same
site), and the timezone and locality lookups were not re-run for these two rows.

### Result

| | After v4 | After v5 |
|---|---:|---:|
| Active venues | 1,199,222 | **1,199,216** (+10 restored, −16 excluded) |
| Inactive venues | 458 | 464 |
| `heritage_site` | 2,192 | 2,184 |

Tests: `test_heritage2_v5_restores_only_verified_public_sites`, `test_heritage2_v5_keeps_the_general_nrhp_exclusion`,
`test_heritage2_v5_curated_unsuitable_are_rejected`, `test_curated_exclusion_does_not_touch_other_objects_with_the_id`.
Record: `heritage2_correction.json` (`v5`).
