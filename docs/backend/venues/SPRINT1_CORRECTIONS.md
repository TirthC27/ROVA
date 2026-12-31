# Sprint 1 corrections

Date: 2026-12-25. Branch: `backend/sprint1-venue-discovery`, commits `e8f7e57` (rules v2, timezones, locality,
cross-border) and `73e0a75` (review fixes, rules v3), on top of the Sprint 1 report commit `774797d`.

**Status: done for the five owner items, with open items listed at the end.** Timezones are corrected for all 14
countries. Rules v3 and the new locality logic run on India, Malaysia/Singapore and Great Britain. The other 10
extracts still carry rules v1 data until their next scheduled refresh.

Sources for every number below: `corrections_comparison.json` (old vs new, generated 10:52 UTC),
`final_verification.json`, `coverage_report.json` / `COVERAGE_REPORT.md` (regenerated 10:50 UTC),
`reproducibility_measurements.json`, `INDIA_AUDIT.md`, `README.md`, the code review `backend/var/review_e8f7e57.md`
and `git log 774797d..HEAD`. "Old" is the Sprint 1 state (`git show 774797d:docs/backend/venues/coverage_report.json`).
MB = 10^6 bytes.

The India, Malaysia/Singapore and Great Britain extracts were downloaded again for this work. The new runs read
Geofabrik data one day newer than Sprint 1 (India sequence 5006 → 5007, MY/SG 5009 → 5010, GB 1124 → 1125). Their
venue deltas therefore include one day of OSM edits as well as the rule changes.

## 1. India venue coverage audit

**Question.** Why does India have only 34,308 venues (Germany 168,958, US 352,997), and are rules excluding real
destinations? Full audit: [INDIA_AUDIT.md](INDIA_AUDIT.md), script `backend/scripts/venue_audit.py` (read-only).

**Found.**

* Most of the gap is OSM data, not rules. India has fewer named, mapped parks and attractions per area.
* Ordinary places of worship are excluded on purpose. The v1 audit counts 54,444 named places of worship without
  any notability signal. Only 64 of them carry `wikimedia_commons`, 282 a `website`, 1,433 a `name:en`.
  Religious footprints of at least 2,000 m² are admitted by area (2,826 in India).
* About 31,000 candidates have no name (30,918 in the Sprint 1 filter pass). They cannot be shown without
  inventing a name.
* Sprint 1 categories (run 13): park 12,207, religious_site 4,574, market 3,052, tourist_attraction 2,361,
  shopping_mall 2,131, monument 1,214; full list in INDIA_AUDIT.md.
* Rejection reasons over the whole extract (includes a border margin):

  | Reason | Sprint 1 (run 13, rules v1) | Now (run 87, rules v3) |
  |---|---:|---:|
  | not_notable | 126,969 | 154,908 |
  | no_name | 30,918 | 31,007 |
  | private_access | 737 | 737 |
  | industrial | 106 | 106 |
  | all other reasons | 144 | 147 |
  | **Total rejected** | **158,874** | **186,905** |

  `not_notable` grows because the new rules turn more objects into candidates (passes, valleys, memorials,
  artworks) and most of them have no notability signal.
* Spot checks: 75 well-known destinations. 67 matched with the original name matcher. Six of the eight misses were
  OSM spelling differences (for example "Amber Fort", "Great Stupa") and were already imported. Two were real
  exclusions: Rohtang Pass (`natural=saddle`, no v1 rule) and Pangong Tso (interior point in the Chinese part).
  75/75 were present after the v2 import (run 53). The spot checks were not re-run for run 87.
