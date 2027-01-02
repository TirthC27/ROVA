# Venue catalogue: architecture and runbook

Sprint 1 (2026-12-24/25). One OpenStreetMap pipeline imports tourism-relevant venues and their boundaries for
every configured country into the existing `destinations` table, which the existing discovery API serves.

Related: [REPOSITORY_AUDIT.md](REPOSITORY_AUDIT.md) · [COVERAGE_REPORT.md](COVERAGE_REPORT.md) (generated) ·
[GOA_VALIDATION.md](GOA_VALIDATION.md) · [OSM_LICENSING.md](OSM_LICENSING.md) · [SPRINT1_REPORT.md](SPRINT1_REPORT.md) ·
[PRODUCTION_REPRODUCIBILITY.md](PRODUCTION_REPRODUCIBILITY.md)

## Architecture

```
Geofabrik .osm.pbf (one per extract, countries.yaml)
  │  download: pinned dated URL, 64 MB HTTP Range chunks, retries, slow-transfer watchdog, MD5 check
  ▼
Pass A (pyosmium, C++ tag filters, streaming)  ──►  4 small filtered PBFs (checkpoints, ~3 % of the extract)
  A1 exact rule tags + admin relations · A1s "historic=*" · A2 named buildings · A3 venue-type buildings
  ▼
Pass B (pyosmium node-location index + area assembler on the filtered files only)
  │  classify (venue_rules.yaml) · names · WKB geometry · batched COPY (5,000 rows)
  ▼
PostGIS staging (UNLOGGED tables venue_staging.*_<run>, dropped after the run)
  validate geometry → country / region / district / locality → deduplicate → Type B association →
  timezone (timezone_areas) → hash
  ▼
resolve stable ids (destination_osm_refs → wikidata= → nearby same-name destination → new uuid)
  ▼
places upsert · destinations upsert (20,000-row batches, one commit each) · alias upsert · deactivate missing
  ▼
venue_ingestion_runs (status, source sequence, statistics, timings, slow statements)
```

