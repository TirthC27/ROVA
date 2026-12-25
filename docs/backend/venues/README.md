# Venue catalogue: architecture and runbook

Sprint 1 (2026-12-24/25). One OpenStreetMap pipeline imports tourism-relevant venues and their boundaries for
every configured country into the existing `destinations` table, which the existing discovery API serves.

Related: [REPOSITORY_AUDIT.md](REPOSITORY_AUDIT.md) · [COVERAGE_REPORT.md](COVERAGE_REPORT.md) (generated) ·
[GOA_VALIDATION.md](GOA_VALIDATION.md) · [OSM_LICENSING.md](OSM_LICENSING.md) · [SPRINT1_REPORT.md](SPRINT1_REPORT.md)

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
  validate geometry → country / region / district / locality → deduplicate → Type B association → hash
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
| `backend/app/domains/discovery/venues/config/countries.yaml` | Extracts (Geofabrik URL, replication URL, target countries), countries (ISO code, extract, timezone, per-region timezone overrides, languages, admin levels, refresh days), validation regions (`goa`), excluded countries (`CN`) |

Both files are validated at load time: unknown categories, bad codes, an excluded country, or an extract that does
not list its country all fail loudly. **Adding a country** = one `countries` entry (plus an `extracts` entry if no
existing extract covers it). No code or schema change.

## Classification

Rules are evaluated top to bottom and the first match wins. A rule matches tags (`key: value`, `key: [a, b]`,
`key: "*"`), can have `unless`, and can require a **notability signal** (`require_any`). Initial categories:

| Group | Categories (OSM tags, abbreviated) |
|---|---|
| Natural | beach (`natural=beach`), waterfall, lake (named water + notability), viewpoint, park, garden (public only), national_park (`boundary=national_park`, `protected_area` + `protect_class=2`), nature_reserve, picnic_site, natural_attraction (hot spring, geyser, arch; dunes/rocks/gorges with notability), mountain_peak and cave (notability), bay and island (notability) |
| Attractions | tourist_attraction (`tourism=attraction`, business names excluded), landmark (lighthouse; windmill/obelisk with notability), observation_deck, monument, recreation_area |
| Heritage and culture | fort (`historic=fort`, fortress-type castles), castle/palace, museum, art_gallery, historic_site (selected `historic=*` with notability), heritage_site (`heritage=1`), archaeological_site, cultural_attraction (arts centre, planetarium) |
| Religious | religious_site with subcategory temple/church/mosque/gurdwara/synagogue/shrine/monastery (`amenity=place_of_worship` only with notability: wikidata, wikipedia, tourism, historic, heritage, pilgrimage, cathedral/basilica, **or a mapped footprint ≥ 2,000 m²**) |
| Entertainment | zoo, aquarium, theme_park, water_park |
| Shopping | shopping_mall, market (`amenity=marketplace`), shopping_district (`landuse=retail` with notability) |

**Excluded** (reason code in reports): `private_access` (access=private/no/military), `military`, `disused`,
`private_residence` (house-type buildings unless a museum/attraction), `office`, `industrial`, `restricted`
(prisons), `accommodation` (hotels, guest houses, beach resorts, camp sites), `food_and_drink`,
`commercial_shop` (any shop except malls), `business_name` (attractions named like a resort/hotel/restaurant),
`no_name`, `not_notable`. A missing English name or a missing boundary never rejects a venue.

**Sensitive venues**: `religious_site` and war memorials are stored with `crowd_contribution_eligible = false`
(185,454 religious sites and 30,507 memorials in the current import). No contribution tracking is implemented here.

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
stand in. Region/district/locality = smallest containing boundary of the configured levels (most specific first,
1 km coastal tolerance for region and district); locality falls back to the venue's own `addr:city`. Nothing is
guessed: unresolved values stay null. Imported admin areas are upserted into `places` (simplified boundaries).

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
* **Update mode** (`--update`, used by `scheduled`): compares Geofabrik's replication sequence
  (`<extract>/updates/state.txt`) with the last successful run and skips when unchanged; otherwise refreshes
  the extract. Measured on the UAE extract (sequence 3925 → 3926): 1 updated (boundary changed), 1 removed,
  2,062 unchanged in 64 s; the second call was skipped.
* **Why not minutely/daily `.osc` diffs**: applying diffs needs a persistent node-location store for the whole
  extract and re-assembly of every affected polygon and relation, i.e. a second ingestion path. Refreshing a
  whole extract costs 1.5–25 minutes per country (measured) and is safe to run every 7–14 days. Limitation:
  changes appear with that delay.
* **Restart safety**: interrupted runs are marked `failed (interrupted)` by the next run, and their staging
  tables are dropped. Downloads resume from the partial file; completed filter passes are reused as checkpoints
  (fingerprint of source file, rules and countries). Exercised for real on Canada and the US.

## API (contract 0.5.0, additive)

| Endpoint | Change |
|---|---|
| `GET /api/v1/destinations` | New `bbox=min_lon,min_lat,max_lon,max_lat` (≤ 4 deg²) map-viewport mode; works with `category`, `limit` ≤ 50 and the cursor; ordered from `lat/lon` or the box centre; `distance_m` only with `lat/lon`. Items gain `subcategory`, `boundary_type`. Point mode unchanged |
| `GET /api/v1/destinations/{id}` | Gains `venue` (subcategory, alt/localized names, region, locality, website, raw `opening_hours`, OSM refs, boundary metadata, sync timestamps). `provenance` carries OpenStreetMap attribution |
| `GET /api/v1/destinations/{id}/boundary` | **New.** GeoJSON (`detail=simplified` default, `tolerance_m` 0.5–1000, or `full`), type, confidence, source ref/url, area, flags, `updated_at`, vertex count, attribution. `geometry: null` for point-only venues |
| `/search`, `/explore`, `/explore/hidden-gems`, `/quiet-nearby`, `/crowds/*` | Unchanged; they now see the imported venues. Discovery never returns a crowd level of its own: `crowd` stays `unavailable` without evidence |

## Running it

Prerequisites: `uv sync --group ingest`; `ROVA_DATABASE_URL`; `uv run alembic upgrade head` (migration `0008`).
Disk: ≥ 1.25 × the extract size + 2 GB free in `--work-dir` (checked before downloading), plus database space
for staging (largest measured: 9.5 GB for the US, released after the run).

```bash
cd backend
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
worker host, at a quiet hour. It refreshes only extracts whose `refresh_days` (India 7, others 14) have elapsed
and whose source sequence advanced:

```
# /etc/cron.d/rova-venues  (example)
30 2 * * *  rova  cd /app && ROVA_VENUE_WORK_DIR=/var/lib/rova/osm uv run --group ingest python scripts/venue_ingest.py scheduled >> /var/log/rova/venues.log 2>&1
```

Temporary files: downloaded extracts and filtered files are deleted after a successful run (unless
`--keep-extract`); after a failure they are kept as checkpoints for the retry. The importer only deletes files
it created. Raw extracts are never stored long term.

Recommended PostgreSQL settings for import hosts (used for the measurements): `maintenance_work_mem = 1GB`,
`work_mem = 64MB`, `max_wal_size = 8GB`.