* Tags no v1 rule matched, with the decision taken:

  | Tag | Named objects | With wikidata/wikipedia | Decision |
  |---|---:|---:|---|
  | natural=saddle | 638 | 44 | Added (`mountain_pass`, notability required) |
  | natural=valley | 49 | 6 | Added (`valley`, notability required) |
  | natural=wetland / cape | 292 / 26 | 42 / 2 | Added (`natural_attraction`, notability required) |
  | historic=tomb | 143 | 15 | Added (`historic_site`/tomb, needs `wikipedia` or `tourism=attraction`) |
  | other historic=memorial | 552 | 22 | Added (`monument`, needs `wikipedia` or `tourism=attraction`; never plaques, stolpersteine, benches, graves) |
  | tourism=artwork statue/sculpture | 2,077 (all artworks) | 19 | Added (`landmark`, needs `wikipedia`) |
  | heritage=2 | 31 | 8 | Added (`heritage_site`, last rule, needs `wikipedia` or `tourism=attraction`, functional buildings excluded) |
  | waterway=dam, leisure=stadium, man_made=bridge | 917 / 1,077 / 435 | 146 / 114 / 29 | Not added: infrastructure and sports facilities |
  | tourism=hotel | 15,050 | 199 | Not added: accommodation stays excluded |

* Thresholds kept: religious footprint 2,000 m² (a sample between 1,000 and 2,000 m² was parish churches and
  neighbourhood temples); no area threshold for lakes (samples were irrigation tanks); `wikimedia_commons` is not
  a notability signal.

**Changed.** Rules v2, then v3 after the code review (section "Code review and fixes"). A cross-border step keeps an
area venue whose interior point lies outside every configured country when at least 25 % of its area lies in the
target country. No targets were set and no provider was added: the only source is still OpenStreetMap via Geofabrik.

**Checked outside India.** New rules apply everywhere, so each draft was run on Great Britain. The first v2 draft
added 3,046 GB venues in a dry run (1,005 of them listed buildings from `heritage=2` + wikidata). The tightened v2
added 868. The v3 import gives +792 net.

**Result (run 87, rules v3).** 34,455 active venues, +147 net.

* 148 venues were added: mountain_pass 45, wetland 41, tomb 13, statue 13, memorial 13, valley 5, heritage_site 3,
  temple 3, and 12 in other categories (capes 2, parks 2, and 8 single venues).
* 1 Sprint 1 venue (a religious site) was set inactive by run 43 (`source_removed`).
* 110 venues admitted by intermediate draft runs (47, 53, 87) were set `inactive` (`source_removed`) when the
  rules were tightened. None were deleted. India now has 137 inactive rows (26 before).
* 2 cross-border venues: Pangong Tso (`relation/952145`) and Sunderbans National Park (`relation/13617703`).

## 2. Timezone correction

**Found.** US, Canada and Australia had no timezone for any venue (494,681 venues). `countries.yaml` has no single
zone for countries with several zones, so `timezone` and `open_now` were null. Overall coverage was 58.2 %.

**Changed.**

| Item | Value |
|---|---|
| Data | timezone-boundary-builder release `2026f`, `timezones.geojson.zip`, 52,008,272 bytes, sha256 `2d160501…ac20c3`. ODbL, free, no API |
| Storage | `timezone_areas` (migration `0009`, additive): 419 zones split into 71,538 parts (`ST_Subdivide`, 255 vertices), GiST index, 143 MB. Load: 54 s |
| Lookup | Containing polygon; else the nearest polygon within 25 km; else the `countries.yaml` fallback; else null |
| DST | Not stored. `open_now` converts with Python `zoneinfo` at read time. `test_open_now_follows_daylight_saving_time` checks EST and EDT |
| Backfill | `venue_ingest.py timezones`, 117 s, no re-download. 1,184,795 by containing polygon, 5 by nearest polygon, 71 unresolved. 498,287 rows changed |
| Pipeline | Every import resolves the timezone in staging. The timezone is part of the content hash |

**Result.** 1,185,742 of 1,185,813 active venues have an IANA timezone (99.99 %, shown as 100.0 %). US venues
use 35 zones, Canada 28, Australia 15. The 71 venues without a zone are all in Australia, remote or offshore, more than
25 km from any polygon (the sample shows Heard Island and McDonald Islands and Ashmore and Cartier Islands).

The zone follows the coordinate, not the country. In the 9 single-zone countries checked:

* 1,497 venues lie just outside their country's OSM area and carry the neighbour's zone, up to 1,014.8 m away
  (DE 840, IT 453, IN 84, NL 78, GB 32, MY 9, AE 1). The OSM coordinate is mapped on or over the border, and
  country attribution allows 1 km tolerance.
