# India venue coverage audit (2026-12-25)

The Sprint 1 import (rules v1) gave India 34,308 active venues. Germany has 168,958 and the US 352,997. This
audit checks whether the gap comes from OSM data or from missing or wrong rules. It led to rule set version 2
and a cross-border fix in the pipeline. An independent code review of the version 2 commit then led to version 3
([Rule changes](#rule-changes)). The final India import, run 87 with rules v3, has **34,455 active venues**.

Rule set history: v1 (Sprint 1, commit 774797d) → v2 draft (used for `india_audit.json` and the first GB dry run,
never committed) → v2 (commit e8f7e57) → v3 (commit 73e0a75, current).

## Method

Inputs:

| File | Content |
|---|---|
| `backend/var/india_audit_before.json` | Audit with the Sprint 1 rules (v1), run before any correction |
| `docs/backend/venues/india_audit.json` | Audit with the first draft of the v2 rules. Its spot checks use the original name matcher, without aliases |
| `backend/app/domains/discovery/venues/config/venue_rules.yaml` | Current rules, `version: 3` |
| `git show e8f7e57:backend/app/domains/discovery/venues/config/venue_rules.yaml` | Rules `version: 2` |
| `git show 774797d:backend/app/domains/discovery/venues/config/venue_rules.yaml` | Sprint 1 rules, `version: 1` |
| `docs/backend/venues/corrections_comparison.json` | Sprint 1 against the final corrections data (runs 87–89): per-country counts, new and deactivated venues by category |

Script: `backend/scripts/venue_audit.py`. It streams the extract once and writes nothing to the database. It keeps
every object that has a name, `name:en` or one of these keys: `tourism`, `historic`, `leisure`, `natural`,
`heritage`, `man_made`, `waterway`, `boundary`, `amenity`, `landuse`, `place`. Each object is run through
`classify()` with the given rule set. The script then produces four sections:

1. `classification_outcomes`: how many candidates became a venue and how many were rejected, by reason.
2. `spot_checks`: 75 well-known Indian destinations, matched by name. A name matches when all query tokens occur
   in `name`, `name:en`, `alt_name`, `official_name` or `int_name`, with at most 3 extra tokens. For each match
   the script records the relevant tags, the classification, and whether the OSM ref belongs to an active
   destination in the database.
3. `uncovered_named_values`: named objects that no rule matches. The top 40 values per key, each with the number
   that also carry `wikidata` or `wikipedia`. `amenity` is limited to tourism-relevant values. `landuse` and
   `place` count only with `wikidata` or `tourism`.
4. `not_notable_signals`: for candidates rejected as `not_notable`, how many carry other tags (`website`,
   `wikimedia_commons`, `name:en`, `building`, `heritage:*`, `ref:*`...). This shows whether the notability rule
   ignores real evidence.

Commands to reproduce (from `backend/`, with India imported in the database):

```
uv run --group ingest python scripts/venue_audit.py --pbf india-latest.osm.pbf --country IN --out ../docs/backend/venues/india_audit.json
```

Limits of the audit counts:

* The extract includes a border margin with neighbouring countries. Sections 1, 3 and 4 count those objects too.
* `classify()` sees tags only. The area rule (`notability_by_area_m2`, religious footprints ≥ 2,000 m²) and the
  country assignment run later in the pipeline. The audit therefore counts large temples as `not_notable` and
  does not drop objects outside India. Its venue counts (32,286 with v1) are not comparable with the import
  (34,308).
* `india_audit.json` was produced with the first v2 draft, which still counted `wikimedia_commons` as a
  notability signal. The 64 religious sites with `wikimedia_commons` are missing from its `not_notable` list
  for that reason. The final v2 rules (below) differ from that draft.
* `heritage:operator` is counted twice per object in section 4 (once as a listed signal and once as a
  `heritage:*` key). For example, `heritage_site` shows 46 for 23 objects.

## Why India has fewer venues

1. **OSM mapping density.** India has fewer named, mapped parks and attractions per area than Germany or the US.
2. **Ordinary places of worship are excluded on purpose.** About 54,000 named places of worship in the extract
   carry no notability signal (54,444 in the v1 audit). Of these, only 64 have `wikimedia_commons`, 282 a
   `website` and 1,433 a `name:en`. 19,784 are just building outlines. Mapped religious footprints of at least
   2,000 m² are admitted by area (2,826 in India).
3. **No name.** About 31,000 candidate objects have no name at all (30,918 in the import filter pass). A venue
   without a name cannot be presented without inventing one.

## Category counts (Sprint 1, run 13, rules v1)

34,308 active venues.

| Category | Venues |
|---|---:|
| park | 12,207 |
| religious_site | 4,574 |
| market | 3,052 |
| tourist_attraction | 2,361 |
| shopping_mall | 2,131 |
| monument | 1,214 |
| viewpoint | 1,028 |
| garden | 999 |
| museum | 853 |
| beach | 612 |
| fort | 608 |
| nature_reserve | 557 |
| castle | 506 |
| waterfall | 464 |
| mountain_peak | 440 |
| archaeological_site | 424 |
| all other categories (each below 300) | 2,278 |

Per-category changes from the corrections are in `docs/backend/venues/corrections_comparison.json`.

## Rejection reasons

Sprint 1 import, run 13, rules v1. The object counts are per country; the category figures cover the whole
extract (see the note below the table).

| Reason | Objects (in India) | Largest categories (whole extract) |
|---|---:|---|
| not_notable | 126,969 | religious_site 70,487; lake 39,703 (incl. unnamed); mountain_peak 6,837; natural_attraction 5,363; island 4,223; shopping_district 2,940; historic_site 2,703 |
| no_name | 30,918 | park 19,971; garden 4,282; observation_deck 1,355 |
| private_access | 737 | |
| industrial | 106 | |
| other reasons | small | |

Note on the two bases. The listed `not_notable` categories add up to 132,256, more than the 126,969 total,
because the two columns count different sets:

* **Verified:** the object counts are run 13's per-country figures (`rejected_counted_over: "country"` in
  `coverage_report.json` at commit 774797d). Run 13 started three seconds after commit 94cd965, whose pipeline
  staged every rejected object, so these are rejected objects whose position was assigned to India. Objects in the
  border margin, objects without assemblable geometry, and the 2,826 religious footprints later admitted by area
  are not in them.
* **Consistent but not re-read:** the category figures match a whole-extract count. Their sum (132,256) is 201
  below the whole-extract `not_notable` count of the v1 audit (132,457, `india_audit_before.json`), and the table
  lists only the largest categories. Their likely source is the filter-pass counter
  `extract_passes.rejected_by_category` of run 13, which is stored only in the database and was not re-read for
  this document.

The audit's own counts, which cover named and unnamed candidates by tags only (see Method):

| Outcome | v1 (`india_audit_before.json`) | v2 draft (`india_audit.json`) |
|---|---:|---:|
| venue | 32,286 | 32,541 |
| rejected: not_notable | 132,457 | 155,508 |
| rejected: no_name | 30,747 | 30,774 |
| rejected: private_access | 737 | 737 |
| rejected: industrial | 106 | 106 |
| rejected: commercial_shop | 52 | 52 |
| rejected: business_name | 25 | 25 |
| rejected: private_residence | 23 | 24 |
| rejected: disused | 18 | 18 |
| rejected: accommodation | 11 | 12 |
| rejected: food_and_drink | 6 | 6 |
| rejected: military | 5 | 5 |
| rejected: office | 4 | 5 |
| rejected: restricted | 1 | 1 |

`not_notable` grows by 23,051 with v2 because the new rules turn more objects into candidates (for example 1,795
`mountain_pass` and 1,990 `landmark` candidates without notability in the draft run). Most of them are then
rejected.

## Spot checks

75 well-known destinations were queried.

| Run | Imported | No OSM object with a matching name |
|---|---:|---:|
| v1 audit, original name matcher | 67 | 4 |
| v2 draft audit, original name matcher | 69 | 4 |
| After manual check and aliases in the script | 75 | 0 |

The 8 queries without an imported match in the v1 audit:

| Query | Finding | Outcome |
|---|---|---|
| Amer Fort | OSM spelling "Amber Fort". The matcher only found node/8043906202 "Amer Fort", which has no venue tags | Imported as relation/2591473 |
| Kandariya Mahadeva Temple | OSM spelling "Kandariya Mahadev Temple" | Imported as way/199055924 |
| Sanchi Stupa | OSM name "Great Stupa" | Imported as way/120391929 |
| Lalbagh Botanical Garden | OSM spelling "Lalbagh Botanical Gardens" | Imported as way/15802464 |
| Ranthambore National Park | OSM spelling "Ranthambhore National Park" | Imported as relation/3494941 |
| Kedarnath Temple | OSM name "Kedarnath Mandir". The audit's 9 name matches are other objects: local temples with the same name and a road, e.g. node/8841621923 in Anand, Gujarat (plain `amenity=place_of_worship`, rejected as not notable) | Imported as way/226843462 |
| Rohtang Pass | node/1697618706, `natural=saddle` + `wikidata=Q633415`. No v1 rule covered `natural=saddle` | Genuine exclusion. Fixed: new `mountain_pass` rule. Imported (v2 audit: `venue:mountain_pass`, in database) |
| Pangong Tso | relation/952145, `natural=water`, `water=lake`, `wikidata=Q1032254`. Classified as a lake, but its interior point lies in the Chinese part, so it was dropped as outside India | Genuine exclusion. Fixed: kept because 29.5 % of its area lies in India. The point is moved into the Indian part and the venue gets the `cross_border` flag. Imported |

Six of the eight were OSM spelling differences and were already imported. `venue_audit.py` now has an `ALIASES`
list with these spellings, so a re-run matches them by name. The committed `india_audit.json` was produced
before the aliases were added and still shows 69/75.

## Uncovered tags and decisions

Named objects that no v1 rule matched (`india_audit_before.json`, `uncovered_named_values`).

| Tag | Named objects | With wikidata/wikipedia | Decision |
|---|---:|---:|---|
| natural=saddle | 638 | 44 | Added (`mountain_pass`, with notability) |
| natural=valley | 49 | 6 | Added (`valley`, with notability) |
| natural=wetland | 292 | 42 | Added (`natural_attraction`, with notability) |
| natural=cape | 26 | 2 | Added (`natural_attraction`, with notability) |
| historic=tomb | 143 | 15 | Added (`historic_site` / tomb; needs wikipedia or tourism=attraction) |
| historic=memorial (types not covered by v1) | 552 | 22 | Added (`monument`; needs wikipedia or tourism=attraction) |
| tourism=artwork | 2,077 | 19 | Statues and sculptures added (`landmark`; needs wikipedia) |
| heritage=2 | 31 | 8 | Added (`heritage_site`; needs wikipedia or tourism=attraction; since v3 the second-to-last rule, with exclusions) |
| waterway=dam | 917 | 146 | Not added |
| leisure=stadium | 1,077 | 114 | Not added |
| man_made=bridge | 435 | 29 | Not added |
| tourism=hotel | 15,050 | 199 | Not added (accommodation is excluded by rule) |

Dams, stadiums and bridges are infrastructure or sports facilities, not tourist venues by the sprint definition.
A dam or bridge that is an attraction is usually tagged `tourism=attraction` and is already imported. Hotels and
other accommodation stay excluded.

Other large uncovered groups are out of scope by definition: `place=village/town/hamlet` (settlements),
`waterway=stream/river/canal`, `amenity=library` (5,550), `leisure=pitch/playground`, `boundary=administrative`.

## Thresholds examined

| Threshold | Evidence | Decision |
|---|---|---|
| Religious footprint 2,000 m² | 3,263 not-notable religious polygons lie between 1,000 and 2,000 m². A sample of 25 was almost all parish churches and neighbourhood temples | Kept at 2,000 m² |
| Named lakes without notability | A diagnostic run staged all of them: 3,642 lake venues with an area candidate, of which 2,436 named lakes were admitted only by area at threshold 0. Samples were irrigation reservoirs and village tanks ("Kanher Reservoir", "Bonala tank", "Tank No 10", "Elevated water reservoir") | No area threshold for lakes. Large reservoirs without wikidata stay excluded |
| `wikimedia_commons` as a notability signal | Part of the first v2 draft. In the v1 audit only 64 of 54,444 not-notable religious sites carry it. Dropped after the Great Britain check of that draft (next section) | Not used |

## Cross-country check (Great Britain)

New rules apply to every country. A Great Britain dry run checked that they do not import irrelevant objects
elsewhere.

| Rule set | GB venues added (dry run) | Main additions |
|---|---:|---|
| First v2 draft | +3,046 | 1,005 heritage_site from `heritage=2` + wikidata (listed buildings, e.g. "DH Business Advisors & Bashir Associates"); 655 artworks incl. plates and installations; 296 memorials; 195 churches |
| Final v2 | +868 | 292 heritage_site; 145 valleys; 132 sculptures; 78 statues; 93 capes; 39 wetlands; 32 memorials; 22 passes |

Changes from the draft to v2: `heritage=2`, tombs, memorials and artworks need `wikipedia` or
`tourism=attraction` (v2 tombs also accepted `heritage=1`), and `wikimedia_commons` is not a notability signal. GB
was then imported with v2 (run 86): 83,111 → 83,976 active venues. The review of v2 then showed that the v2 rule order
could turn listed museums, parks and war memorials into `heritage_site` and admit functional buildings
([Rule changes](#rule-changes)). Re-processing GB with v3 (run 89) deactivated 75 `heritage_site` venues that
run 86 had added; GB now has 83,903 active venues.

## Rule changes

### v1 → v2

Diff of `venue_rules.yaml` between commit 774797d (`version: 1`) and commit e8f7e57 (`version: 2`).

| Section | Change |
|---|---|
| `version` | 1 → 2 |
| `categories` | New `mountain_pass` (group natural, similarity_group mountain, theme mountain, `max_boundary_km2: 50`) and `valley` (same, `max_boundary_km2: 5000`). Both codes existed before for the Wikidata source only. The comment listing Wikidata-only codes drops `mountain_pass`, `valley` and `heritage_site` |
| `rules`, heritage | New, after `heritage=1`: `heritage_site` for `heritage=2`, `require_any: [wikipedia, "tourism=attraction"]` |
| `rules`, heritage | New, before the memorial rules: `historic_site` / subcategory `tomb` for `historic=tomb`, `require_any: [wikipedia, "tourism=attraction", "heritage=1"]`. In v1 `tomb` was in the `unless` list of the generic historic rule, so no rule matched tombs. It stays in that list |
| `rules`, heritage | New, after the existing memorial rule: `monument` for any other `historic=memorial`, `unless memorial: [plaque, blue_plaque, stolperstein, ghost_bike, bench, stone, cross, grave]`, `subcategory_from: memorial`, `subcategory_default: memorial`, `require_any: [wikipedia, "tourism=attraction"]`, `sensitive: true`. The existing rule for `war_memorial, statue, obelisk, monument, sculpture` (no notability requirement) is unchanged |
| `rules`, natural | `natural_attraction` with notability: `wetland` and `cape` added to `[glacier, dune, rock, stone, sinkhole, gorge, canyon]` |
| `rules`, natural | New: `mountain_pass` for `natural=saddle` and for `mountain_pass=yes`, each `require_any: *notability` |
| `rules`, natural | New: `valley` for `natural=valley`, `require_any: *notability` |
| `rules`, attractions | New, before lighthouses: `landmark` for `tourism=artwork` with `artwork_type: [statue, sculpture]`, `subcategory_from: artwork_type`, `require_any: [wikipedia, "tourism=attraction"]` |
| `dedup.compatible_sets` | `mountain_pass` added to `[viewpoint, observation_deck, mountain_peak]` |

Unchanged in v2: the `notability` list, `notability_by_area_m2` (`religious_site: 2000`), all exclusions, the
lake, peak and place-of-worship rules, association and boundary settings.

### v2 → v3 (after the code review)

An independent code review of commit e8f7e57 (`backend/var/review_e8f7e57.md`, verdict NEEDS_CHANGES) found that
the `heritage=2` rule, placed directly after `heritage=1`, pre-empted every rule below it because the first
match wins. Listed museums, parks, lighthouses and war memorials with a Wikipedia tag became `heritage_site`, war
memorials lost their `sensitive` flag, and wayside crosses, plaques, schools and railway stations with
`heritage=2` + `wikipedia` became venues. The review also found two signals that could never match. Diff of
`venue_rules.yaml` between commit e8f7e57 (`version: 2`) and commit 73e0a75 (`version: 3`):

| Section | Change |
|---|---|
| `version` | 2 → 3 |
| `rules`, heritage | The `heritage=2` rule moved from after `heritage=1` to the end of the list, directly before `tourist_attraction`. Still `require_any: [wikipedia, "tourism=attraction"]`. New any-of `unless`: `historic` wayside_shrine, wayside_cross, boundary_stone, milestone, grave, stone, plaque, district; `memorial` plaque, blue_plaque, stolperstein, bench, grave; `amenity` school, college, university, kindergarten, bank, townhall, courthouse, hospital, clinic, police, post_office, library, fire_station, pub, bar, restaurant, cafe, fuel; any `railway=*`; any `public_transport=*`; `building` house, residential, apartments, detached, semidetached_house, terrace, farm, farm_auxiliary, barn, school, hospital, train_station, office, commercial, industrial, retail |
| `rules`, heritage | Tomb rule: `require_any: [wikipedia, "tourism=attraction"]`. `heritage=1` removed: a tomb with `heritage=1` matches the earlier `heritage=1` rule, so the signal never applied |
| `rules`, attractions | Artwork rule (statue/sculpture): `require_any: [wikipedia]`. `tourism=attraction` removed: an object cannot be `tourism=artwork` and `tourism=attraction` at once |

Code changes in the same commit: `unless` accepts a list with any-of semantics (`config.py`, `classify.py`).
`locality_places` must be a list of strings. Runs store a digest of both configuration files, so a rule edit
without a version bump also re-processes an extract.

### Pipeline changes outside the YAML

The cross-border step in `backend/app/domains/discovery/venues/staging.py` (commit e8f7e57): a venue whose
interior point lies in a country that no extract serves is kept for a target country when at least 25 % of its
mapped area lies there. Its point moves into that part, it keeps the full boundary, and it gets the
`cross_border` flag. Since commit 73e0a75 the step is passed the list of configured countries, and it skips any
OSM object that is already an active destination of a country outside the run's targets, so two extracts
cannot claim the same venue in turn.

## Result

Final India import with rules v3: run 87 (full), **34,455 active venues** (+147 net against 34,308 in Sprint 1).
The v2 import (run 53, replication sequence 5007) had 34,457.

* Active venues created during the corrections: 148. The largest groups are 45 `mountain_pass`, 41 wetlands
  (`natural_attraction`), 13 tombs (`historic_site`), 13 statues (`landmark`), 13 memorials (`monument`),
  5 `valley` and 3 `heritage_site`.
* 2 venues carry `cross_border`: Pangong Tso (relation/952145) and Sunderbans National Park
  (relation/13617703).
* Deactivated venues (`inactivated_by_rule_changes` in `corrections_comparison.json`): 110 venues that
  intermediate correction runs (47, 53 and 87) deactivated again after an earlier correction run had added them.
  By category: 55 `religious_site`, 11 `monument`, 9 `natural_attraction`, 9 `nature_reserve`,
  8 `historic_site`, 5 `mountain_peak`, 4 `heritage_site`, 4 `landmark`, 3 `lake`, 2 `national_park`. One further
  Sprint 1 venue (a `religious_site`) was deactivated by run 43. All have status `inactive` with
  `inactive_reason = source_removed` and were not deleted. India now has 137 inactive venues (26 from Sprint 1).
* Spot checks: 75/75 present after the v2 import (run 53). This audit has no spot-check result for run 87.
* Exact per-category additions: `docs/backend/venues/corrections_comparison.json`.

India's national boundary relation cannot be assembled from the Geofabrik extract (1 of 1,531 member ways is
missing). State boundaries stand in for it, as in Sprint 1.

## Limitations

* Major sites tagged only as plain places of worship, without any notability tag, are still excluded unless they
  are mapped as a footprint of at least 2,000 m².
* Large reservoirs without wikidata are excluded.
* Mountain peaks without wikidata are excluded (3,435 named peaks in the v1 audit).
* OSM India maps many venues as nodes (viewpoints, waterfalls), so they have no boundary.
* `heritage=2` objects without `wikipedia` or `tourism=attraction` stay excluded. The v2 draft audit lists 23
  such named objects that carry `heritage:operator` and `ref:nmma` (likely nationally protected monuments).
* Spot checks cover 75 known places. They show that famous sites are present. They do not measure coverage of
  less-known places.