* **One toolchain**: pyosmium 4.4.0 (already the repository's optional `ingest` dependency). No osm2pgsql,
  Overpass, Kafka, Elasticsearch, separate databases or per-country code.
* **Runs outside the API**: `scripts/venue_ingest.py` is a separate process with its own 3-connection pool.
  Long work happens in UNLOGGED staging tables; writes to `destinations` are short batched transactions, so API
  reads are never blocked. It does not use the Postgres job queue (a country run is longer than the queue's
  10-minute lock timeout).
* **Memory**: country data never sits in Python memory. Pass A streams, pass B reads only the filtered files.
  Measured peak RSS 2.7 GB (the US).
* **Concurrency**: a PostgreSQL advisory lock allows one run per extract. Extracts are processed
  sequentially by the CLI.

## Configuration

| File | Content |
|---|---|
| `backend/app/domains/discovery/venues/config/venue_rules.yaml` | Categories (label, group, theme, `sensitive`, maximum boundary area), ordered OSM tag rules, exclusions, notability signals, name keys, dedup thresholds, association rules, geometry thresholds |
| `backend/app/domains/discovery/venues/config/countries.yaml` | Extracts (Geofabrik URL, replication URL, target countries), countries (ISO code, extract, fallback timezone, per-region timezone overrides, languages, admin levels, `locality_places`, refresh days), validation regions (`goa`), excluded countries (`CN`) |

Both files are validated at load time: unknown categories, bad codes, an excluded country, an extract that does
not list its country, or a `locality_places` value that is not a list of strings all fail loudly. **Adding a
country** = one `countries` entry (plus an `extracts` entry if no existing extract covers it). No code or schema
change.

In `venue_rules.yaml`, a rule's `unless` is either one tag match or a list of tag matches. A list means any-of:
the rule does not apply if any entry matches (used by the `heritage=2` rule, [Classification](#classification)). Inside
a rule's `unless` entries (rules version 4), `"!*"` means "key absent": `{building: "yes", amenity: "!*"}` is a
building without an `amenity` tag. Loading rejects `"!*"` in `match`, in lists, in exclusions and in an entry
with no present key.

Per-country options that changed in the Sprint 1 corrections:

| Option | Meaning |
|---|---|
| `admin.locality` | OSM `admin_level` values for the locality, tried in the listed order of preference. India `[8, 10, 9]`, Malaysia `[7, 8]`. The first listed level is stored in `places` as kind `city`, further levels as kind `area` (see [Country and administrative attribution](#country-and-administrative-attribution)) |
| `locality_places` | OSM `place=*` polygon types used as locality when no configured admin boundary contains the venue. Optional; default `[city, town, village, municipality]`; must be a list |
| `timezone` | **Fallback only.** Venue timezones come from the IANA timezone polygons ([Timezones](#timezones)). This value (or a `timezone_by_region` override) is used when no polygon release is loaded or no polygon lies within 25 km. `null` for countries with several zones (US, CA, AU), so such a venue gets no guessed timezone (an existing value is kept) |

## Classification

Rules are evaluated top to bottom and the first match wins. A rule matches tags (`key: value`, `key: [a, b]`,
`key: "*"`), can have `unless` (one match or an any-of list), and can require a **notability signal**
(`require_any`). Categories in rule set version 5 (`version: 5` in `venue_rules.yaml`). Rules added in version 2
are marked *v2*; *v3* and *v4* mark what versions 3 and 4 changed (version 5 adds only the curated entries below):

| Group | Categories (OSM tags, abbreviated) |
|---|---|
| Natural | beach (`natural=beach`), waterfall, lake (named water + notability), viewpoint, park, garden (public only), national_park (`boundary=national_park`, `protected_area` + `protect_class=2`), nature_reserve, picnic_site, natural_attraction (hot spring, geyser, arch; dunes/rocks/gorges with notability; *v2*: `natural=wetland` and `natural=cape` with notability), mountain_peak and cave (notability), bay and island (notability), *v2*: mountain_pass (`natural=saddle` or `mountain_pass=yes`, with notability), *v2*: valley (`natural=valley` with notability) |
| Attractions | tourist_attraction (`tourism=attraction`, business names excluded), landmark (lighthouse; windmill/obelisk with notability; *v2*: `tourism=artwork` with `artwork_type` statue/sculpture and a `wikipedia` tag, *v3*: `wikipedia` is the only accepted signal), observation_deck, monument (`historic=monument`; memorials of type war_memorial/statue/obelisk/monument/sculpture; *v2*: other `historic=memorial` with `wikipedia` or `tourism=attraction`, never plaques, stolpersteine, ghost bikes, benches, stones, crosses or graves), recreation_area |
| Heritage and culture | fort (`historic=fort`, fortress-type castles), castle/palace, museum, art_gallery, historic_site (selected `historic=*` with notability; *v2*: `historic=tomb` with `wikipedia` or `tourism=attraction`, subcategory `tomb`), heritage_site (`heritage=1`; *v2*: `heritage=2` with `wikipedia` or `tourism=attraction`, *v3*: evaluated last, with exclusions, *v4*: more exclusions from the US and France audit, see below), archaeological_site, cultural_attraction (arts centre, planetarium) |
| Religious | religious_site with subcategory temple/church/mosque/gurdwara/synagogue/shrine/monastery (`amenity=place_of_worship` only with notability: wikidata, wikipedia, tourism, historic, heritage, pilgrimage, cathedral/basilica, **or a mapped footprint ≥ 2,000 m²**) |
| Entertainment | zoo, aquarium, theme_park, water_park |
| Shopping | shopping_mall, market (`amenity=marketplace`), shopping_district (`landuse=retail` with notability) |

`historic=tomb` stays in the `unless` list of the generic `historic=*` rule, because tombs have their own rule.

**National heritage (`heritage=2`).** The rule is the second-to-last rule, directly before `tourist_attraction`.
Every more specific rule is tried first, so a museum, park, lighthouse or war memorial that also carries
`heritage=2` keeps its own category, subcategory and `sensitive` flag. The rule needs `wikipedia` or
`tourism=attraction` (`wikidata` alone is not enough) and does not apply when any of these matches:

| Key | Excluded values |
|---|---|
| `historic` | wayside_shrine, wayside_cross, boundary_stone, milestone, grave, stone, plaque, district |
| `memorial` | plaque, blue_plaque, stolperstein, bench, grave |
| `amenity` | school, college, university, kindergarten, bank, townhall, courthouse, hospital, clinic, police, post_office, library, fire_station, pub, bar, restaurant, cafe, fuel; *v4*: social_facility, studio |
| `railway`, `public_transport` | any value |
| `building` | house, residential, apartments, detached, semidetached_house, terrace, farm, farm_auxiliary, barn, school, hospital, train_station, office, commercial, industrial, retail; *v4*: warehouse |
| *v4*: `healthcare`, `club`, `demolished`, `demolished:building`, `destroyed:building` | any value |
| *v4*: `tourism` + `information` | information + office (tourist offices) |
| *v4*: `place` | city, town, village, hamlet, suburb, quarter, neighbourhood, city_block, isolated_dwelling, farm, allotments (settlements are places, not venues) |
| *v4*: `protected_area` | historic_district |
| *v4*: `landuse` | residential, farmyard, farmland, orchard, allotments |
| *v4*: `highway` (motorway … service, track, road, busway) | when the way is not a bridge, or carries a US Census street name (`tiger:name_base`) |
| *v4*: `heritage:operator` nrhp/nhl + `building=yes` | when the building has none of `amenity`, `tourism`, `attraction`, `leisure`, `man_made`, `opening_hours`, `fee` (Wikipedia covers nearly every US National Register listing, so `wikipedia` is no evidence of a visitor destination there) |

Version 4 came from the US and France audit ([HERITAGE2_AUDIT.md](HERITAGE2_AUDIT.md)) and was applied to the
development database without a re-import (181 venues deactivated, 2 reclassified). It uses the `"!*"`
("key absent") value, which is allowed only inside a rule's `unless` entries.

**Curated entries (version 5).** Two lists keyed by Wikidata id, limited to `heritage=2` objects: a rule placed
before the `heritage=2` rule restores 10 sites that v4 excluded but whose operator publishes public access
(museum hours, public tours, a county visitor route), and an exclusion (`curated_unsuitable`) removes 16 road
segments and occupant-named buildings whose suitability could not be established. Each id has its evidence in
[HERITAGE2_AUDIT.md](HERITAGE2_AUDIT.md) ("Curated review"). Add an id only with an official source; the general
exclusions stay as they are.

**Excluded** (reason code in reports): `private_access` (access=private/no/military), `military`, `disused`,
`private_residence` (house-type buildings unless a museum/attraction), `office`, `industrial`, `restricted`
(prisons), `accommodation` (hotels, guest houses, beach resorts, camp sites), `food_and_drink`,
`commercial_shop` (any shop except malls), `business_name` (attractions named like a resort/hotel/restaurant),
`no_name`, `not_notable`. A missing English name or a missing boundary never rejects a venue.

**Sensitive venues**: `religious_site` and memorials (both `historic=memorial` rules) are stored with
`crowd_contribution_eligible = false` (185,454 religious sites and 30,507 memorials in the Sprint 1 import, rule
set version 1). No contribution tracking is implemented here.

**How the rules were chosen.** The version 2 additions come from the India audit (`scripts/venue_audit.py`,
[INDIA_AUDIT.md](INDIA_AUDIT.md)), for example Rohtang Pass (`natural=saddle` + `wikidata`) and Mughal tombs. Each
rule was then checked with a Great Britain dry run. `wikidata` alone and `wikimedia_commons` were rejected as
signals for these rules: they admitted about 1,000 listed buildings, hundreds of small memorials and parish
churches. The first draft would have added 3,046 GB venues; the final version 2 rules added 868. An independent
code review of the version 2 commit (`backend/var/review_e8f7e57.md`) then found that the `heritage=2` rule, placed
directly after `heritage=1`, pre-empted the monument, memorial, museum, park and lighthouse rules: it
reclassified such venues as `heritage_site`, removed the `sensitive` flag from listed war memorials, and admitted
wayside crosses, plaques, schools and stations. Version 3 moves the rule to the end with the exclusions above,
and drops the `heritage=1` signal of the tomb rule and the `tourism=attraction` signal of the artwork rule (neither
could match). Re-processing Great Britain with version 3 deactivated 75 `heritage_site` venues that version 2 had
added. `mountain_pass` and `valley` are existing category codes (migration `0002`, previously used only by
Wikidata), so no migration was needed.

## Boundaries

| Type | `boundary_type` | Source | Confidence |
|---|---|---|---|
| A | `mapped` | The venue's own closed way or multipolygon relation | `high`; `medium` when repaired or multi-part |
| B | `associated` | A point venue inside a building/site outline: **named** outline with a common name key (`medium`), or an **unnamed** building whose `building=` value fits the category (church, temple, museum, mall…) and that contains no other venue (`low`). Outlines over 250,000 m² are never used. The nearest building is never used | `medium` / `low` |
| C | `none` | No reliable boundary. The venue stays discoverable with its point | null |

The database enforces `boundary IS NULL ⇔ boundary_type = 'none' ⇔ boundary_confidence IS NULL`. No circle or
estimated polygon is ever stored. Provenance: `boundary_source_ref` (e.g. `way/123`), `boundary_flags`,
`boundary_area_m2`, `boundary_updated_at`. A boundary is mapped data, not a verified entrance or geofence.

### Geometry validation

All coordinates are WGS84 (SRID 4326). Staging uses `geometry`; areas and distances use `geography` (metres,
correct worldwide); stored columns are `geography` (ADR-B003).

| Case | Handling |
|---|---|
| Invalid polygon (self-intersection etc.) | `ST_MakeValid(…, 'method=structure')`; kept as `repaired` only if the area changes by ≤ 10 %; otherwise `repair_rejected` (point-only) |
| Degenerate (< 10 m²) | rejected (`degenerate`), venue kept point-only |
| Oversized for its category (e.g. beach > 30 km², museum > 5 km²) | rejected (`oversized`), venue kept point-only |
| Multiple disconnected parts | kept, flagged `multi_component`, confidence `medium` |
| Relation without assemblable geometry | `no_geometry` (rejected; counted in the report) |
| Missing/invalid coordinates (incl. 0,0) | `invalid_coordinates` (rejected) |
| Representative point | the mapped label node when one was merged in, else `ST_PointOnSurface` |
| API size | `GET /destinations/{id}/boundary` simplifies with `ST_SimplifyPreserveTopology` (default 5 m) or returns `detail=full`; the stored source geometry is never modified, and list endpoints never load polygons |

### Country and administrative attribution

OSM `boundary=administrative` relations at the configured `admin_level`s are assembled in pass B. Country =
level-2 polygon with `ISO3166-1`; venues just offshore (beaches, islets) take the nearest target country within
1 km, never one inside another country's polygon. If a national relation cannot be assembled (Geofabrik's India
extract lacks one of its 1,531 member ways), the country's first-level subdivisions (by `ISO3166-2` prefix)
stand in. Region/district/locality: the configured levels are tried in the listed order, and the first level with
a containing boundary wins (smallest boundary within a level; 1 km coastal tolerance for region and district).
Nothing is guessed: unresolved values stay null. Imported admin areas are upserted into `places` (simplified
boundaries) with kind `country`, `state` (region levels), `district`, `city` (the first `admin.locality` level) or
`area` (further locality levels, e.g. India's levels 10 and 9, which are villages and wards rather than cities).

**Locality** is resolved in three steps:

1. Admin boundaries at the configured `admin.locality` levels. India uses `[8, 10, 9]` (8 = city/municipal
   boundary, 10 = village, 9 = ward/village level). Malaysia uses `[7, 8]` (7 = city/municipal council areas,
   8 = mukim/town).
2. Named OSM place polygons (closed ways or multipolygons with a `locality_places` value) that **contain** the
   venue. `locality_ref` stays null for these, so `place_id` still points to an imported admin area. Place
   **nodes** are never used: matching a venue to the nearest node would be a guess.
3. The venue's own `addr:city` tag.

| Country | Venues with a locality before (Sprint 1) | After (rules v3 runs 87–89) |
|---|---|---|
| India | 30.4 % | 36.5 % |
| Malaysia | 17.8 % | 32.1 % |
| Singapore | 23.5 % | 99.9 % |
| Great Britain | 51.6 % | 53.3 % |

The remaining gap in India is a data limitation. The India extract has 336 level-8, 2,551 level-10 and 55,505
level-9 boundaries, and 3,851 village and 95 city place polygons. It also has 197,222 village and 506 city place
**nodes**, which are not used. Most rural venues therefore have no containing area.

**Cross-border venues.** An area venue whose representative point lies outside every configured country, but
with at least 25 % of its area inside a target country, is kept for that country. Its point is moved into that
part (`ST_PointOnSurface` of the intersection), the full mapped boundary is kept, and the flag `cross_border` is
set. India examples: Pangong Tso (29.5 % in India) and Sunderbans National Park (60.2 %). Mostly-marine reserves
with less than 25 % of their area in the country are not imported.

Two guards stop a venue from being claimed by two extracts, where it would change country on every run:

* The rule never applies when the point lies in another configured country, because that country's own extract
  imports the venue.
* It never applies to an OSM object that is already an active destination of a country outside this run's
  targets (looked up through `destination_osm_refs`). This covers neighbours whose national boundary the extract
  cannot assemble, for example a US/Canada border lake imported by the Canada extract: the US run then sees no
  country for the point, and the guard keeps the existing assignment.

After the corrections, 3 active venues carry `cross_border`: Pangong Tso and Sunderbans National Park (India) and
North-west Orkney Marine Protected Area (Great Britain).

## Timezones

`destinations.timezone` holds an IANA identifier (e.g. `America/New_York`), computed offline from the
venue's coordinate. No API is called.

| Item | Value |
|---|---|
| Data | [timezone-boundary-builder](https://github.com/evansiroky/timezone-boundary-builder) release `2026f`, `timezones.geojson.zip` (land polygons, 52,008,272 bytes, sha256 `2d160501c844d382233f30b0cd0db2533fe17f93a118a3d38959fe73e3ac20c3`). ODbL 1.0, derived from OpenStreetMap ([OSM_LICENSING.md](OSM_LICENSING.md)). Free |
| Table | `timezone_areas` (migration `0009`): polygons split with `ST_Subdivide` (255 vertices) under a GiST index. One release at a time; a reload replaces the table in one transaction |
| Load validation | The loader refuses a file with fewer than 300 zones (a full release has about 419) or with a zone identifier that the `zoneinfo` database of the host running the loader does not know. It then rolls back, and the previously loaded release stays in place |
| Load (measured) | 419 zones, 71,538 parts, 143 MB in the database, 54 s |
| Lookup | Containing polygon; else the nearest polygon within 25 km (beaches, islets, piers just offshore of the land polygons). The index pre-filter is 25 km expressed in degrees (`TZ_NEAREST_M / DEG_M`), so the full radius holds up to about 75° latitude |
| Fallback | No release loaded (counter `timezone_polygons_not_loaded`) or no polygon within 25 km: the country's `timezone` or `timezone_by_region` value from `countries.yaml`, else null |
| Updates | The timezone is part of the content hash, so a changed value updates the venue on the next import |
| Existing values | A null result never overwrites a stored timezone: the venue upsert writes `coalesce(new, existing)`, the enrichment of linked Wikidata destinations writes `coalesce(polygon, existing)`, and the backfill only writes resolved values. A non-null country fallback can still replace a stored value, which is why the polygons must be loaded before importing |
| Wikidata source | The Wikidata ingester (`app/domains/discovery/ingestion.py`) keeps an existing timezone on re-ingest and fills it only when missing, so it no longer resets polygon timezones to its single-zone country map (null for US, CA, AU) |
| DST | Not stored. `open_now` converts with Python `zoneinfo` at read time (`test_open_now_follows_daylight_saving_time` checks EST and EDT) |

The timezone follows the coordinate, not the country. In the backfill, about 3,600 venues got a zone other than their
country's configured default. Most lie near international borders (1,497 of them up to about 1 km outside their
country's mapped area), for example German venues within about 1 km of the Austrian border in `Europe/Vienna`.

**Backfill** (`venue_ingest.py timezones`, no source re-download): 117 s for all existing destinations.
1,184,795 resolved by containing polygon, 5 by the nearest polygon within 25 km, 71 unresolved (all in Australia,
remote or offshore; they keep their previous value, null). 498,287 rows changed: every US, CA and AU venue had a
null timezone before, plus the border venues above.

**System tz database.** `zoneinfo` reads the operating system's tz database. It is present in this sandbox
(`/usr/share/zoneinfo`). The API image (`backend/Dockerfile`, base `python:3.12-slim`) needs it for `open_now`,
and the worker host that runs the importer needs it for the load validation (without it, every zone counts as
unknown and the load is refused). **Verified in Docker** (BLOCKERS B-34, closed): GitHub Actions run
[51778480986](https://github.com/TirthC27/ROVA/actions/runs/51778480986) built the image and found tz database
2026f (Debian `tzdata 2026f-0+deb13u1`); all 419 tzids of the 2026f release load, and the DST, lookup,
backup/restore and API checks passed ([DOCKER_TIMEZONE_VALIDATION.md](DOCKER_TIMEZONE_VALIDATION.md)). No change
to the Dockerfile or the dependencies was needed. The workflow `.github/workflows/docker-timezones.yml` re-runs on
changes to the Dockerfile, the lock files, `timezones.py` or the CI helpers; it has no schedule, and the base image
tag floats.

**Refreshing.** timezone-boundary-builder publishes a new release every few months. Download the new
`timezones.geojson.zip` and reload it with the `timezones` command ([Running it](#running-it)); the same command
recomputes every destination's timezone.

## Deduplication

Every merge needs a **shared normalized name key** (case-folded, Latin accents removed, punctuation and
stopwords dropped, token set) **and compatible categories** (`compatible_sets`), plus one structural signal:

1. a way that is a member of the venue relation (`relation_member`);
2. two polygons overlapping ≥ 80 % of the smaller (`polygon_duplicate`);
3. a point inside the venue's polygon (`point_in_polygon`);
4. two points within 100 m (`point_duplicate`).

A weaker key without category nouns ("Cabo de Rama" = "Cabo de Rama Fort") only merges venues of the **same**
category. Similar but different names never merge; a beach never merges with a restaurant or hotel (those are
not imported) or with an attraction of another name. Merged objects stay in `destination_osm_refs` as `merged`
aliases. OSM venues with `wikidata=Q…` matching an existing Wikidata destination, or with the same name key
within 300 m of a non-OSM destination, **enrich that destination** (OSM identity, boundary, alt names) instead of
creating a duplicate.

## Stable ids, idempotency and updates

* `destination_osm_refs (osm_type, osm_id) → destination_id` maps every OSM object (primary and merged) to a
  stable ROVA uuid. A re-import resolves through it first, so renames, re-tagging, geometry changes or a polygon
  replacing a point keep the id. A split (two groups claiming one id) keeps the id for the object that was primary.
* `content_hash` per venue: unchanged venues are only stamped (`last_synced_at`, `last_import_run_id`).
  Re-importing the same data changes nothing (tested). Real re-imports: Goa (run 11) 0 inserted, 0 updated,
  566 unchanged; Australia with the same extract (run 25) 0 inserted, 68,345 unchanged, 3 updated because
  deduplication code changed between the two runs.
* **Removed venues** are set `inactive` with `inactive_reason = source_removed` (or `merged`) after a complete
  run, never deleted, so wishlist/footprint/crowd rows stay intact. If more than 10 % (min. 50) of a country's
  venues would disappear in one run, deactivation is skipped and reported (`--allow-mass-deactivation` to
  override). A venue that reappears is reactivated with its old id; a venue an administrator deactivated is
  never reactivated by an import.
* **Merged venues** move users' records only to a survivor a reviewer named (a `duplicate` decision whose primary
  is the survivor), once the import has marked the other record `merged`. In one transaction: footprints, saved
  places, crowd alert subscriptions and Local Awareness posts move. A subscription to both with the same level
  becomes one; with different levels the old one stays on the merged venue, silent, for the user to decide, and is
  never moved later. Names, proximity, overlap, category, a pending candidate or a parent/child decision move
  nothing. Administration (`scripts/venue_hygiene.py`; dry run without `--apply`, reviewer initials required):
  `reviews --state pending`, `show`, `preview` (affected counts), `decide` (approve or `--state distinct` to
  reject), `merge`, `history`.
* **Update mode** (`--update`, used by `scheduled`): compares Geofabrik's replication sequence
  (`<extract>/updates/state.txt`) with the last successful run and skips when unchanged; otherwise refreshes
  the extract. Measured on the UAE extract (sequence 3925 → 3926): 1 updated (boundary changed), 1 removed,
  2,062 unchanged in 64 s; the second call was skipped.
* **Rule set version and digest**: each run stores `rules_version` (the `version` in `venue_rules.yaml`) and,
  in its statistics, `rules_digest` (the first 12 hex digits of a SHA-256 over both configuration files,
  `venue_rules.yaml` and `countries.yaml`). When either differs from the last successful run, `--update`
  re-processes the extract even if the Geofabrik sequence did not change, and `scheduled` treats the extract as
  due before its `refresh_days` have elapsed. The digest catches a configuration edit made without a version
  bump. Runs recorded before the digest existed count as matching. Venues whose result changed are updated
  through the content hash. All 13 extracts carry rule set version 3 data with digest `2aea78427cb7`: India,
  Malaysia/Singapore and Great Britain since runs 87–89, the other 10 since the B-33 refresh through
  `scripts/venue_refresh.sh` (runs 90–96, 130, 131, 134; [b33_refresh_measurements.json](b33_refresh_measurements.json)).
  Rules versions 4 (digest `b49e59a72c6f`) and 5 (digest `1b98e37ef4f3`, 2026-12-25) changed only the `heritage=2`
  exclusions and added curated entries. Their result was applied to the affected rows directly
  ([HERITAGE2_AUDIT.md](HERITAGE2_AUDIT.md)), so the runs still record version 3. The next scheduled refresh of each
  extract re-processes it with version 5.
* **Why not minutely/daily `.osc` diffs**: applying diffs needs a persistent node-location store for the whole
  extract and re-assembly of every affected polygon and relation, i.e. a second ingestion path. Refreshing a
  whole extract costs 1.5–25 minutes per country (measured) and is safe to run every 7–14 days. Limitation:
  changes appear with that delay.
* **Restart safety**: interrupted runs are marked `failed (interrupted)` by the next run, and their staging
  tables are dropped. Downloads resume from the partial file; completed filter passes are reused as checkpoints
  (fingerprint of source file, rules and countries). Exercised for real on Canada and the US, and in B-33 on
  France (run 97 killed after its filter passes; run 130 marked it interrupted and reused the download and all
  four filter checkpoints) and the US (runs 132 and 133 interrupted by a timeout; run 134 finished from the
  checkpoints) ([scheduler_validation.json](scheduler_validation.json)).
* **Load on the API during imports.** The write phase rewrites a country's rows in `destinations` (GiST and
  trigram indexes included) and `destination_osm_refs`. Three settings control it, all without changing the
  result (tested: the same rows and ids with 1-row and 5,000-row batches):

  | Setting | Default | Effect |
  |---|---|---|
  | `ROVA_VENUE_WRITE_BATCH` | 5000 | Staging rows per write transaction (destinations and OSM refs). It was 20,000 before; a 5,000-row transaction takes about 1 s |
  | `ROVA_VENUE_WRITE_PAUSE_MS` | 50 | Pause after each write transaction. 177 batches in the US, so about 18 s in total |
  | `ROVA_VENUE_WRITE_ASYNC_COMMIT` | true | `SET LOCAL synchronous_commit = off` in the importer's write transactions only. If PostgreSQL itself crashes, the last few hundred milliseconds of commits can be lost. Nothing is corrupted: the run is then marked interrupted, and the next run rewrites the same rows idempotently (stable ids, content hash). The API's own transactions are unaffected |

  Two fixes cut write work. First, the lock connection used to stay `idle in transaction` with a snapshot
  (`backend_xmin`) held for the whole run. That stopped page pruning, so only 0.5 % of the France updates were
  HOT updates. It now commits after taking the session-level advisory lock, and 89 % of the US updates were HOT.
  Second, unchanged venues are no longer sent through the upsert, which used to lock each row and evaluate its
  lookups again.

  These changes did not lower the API latency we measured. With all of them in place, `nearby_10km` p95 during
  the US write phase was 91 ms (p99 178 ms, max 489 ms, 0 errors), against 43 ms during the Germany write phase
  before the changes and 7–18 ms with no import running. The API's queries wait on `IO/DataFileRead`: the B-33
  refresh rewrote every venue (all content hashes changed with rules v3), which pushes other pages out of the
  cache. The sandbox host was also shared with other builds. A controlled test replayed the per-row update at
  20,000/0 ms, 5,000/50 ms, 5,000/250 ms and 2,000/100 ms, interleaved with idle periods. No setting differed
  from idle (`nearby_10km` p95 4.6–15 ms against 4.5–15 ms idle), so batch size and pause are not the main lever
  on this host. The write phase took about 0.45 ms per row, against 0.16–0.32 ms per row before, which adds about
  50 s to the US (about 1.5 % of its wall time). Run imports off-peak (the timer runs at 02:30). If p99 matters,
  size `shared_buffers` and RAM to hold `destinations` with its indexes (2.7 GB here, against 2 GB of shared
  buffers). Each run's settings are stored in `stats.write_settings`.

## API (contract 0.5.0, additive)

The Sprint 1 corrections do not change the API: the contract stays 0.5.0. `timezone` is an existing field; it is
now filled from the timezone polygons, and `cross_border` can appear in the boundary `flags`.

| Endpoint | Change |
|---|---|
| `GET /api/v1/destinations` | New `bbox=min_lon,min_lat,max_lon,max_lat` (≤ 4 deg²) map-viewport mode; works with `category`, `limit` ≤ 50 and the cursor; ordered from `lat/lon` or the box centre; `distance_m` only with `lat/lon`. Items gain `subcategory`, `boundary_type`. Point mode unchanged |
| `GET /api/v1/destinations/{id}` | Gains `venue` (subcategory, alt/localized names, region, locality, website, raw `opening_hours`, OSM refs, boundary metadata, sync timestamps). `provenance` carries OpenStreetMap attribution |
| `GET /api/v1/destinations/{id}/boundary` | **New.** GeoJSON (`detail=simplified` default, `tolerance_m` 0.5–1000, or `full`), type, confidence, source ref/url, area, flags, `updated_at`, vertex count, attribution. `geometry: null` for point-only venues |
| `/search`, `/explore`, `/explore/hidden-gems`, `/quiet-nearby`, `/crowds/*` | Unchanged; they now see the imported venues. Discovery never returns a crowd level of its own: `crowd` stays `unavailable` without evidence |

## Running it

Prerequisites: a checkout of this repository (commands run from `backend/`); `uv sync --group ingest`;
`ROVA_DATABASE_URL`; `uv run alembic upgrade head` (head `0010`; `0010` only removes obsolete synthetic places).
Load the timezone polygons **before the first import**; otherwise venues get only the country fallback
timezone (null in the US, Canada and Australia) until the `timezones` command is run.
Disk: ≥ 1.25 × the extract size + 2 GB free in `--work-dir` (checked before downloading), plus database space
for staging (largest measured: 9.5 GB for the US, released after the run).

```bash
cd backend
# Timezone polygons: once per database and after each new timezone-boundary-builder release. The file is
# downloaded by hand from the release page; the importer does not download it.
uv run python scripts/venue_ingest.py timezones --zip /data/timezones.geojson.zip --release 2026f
# Recompute destination timezones from the loaded release only (no --zip)
uv run python scripts/venue_ingest.py timezones
# Development: validation region, dry run first (writes nothing but the run log)
uv run --group ingest python scripts/venue_ingest.py run --region goa --dry-run
uv run --group ingest python scripts/venue_ingest.py run --region goa
uv run python scripts/venue_validate.py --region goa --out ../docs/backend/venues/goa_validation.json
# One country / several (sequential) / all
uv run --group ingest python scripts/venue_ingest.py run --country IN
uv run --group ingest python scripts/venue_ingest.py run --countries GB,FR,DE
uv run --group ingest python scripts/venue_ingest.py run --all
# Reuse a file you downloaded yourself (never deleted by the importer)
uv run --group ingest python scripts/venue_ingest.py run --country IN --pbf /data/india-latest.osm.pbf
# Status and reports
uv run python scripts/venue_ingest.py status
uv run python scripts/venue_ingest.py report --out-dir ../docs/backend/venues --benchmark
```

**Production schedule** (no new infrastructure): run `scheduled` daily from cron or a systemd timer on the
worker host, at a quiet hour. It refreshes extracts whose `refresh_days` (India 7, others 14) have elapsed and
whose source sequence advanced, and every extract whose rule set version or configuration digest changed.

The API image does not contain the importer: `backend/Dockerfile` neither copies `scripts/` nor installs the
`ingest` dependency group (pyosmium). Run `scheduled` from a backend checkout on the worker host, after
`uv sync --group ingest`, not inside the API container. In the example, `/opt/rova` is that checkout:

```
# /etc/cron.d/rova-venues  (example)
30 2 * * *  rova  cd /opt/rova/backend && ROVA_VENUE_WORK_DIR=/var/lib/rova/osm uv run --group ingest python scripts/venue_ingest.py scheduled >> /var/log/rova/venues.log 2>&1
```

Temporary files: downloaded extracts and filtered files are deleted after a successful run (unless
`--keep-extract`); after a failure they are kept as checkpoints for the retry. The importer only deletes files
it created. Raw extracts are never stored long term.

Recommended PostgreSQL settings for import hosts (used for the measurements): `maintenance_work_mem = 1GB`,
`work_mem = 64MB`, `max_wal_size = 8GB`.

## Known limitations

* **Timezone loader memory.** `timezones --zip` parses the GeoJSON in one piece. The 2026f release is 173 MB of
  JSON, about 1.5 GB of Python memory while loading. Acceptable for an occasional maintenance command; a
  streaming parser would remove it.
* **Overlapping timezone polygons.** Where polygons overlap, the alphabetically first `tzid` wins
  (`staging.lookup_timezones`). The country or region fallback is not used as a tie-break.
* **`heritage=2` (v4/v5).** Audited in India, Malaysia/Singapore, Great Britain (v3), the United States and France
  (v4); the v4 effect was measured on every country's `heritage_site` venues, and the v5 curated review handled the
  known residual errors. Unreviewed plain NRHP buildings stay excluded even when some are museums; `heritage=1`
  (UNESCO) admits a few whole towns. Details: [HERITAGE2_AUDIT.md](HERITAGE2_AUDIT.md).
* **Importer not in the API image.** See [Running it](#running-it): it runs from a backend checkout on the worker
  host.
* **tz database in the image tracks the base image.** Verified (tzdb 2026f) in CI run 51778480986
  ([Timezones](#timezones), BLOCKERS B-34 closed). `python:3.12-slim` is not pinned by digest and the
  `docker-timezones` workflow has no schedule, so a stale tz database is detected only when the workflow runs.
* **Remote islands without a timezone.** 72 Australian venues on Heard Island and McDonald Islands and on Ashmore
  and Cartier Islands have `timezone = null` by design ([TIMEZONE_EXCEPTIONS.md](TIMEZONE_EXCEPTIONS.md)).