* Venues inside the country area with another zone: DE 68, IT 80, IN 16, NL 5, GB 2. Some come from
  timezone-boundary-builder's boundary simplification, for example Saltoro Kangri → `Asia/Karachi` in the
  disputed Siachen area. Some are correct, for example Sint-Remigiuskerk in the Baarle enclave → `Europe/Brussels`.
* Malaysia has 922 venues in `Asia/Kuching` (Sabah and Sarawak). That is correct.

## 3. Locality for India and Malaysia

**Found.** Locality coverage was India 30.4 %, Malaysia 17.8 %, Singapore 23.5 %. India and Malaysia used only admin
level 8, and OSM has few boundaries at that level (India: 336).

**Changed.** Locality now comes from existing OSM data in three steps. Nothing is guessed. Unresolved values stay
null.

1. Admin boundaries at the configured levels, in order of preference: India `[8, 10, 9]` (was `[8]`), Malaysia
   `[7, 8]` (was `[8]`). Levels after the first are stored in `places` as kind `area`, not `city`.
2. Named OSM `place=city|town|village|municipality` polygons that contain the venue (all countries).
   `locality_ref` stays null, so `place_id` keeps pointing to an admin area. Place nodes are never used.
3. The venue's own `addr:city` tag.

Ties between equal-area polygons are broken by OSM id, so repeated runs give the same result.

**Result.**

| Country | Before | After | Venues with locality |
|---|---:|---:|---:|
| India | 30.4 % | 36.5 % | 12,585 |
| Malaysia | 17.8 % | 32.1 % | 2,771 |
| Singapore | 23.5 % | 99.9 % | 1,965 |
| Great Britain | 51.6 % | 53.3 % | 44,754 |

Run counters by step. They sum to slightly more than the active venues with a locality (India 12,790 vs 12,585;
Malaysia/Singapore 4,775 vs 4,736; Great Britain 45,081 vs 44,754). The sources do not explain the difference.

| Run | Admin boundary | Place polygon | addr:city |
|---|---:|---:|---:|
| 87 India | 8,850 | 1,022 | 2,918 |
| 88 Malaysia/Singapore | 2,099 | 2,047 | 629 |
| 89 Great Britain | 37,647 | 2,040 | 5,394 |

The remaining India gap is OSM data. The India extract has 336 level-8, 2,551 level-10 and 55,505 level-9
boundaries, 3,851 village and 95 city place polygons, and 197,222 village and 506 city place **nodes**. Most rural
venues have no containing area. Using the nearest node would be a guess, so it is not done.

## 4. Production reproducibility

**Found.** Sprint 1 measured a compressed dump (1,605 MB). A restore had not been tested, and there was no
production procedure document.

**Changed.** [PRODUCTION_REPRODUCIBILITY.md](PRODUCTION_REPRODUCIBILITY.md) documents two paths with existing tools
only (PostgreSQL client tools, the importer, cron). No new infrastructure.

* **A. Reproduce from source**: migrate, load timezones, `run --all`. New venue UUIDs. Sprint 1 cost: about 2.7 h
  processing and a 40.2 GB download; peak 12.7 GB temporary disk, 9.5 GB staging space, 2.7 GB RAM. Not re-run
  now (it needs the ~36 GB of extracts that were not downloaded again).
* **B. Restore the development catalogue**: `pg_dump -Fc --data-only` of 7 tables, `alembic upgrade head` on an
  empty target, `pg_restore --single-transaction --disable-triggers`, `VACUUM ANALYZE`, checksum comparison.
  Venue ids are preserved.

**Measured restore test (path B, 10:17 UTC).** Taken before the rules v3 re-imports (runs 87–89 started 10:32), so
the row counts differ slightly from the final state (1,186,050 destination rows then, 1,186,052 now).

