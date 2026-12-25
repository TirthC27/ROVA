# `heritage=2` audit: United States and France (rules v4)

Date: 2026-12-25. Database: development catalogue in the Kiro Cloud sandbox (no production database exists).
Rules: version 3 (digest `2aea78427cb7`) → version 4 (digest `b49e59a72c6f`). Correction record:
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

* **Under-tagged US house museums are lost.** Some of the 108 plain NRHP buildings are museums or state historic
  sites that OSM does not tag as such. From general knowledge (not verified on site): Joseph Priestley House,
  Moffatt-Ladd House, MacPheadris–Warner House, Wentworth–Coolidge Mansion, Wentworth-Gardner House, Hollenberg
  Pony Express Station, Redcliffe Plantation, Old State Capitol, Buccleuch Mansion, George W Norris Home, Marland
  Mansion, Traveller's Rest, Alexander Campbell Mansion, Sequoyah's Cabin, Boyhood Home of Sinclair Lewis,
  Bernhard Warkentin Homestead, Historic General Dodge House, Muscle Shoals Sound Studio and Governor's Mansion
  (Texas). That is about 20, against about 85 private houses, offices, flats and commercial buildings removed.
  Rokeby (a museum farm mapped as `landuse=farmyard`) and Jackson Covered Bridge (TIGER-named road segment) are
  also lost. Two of these stay in the catalogue through separate OSM objects: the museum points "Warner House
  Museum" and "Robeby Museum" (sic, OSM spelling) are active `museum` venues. They come back on the next refresh after OSM adds `tourism=museum` or `tourism=attraction`. This is
  a precision-over-recall choice like the earlier GB `wikidata` and lake-area decisions. To reverse it, delete
  the last `unless` entry of the `heritage=2` rule.
* **Residual false positives that tags cannot separate** (kept, 16):
  * 6 US and 1 French road segments carrying a street name with no `tiger:name_base` ("Adams Avenue", "Gray
    Hill Road", "Battle Creek Road", "Main Street" (Burton Brook Bridge), "South Street", "US Highway 281",
    "Rue Saint-Antoine"). Their `bridge:name` differs from `name`, but the rule language cannot compare two
    tags.
  * About 9 French plain buildings named after their current occupant ("France 3 Alsace", "Conseil
    Départemental des Deux-Sèvres", "Hôtel de Police", "Tribunal de commerce", "Chambre de commerce et
    d'industrie", two "Hôtel de la Préfecture").
* **Left for the next refresh (2).** Château de la Chipaudière (FR) and Houblon's Almshouses (GB) are groups
  whose primary object is now excluded, but a merged object is still a venue (`castle`, `monument`). A v4
  re-import keeps the destination and switches its primary object and geometry. That cannot be reproduced
  without the extract, so both rows are unchanged until their country is next refreshed. Neither is a false
  positive.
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

The rules digest changed, so the scheduler (`schedule.py`) considers every extract due on its next run. The
correction above already gives the database the v4 result, so that refresh changes nothing for these rows except
the 2 listed above. In production there is no catalogue yet: the first import runs with v4.

## Derived artefacts updated

* `COVERAGE_REPORT.md` / `coverage_report.json`: counts regenerated. The query benchmark was not re-run because
  181 venues (0.015 %) do not change query plans.
* ROVA-OpenData export regenerated (18:48 UTC) and validated: ok, counts equal to the database
  (`OPEN_DATA_EXPORT_PREVIEW.md`).