| Measure | Value |
|---|---|
| Dump | 1,788,073,872 bytes in 165.5 s (`pg_dump -Fc -Z 6 --data-only`) |
| Restore | 133.7 s total: migrate 2.3 s, `pg_restore` 108.7 s, analyze 22.8 s |
| Checksums | Identical for all 7 tables, boundary bytes and boundary geometry (1,186,050 destinations, 1,197,653 OSM refs, 176,366 places, 71,538 timezone parts) |
| Size | Restored 3,019.9 MB; source 3,776.7 MB. The difference, 756.8 MB, is dead space from re-imports and the backfill plus data of tables outside the dump |
| Peak free disk | 4,808.0 MB (dump file plus restored database) |
| After restore | Alembic `0009 (head)`, `alembic check` clean; 7/7 indexes valid; API nearby, bbox, detail and boundary all HTTP 200; nearby query uses `idx_destinations_location` |

## 5. Final verification

* Tests, lint, contract and migrations: see "Tests" below. All pass apart from the 4 known failures in
  `test_reward_catalogue.py`.
* Coverage report regenerated from the database (`venue_ingest.py report --benchmark`, 33.1 s, 10:50 UTC), using
  runs IN 87, MY/SG 88, GB 89 and the Sprint 1 runs for the rest.
* Old vs new counts: section "Old vs new".
* Boundaries: 351 more mapped, 2 more associated, 616 more point-only. Boundary coverage 66.3 % → 66.2 %. Most new venues
  are OSM nodes (all categories: `mountain_pass` 0 of 75 mapped, `valley` 2 of 154).
* Timezone coverage 58.2 % → 100.0 %. Locality coverage 79.8 % → 80.3 % overall.
* Benchmark (steady state, 300 points): DB nearby 10 km median 1.56 ms, P95 10.73 ms; API `GET /destinations`
  r=25 km median 13.81 ms, P95 31.14 ms; error rate 0.
* PR #4: a description update is prepared ("Update 2026-12-25: Sprint 1 corrections").

## Code review and fixes

An independent review of `e8f7e57` (`backend/var/review_e8f7e57.md`) returned NEEDS_CHANGES with 2 blocking issues.
Fixes are in `73e0a75`, together with rules v3.

| # | Finding | Status |
|---|---|---|
| 1 | **Blocking.** The `heritage=2` rule came before the museum, memorial, park and lighthouse rules. It reclassified them and dropped the `sensitive` flag of war memorials | Fixed. Moved to the end (before `tourist_attraction`). `unless` now accepts a list (any-of). Tests `test_heritage2_keeps_specific_categories` |
| 2 | **Blocking.** The cross-border step never received the configured-country list, so US/CA border venues could flip country per run | Fixed. `configured=list(reg.countries)` is passed, and the step never takes a venue that another configured country's extract already imported. Test `test_cross_border_never_takes_a_venue_of_another_configured_country` |
| 3 | `heritage=2` admitted private and functional buildings | Fixed with exclusion lists (wayside crosses, plaques, schools, banks, stations, houses and other building types). Measured on IN, MY/SG and GB only. Test `test_heritage2_excludes_functional_buildings` |
| 4 | Nearest-timezone pre-filter of 0.3° is under 25 km above about 42° latitude | Fixed. The bound is derived from metres (25,000 m / 28,000 m per degree ≈ 0.89°). Test `test_nearest_timezone_at_high_latitude_and_backfill_keeps_values` |
| 5 | Upserts wrote the fallback or null over polygon timezones when no polygons were loaded | Fixed. An existing timezone is kept when the new value is null. Test `test_import_without_polygons_keeps_existing_timezones` |
| 6 | The timezone loader accepted empty or unknown files | Fixed. It refuses files with fewer than 300 zones or with tz ids unknown to the local tz database. Test `test_timezone_loader_refuses_bad_files` |
| 7 | Wikidata re-ingest overwrote polygon timezones | Fixed. The conflict update keeps an existing timezone |
| 8 | Overlapping timezone polygons tie-break alphabetically | Not fixed (documented) |
| 9 | Place-polygon locality had no tie-breaker for equal areas | Fixed (OSM id) |
| 10 | Locality level order and kinds (IN `[8, 10, 9]`, MY `[7, 8]`; all stored as `city`) | Order kept and documented as order of preference. Levels after the first are stored as kind `area` |
| 11 | Rule edits without a version bump were skipped in update mode | Fixed. Runs store the rules digest; `--update` and `scheduled` also re-process when it changes |
| 12 | Dead signals in the tomb and artwork rules | Fixed in v3: tombs need `wikipedia` or `tourism=attraction`, artworks need `wikipedia`. The audit still does not count artworks without `artwork_type` |
| 13 | The timezone GeoJSON is parsed in one piece | Not fixed. Docstring corrected: about 1.5 GB RAM during the occasional load |
| 14 | `locality_places` given as a scalar was split into characters | Fixed. It must be a list of strings |

Rules v3 differs from v2 only in items 1, 3 and 12. Its effect: India 34,457 (v2, run 53) → 34,455; Great Britain
83,976 (v2, run 86) → 83,903. In Great Britain, 75 `heritage_site` venues admitted by v2 were set inactive by run 89.

## Old vs new

Active venues from the `osm-destinations` source. Old = Sprint 1 report; new = database after runs 87–89.

| Country | Code | Venues | Mapped | Associated | Point-only | Boundary % | Timezone % | Locality % | Rules version |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| India | IN | 34,308 → 34,455 | 21,785 → 21,846 | 110 | 12,413 → 12,499 | 63.8 → 63.7 | 100.0 | 30.4 → 36.5 | 1 → 3 |
| United States | US | 352,997 | 246,333 | 450 | 106,214 | 69.9 | 0.0 → 100.0 | 66.6 | 1 |
| United Kingdom | GB | 83,111 → 83,903 | 58,226 → 58,496 | 198 → 200 | 24,687 → 25,207 | 70.3 → 70.0 | 100.0 | 51.6 → 53.3 | 1 → 3 |
| Canada | CA | 73,336 | 58,027 | 65 | 15,244 | 79.2 | 0.0 → 100.0 | 77.2 | 1 |
| Australia | AU | 68,348 | 51,354 | 75 | 16,919 | 75.2 | 0.0 → 99.9 | 96.8 | 1 |
| United Arab Emirates | AE | 2,063 | 1,092 | 6 | 965 | 53.2 | 100.0 | 60.9 | 1 |
| Singapore | SG | 1,965 → 1,967 | 1,360 → 1,361 | 7 | 598 → 599 | 69.6 → 69.5 | 100.0 | 23.5 → 99.9 | 1 → 3 |
| Malaysia | MY | 8,599 → 8,627 | 4,731 → 4,750 | 24 | 3,844 → 3,853 | 55.3 | 100.0 | 17.8 → 32.1 | 1 → 3 |
| Philippines | PH | 12,974 | 7,058 | 22 | 5,894 | 54.6 | 100.0 | 73.1 | 1 |
| France | FR | 147,792 | 99,714 | 204 | 47,874 | 67.6 | 100.0 | 98.8 | 1 |
| Germany | DE | 168,958 | 95,586 | 900 | 72,472 | 57.1 | 100.0 | 87.3 | 1 |
| Netherlands | NL | 17,958 | 11,308 | 108 | 6,542 | 63.6 | 100.0 | 99.6 | 1 |
| Spain | ES | 98,286 | 56,133 | 220 | 41,933 | 57.3 | 100.0 | 98.9 | 1 |
| Italy | IT | 114,149 | 69,296 | 601 | 44,252 | 61.2 | 100.0 | 99.1 | 1 |
| **All** | | **1,184,844 → 1,185,813** | 782,003 → 782,354 | 2,990 → 2,992 | 399,851 → 400,467 | 66.3 → 66.2 | 58.2 → 100.0¹ | 79.8 → 80.3² | 1 (10 extracts), 3 (3 extracts) |

¹ 1,185,742 of 1,185,813 (71 Australian venues without a zone). ² The old total is derived from the per-country
percentages × venues; the Sprint 1 report stores only percentages.

Net venue change by country: GB +792 (795 added, 3 set inactive), IN +147 (148 added, 1 set inactive), MY +28
(29 added, 1 set inactive), SG +2 (2 added). The 10 countries
on rules v1 did not change in venue counts; only their timezones changed.

## Resources used

**Downloads (4.34 GB in total).** The other 10 extracts (≈ 36 GB) were not downloaded again.

| File | Bytes | Why |
|---|---:|---|
| Geofabrik India | 1,725,961,393 | India audit and re-import |
| Geofabrik Malaysia-Singapore-Brunei | 255,533,158 | Malaysia locality and re-import |
| Geofabrik Great Britain | 2,306,129,044 | Testing the rule changes outside India |
| timezone-boundary-builder 2026f | 52,008,272 | Timezone polygons |

**Final re-imports (rules v3).** From `coverage_report.json`; download time 0 in all three (files already local).

| Run | Extract | Total s | Filter pass s | Admin attribution s | Write s | Peak RSS MB | Filtered MB | Staging MB | Sprint 1 total s |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 87 | india | 375.6 | 191.9 | 96.2 | 32.3 | 2,478.6 | 50.9 | 1,618.1 | 447.7 (run 13) |
| 88 | malaysia-singapore-brunei | 84.5 | 45.0 | 5.6 | 4.6 | 2,464.6 | 17.7 | 524.8 | 88.2 (run 15) |
| 89 | united-kingdom | 504.9 | 324.0 | 28.3 | 26.0 | 2,716.8 | 89.6 | 2,155.5 | 917.4 (run 24) |

The Sprint 1 totals include downloads where one happened. All 19 timed correction runs (40–54 and 86–89, dry
runs included) took 5,213.3 s (1.45 h). Run 55 (GB) was interrupted and resumed as run 86 from its filter
checkpoint. Timezone load 54 s, backfill 117 s.

**Storage (measured, MB).**

| Object | Sprint 1 (05:50 UTC) | Now (10:50 UTC) |
|---|---:|---:|
| Database | 2,788.3 | 3,828.4 |
| `destinations` total | 2,050.3 | 2,676.2 |
| heap / TOAST / indexes | 949.1 / 770.1 / 330.8 | 1,390.2 / 819.8 / 465.8 |
| GiST location index | 84.9 | 138.2 |
| Trigram name index | 91.5 | 133.1 |
| `destination_osm_refs` | 205.0 | 253.7 |
| `places` | 510.1 | 725.9 |
| `timezone_areas` | — | 143 |
| Bytes per venue (incl. indexes and refs) | 1,903 | 2,470 |

Venue rows grew by only 1,181 (1,184,871 → 1,186,052, all statuses). Most of the growth in `destinations` is dead
space from rewriting rows: the backfill changed 498,287 rows and three extracts (four countries) were re-imported
several times. The restore test gives an upper bound: the restored database was 756.8 MB smaller than its source
(dead space plus data of tables outside the dump). The 2,470 bytes per
venue include this dead space; a compacted figure was not measured. The `places` growth is not broken down in the
sources.

No cloud resources were provisioned or paid for. Everything ran in the existing sandbox.

## Tests

From `final_verification.json` (full suite against real PostGIS, from `backend/`).

| Check | Result |
|---|---|
| `pytest -q` | **221 passed, 4 failed, 2 deselected**, 182.8 s. The 4 failures are the known pre-existing ones in `tests/test_reward_catalogue.py` (catalogue returns no items). Deselected: `live` and `perf` markers |
| Venue tests | 114, all passing: `test_venue_api.py` 19, `test_venue_classification.py` 50, `test_venue_corrections.py` 35 (new), `test_venue_pipeline.py` 10. Sprint 1 had 79 |
| Lint | `ruff check app tests scripts migrations`: all checks passed |
| Contract | `export_openapi.py --check`: up to date, version 0.5.0, sha256 `abafb1a8cdd9369d62a58812b0756e8601720804eb96fb5b8f8fc60c36fac6d7`. `gen_api_docs.py --check`: up to date |
| Migrations | `0009` → downgrade `0007` → upgrade `0009`; `alembic check`: no new operations (3 informational warnings about trigram expression indexes) |
| Report | `venue_ingest.py report --benchmark`: exit 0, 33.1 s |

The API contract did not change. `timezone` and `locality` are existing fields. Migration `0009`
(`timezone_areas`) is additive.

## Limitations and open items

* **10 extracts still on rules v1** (US, CA, AU, GCC, PH, FR, DE, NL, ES, IT). `scheduled` treats them as due
  because the rules version changed, so the next scheduled run (or `run --all` with local extracts) re-processes
  them. This was not done now to avoid downloading ~36 GB again, as the owner asked. The effect on those countries
  is not measured. Great Britain is the measured example: +792 net (83,111 → 83,903).
* `heritage=2` may still admit some functional buildings in countries that have not run v3 yet. The exclusion
  lists were checked on IN, MY/SG and GB only.
* About 1,500 border venues carry the neighbour's timezone because their OSM coordinate lies up to ~1 km across
  the border. A few inside-border cases come from timezone-boundary-builder's boundary simplification. Not fixed.
* Overlapping timezone polygons tie-break alphabetically. Not fixed.
* The timezone GeoJSON is parsed in one piece, about 1.5 GB RAM during the occasional load. Not fixed.
* 71 remote or offshore Australian venues have no timezone.
* The tz database inside the API Docker image is not verified (Docker is not available here). Check with
  `python -c "import zoneinfo; zoneinfo.ZoneInfo('America/New_York')"` in the image; add the `tzdata` package if
  it fails.
* India locality stays at 36.5 % because most rural venues have no containing OSM area.
* India's national boundary relation cannot be assembled from the Geofabrik extract (1 of 1,531 member ways
  missing). State boundaries stand in for it.
* The restore test ran before the v3 re-imports. Path A (full re-import) was not re-measured.
* B-31 (Kiro Local acknowledgement and OSM attribution, ODbL share-alike) and B-32 (host for scheduled refreshes)
  are still open.

## Files

| File | Change |
|---|---|
| `backend/app/domains/discovery/venues/config/venue_rules.yaml` | Rules v3 |
| `backend/app/domains/discovery/venues/config/countries.yaml` | Locality levels IN `[8, 10, 9]`, MY `[7, 8]`; `locality_places`; timezone as fallback |
| `backend/app/domains/discovery/venues/config.py`, `classify.py` | `unless` as a list (any-of), `locality_places` validation, rules digest |
| `backend/app/domains/discovery/venues/extract.py`, `staging.py` | Place polygons, cross-border step and guard, timezone lookup, tie-breakers |
| `backend/app/domains/discovery/venues/timezones.py` | Timezone loader (with file checks) and backfill |
| `backend/app/domains/discovery/venues/upsert.py`, `ingestion.py` | Keep existing timezones |
| `backend/app/domains/discovery/venues/pipeline.py`, `scripts/venue_ingest.py` | `configured` list, rules digest, `timezones` command, scheduled re-run on rule changes |
| `backend/app/domains/discovery/venues/report.py` | Timezone, locality and rules-version columns |
| `backend/app/domains/discovery/models.py`, `backend/app/models.py`, `backend/migrations/versions/20261225_0009_timezone_areas.py` | `timezone_areas` table |
| `backend/scripts/venue_audit.py` | Read-only coverage audit |
| `backend/tests/test_venue_corrections.py`, `test_venue_pipeline.py` | 35 new tests and pipeline test updates |
| `docs/backend/venues/INDIA_AUDIT.md`, `india_audit.json` | India audit |
| `docs/backend/venues/PRODUCTION_REPRODUCIBILITY.md`, `reproducibility_measurements.json` | Reproduce/restore procedure and measured restore test |
| `docs/backend/venues/COVERAGE_REPORT.md`, `coverage_report.json` | Regenerated report |
| `docs/backend/venues/corrections_comparison.json`, `final_verification.json` | Old vs new comparison and final checks |
| `docs/backend/venues/README.md`, `OSM_LICENSING.md`, `docs/ARCHITECTURE_DECISIONS.md`, `docs/backend/DATABASE_SCHEMA.md`, `docs/backend/DATA_PROVIDERS.md` | Pipeline, timezone and licence documentation |
| `docs/backend/venues/SPRINT1_CORRECTIONS.md` | This report |
