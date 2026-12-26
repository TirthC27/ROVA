# Venue catalogue: putting it into a production database

How to get the venue catalogue (OSM venues, boundaries, admin areas, timezone polygons) into a new production
database. Related: [README.md](README.md) (pipeline and runbook), [OSM_LICENSING.md](OSM_LICENSING.md),
docs/backend/DATABASE_SCHEMA.md.

## Choose a path

| | A. Reproduce from source | B. Restore the development catalogue |
|---|---|---|
| What it does | Migrates an empty database and runs the importer for every country | Copies the catalogue tables from the development database with `pg_dump` / `pg_restore` |
| Venue ids | **New random UUIDs.** A re-import never reproduces the development ids | Preserved |
| OSM data version | Whatever Geofabrik publishes on the day of the run | The data of the development import |
| Use it for | A new, empty production database **before** any app data (wishlists, footprints, crowds) references venues | A new, empty production database that must carry the same ids as development |
| Cost (Sprint 1 measurements) | About 2.7 h processing plus a 40.2 GB download; peak 12.7 GB temporary disk, 9.5 GB staging database space, 2.7 GB RAM | One dump file (size in [Measured restore test](#measured-restore-test)) |

Both paths need an **empty** target database. Neither path merges into a database that already has venues or
users.

## Prerequisites (both paths)

| Item | Requirement |
|---|---|
| Database server | PostgreSQL 16 (the same major version as development) with PostGIS ≥ 3.4 and `pg_trgm` available. Migration `0001` runs `CREATE EXTENSION IF NOT EXISTS` for both; the commands below create them first as an administrator, so the migration role does not need that right |
| Client tools | `psql`, `pg_dump`, `pg_restore` of major version 16 |
| Code | A checkout of this repository at the same commit as the source database (same Alembic head, `0009` at the time of writing). Run the commands from `backend/` with `uv sync --group ingest`. The API image built from `backend/Dockerfile` contains neither `scripts/` nor the `ingest` dependency group, so it cannot run these commands |
| Connection strings | `ROVA_DATABASE_URL` (SQLAlchemy/asyncpg form, used by Alembic and the scripts), plus libpq URLs for the PostgreSQL tools: `SRC_URL` (development database), `DST_URL` (target, migration role) and `DST_SUPERUSER_URL` (target, superuser: creates the extensions and runs the path B restore) |
| Disk space | Measured 2026-12-25: 3.02 GB for the restored database (the source development database was 3.78 GB including dead space from repeated re-imports), plus about 1.8 GB for the dump file during a restore. Path A also needs the temporary space above |
| Timezone file (path A) | `timezones.geojson.zip` of timezone-boundary-builder release `2026f`, from `https://github.com/evansiroky/timezone-boundary-builder/releases/download/2026f/timezones.geojson.zip` (52,008,272 bytes) |

Example values (placeholders, not real hosts):

```bash
export ROVA_DATABASE_URL='postgresql+asyncpg://rova:***@db.example.internal:5432/rova'
export SRC_URL='postgresql://rova:***@dev-db.example.internal:5432/rova'
export DST_URL='postgresql://rova:***@db.example.internal:5432/rova'
export DST_SUPERUSER_URL='postgresql://postgres:***@db.example.internal:5432/rova'
```

## Path A: reproduce from source

Use only for a new, empty production database before any app data references venues. Every venue gets a new
UUID, so ids from development (or from an earlier production import) do not carry over.

```bash
# 1. Empty database owned by the application role, with the extensions (run as an administrator)
createdb -h db.example.internal -U postgres -O rova rova
psql "$DST_SUPERUSER_URL" -c "CREATE EXTENSION IF NOT EXISTS postgis" -c "CREATE EXTENSION IF NOT EXISTS pg_trgm"

# 2. Schema
cd backend
uv sync --group ingest
uv run alembic upgrade head
psql "$DST_URL" -At -c "SELECT version_num FROM alembic_version"        # 0009

# 3. Timezone polygons first, so every venue gets its IANA timezone during the import
sha256sum /data/timezones.geojson.zip
# expected: 2d160501c844d382233f30b0cd0db2533fe17f93a118a3d38959fe73e3ac20c3
uv run python scripts/venue_ingest.py timezones --zip /data/timezones.geojson.zip --release 2026f
# prints: 419 zones, 71538 indexed parts, release 2026f

# 4. All configured countries, one extract at a time
export ROVA_VENUE_WORK_DIR=/var/lib/rova/osm      # needs the temporary disk space listed above
uv run --group ingest python scripts/venue_ingest.py run --all

# 5. Check the runs
uv run python scripts/venue_ingest.py status
```

`run --all` continues with the next extract when one fails and exits with code 1 at the end. Re-run a failed
country with `run --country <ISO>`; completed downloads and filter passes are reused as checkpoints (README,
"Restart safety"). Afterwards, enable the `scheduled` job (README, "Production schedule").

Path A recreates only what the OSM pipeline imports. Destinations from other sources in the development database
(for example Wikidata items and their photos), if any, are not recreated.

## Path B: restore the development catalogue

The dump holds the data of these tables only:

| Table | Content |
|---|---|
| `data_sources` | Provenance and licence rows that the other tables reference by id |
| `places` | Imported admin areas (and any other places) |
| `destinations` | Venues and other destinations, with boundaries |
| `destination_osm_refs` | OSM object → destination id (stable ids) |
| `destination_photos` | Licensed photos of destinations |
| `venue_ingestion_runs` | Run history; scheduled refreshes continue from it |
| `timezone_areas` | Timezone polygons (release `2026f`) |

The schema comes from Alembic on the target, not from the dump.

### Conditions

* **The target tables must be empty**, `data_sources` in particular (a fresh database). Destination rows reference
  `data_sources` ids. Restoring into a database that already has `data_sources` rows would need an id remap, which
  is not supported.
* The source and target must be at the **same Alembic head**.
* `pg_restore --disable-triggers` must run as a **superuser**. The pg_restore documentation requires it, because
  the emitted `ALTER TABLE ... DISABLE TRIGGER ALL` also disables the foreign-key triggers.
* For a **live** target, the source must not contain simulated data sources. The live API refuses to start if
  `data_sources.is_simulated` is true for any row (`app/core/mode.py`).

### 1. On the development database

```bash
# No import may be running (no row with status "running"); ROVA_DATABASE_URL = development database here
cd backend && uv run python scripts/venue_ingest.py status

psql "$SRC_URL" -At -c "SELECT version_num FROM alembic_version"                    # note it, e.g. 0009
psql "$SRC_URL" -At -c "SELECT count(*) FROM data_sources WHERE is_simulated"        # must be 0 for live

# Checksums of the source (SQL in "Verification" below), kept for the comparison
psql "$SRC_URL" -qAt -f verify_catalogue.sql > source_checksums.txt

pg_dump "$SRC_URL" -Fc -Z 6 --data-only \
  -t data_sources -t destinations -t destination_osm_refs -t destination_photos \
  -t places -t venue_ingestion_runs -t timezone_areas \
  -f rova_catalogue.dump
sha256sum rova_catalogue.dump > rova_catalogue.dump.sha256
```

`pg_dump` reads one consistent snapshot. A run that was in progress at that moment would be restored with status
`running` and marked `failed (interrupted)` by the next run, which is why the dump is taken while no import runs.

`verify_catalogue.sql` is the query from [Verification](#verification), saved to a file next to the dump.

### 2. Prepare the target

```bash
createdb -h db.example.internal -U postgres -O rova rova
psql "$DST_SUPERUSER_URL" -c "CREATE EXTENSION IF NOT EXISTS postgis" -c "CREATE EXTENSION IF NOT EXISTS pg_trgm"
cd backend
uv run alembic upgrade head                                                        # ROVA_DATABASE_URL = target
psql "$DST_URL" -At -c "SELECT version_num FROM alembic_version"                    # must equal the source head
psql "$DST_URL" -At -c "SHOW server_version"                                        # 16.x
psql "$DST_URL" -At -c "SELECT extversion FROM pg_extension WHERE extname = 'postgis'"  # >= 3.4
psql "$DST_URL" -At -c "SELECT (SELECT count(*) FROM data_sources) + (SELECT count(*) FROM places)
  + (SELECT count(*) FROM destinations) + (SELECT count(*) FROM destination_osm_refs)
  + (SELECT count(*) FROM destination_photos) + (SELECT count(*) FROM venue_ingestion_runs)
  + (SELECT count(*) FROM timezone_areas)"                                          # must be 0
```

Migrations insert reference data (destination categories) but no rows into these seven tables.

### 3. Restore

```bash
sha256sum -c rova_catalogue.dump.sha256
pg_restore -d "$DST_SUPERUSER_URL" --data-only --single-transaction --disable-triggers rova_catalogue.dump
```

`--single-transaction` makes the restore all or nothing: after an error the target tables stay empty.

Make sure the identity counters are past the restored ids (`venue_ingestion_runs.id`, `timezone_areas.id`), so new
runs and timezone reloads do not collide with restored rows. The statements are harmless when the counters are
already correct (run with `psql "$DST_URL"`):

```sql
SELECT setval(pg_get_serial_sequence('venue_ingestion_runs', 'id'), (SELECT max(id) FROM venue_ingestion_runs));
SELECT setval(pg_get_serial_sequence('timezone_areas', 'id'), (SELECT max(id) FROM timezone_areas));
```

Then refresh planner statistics:

```bash
psql "$DST_URL" -c "VACUUM ANALYZE"
```

### 4. Verify

```bash
psql "$DST_URL" -qAt -f verify_catalogue.sql > target_checksums.txt
# sorted: the UNION ALL rows can come back in a different order on the two servers
diff <(sort source_checksums.txt) <(sort target_checksums.txt) && echo "catalogue identical"
# ROVA_DATABASE_URL = target from here on
cd backend && uv run python scripts/venue_ingest.py status          # the development run history
# Live target only: exit code 0 = no demo artefacts
uv run python scripts/verify_no_demo_data.py
```

### 5. Continue normally

Start the API and enable the `scheduled` job (README, "Production schedule"). Refreshes continue from the
restored `venue_ingestion_runs`, whose ids are preserved: an extract is refreshed when its `refresh_days` have
elapsed since the last successful run, or when the rule set version changed.

## Verification

Counts and checksums per table. Run the same file on the source and the target and compare the output. The
`SET` lines make timestamp and number formatting identical in both sessions.

```sql
-- verify_catalogue.sql
SET TimeZone = 'UTC';
SET extra_float_digits = 1;
SELECT 'data_sources', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM data_sources x
UNION ALL
SELECT 'places', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM places x
UNION ALL
SELECT 'destinations', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM destinations x
UNION ALL
SELECT 'destination_osm_refs', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.osm_type, x.osm_id))
  FROM destination_osm_refs x
UNION ALL
SELECT 'destination_photos', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM destination_photos x
UNION ALL
SELECT 'venue_ingestion_runs', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM venue_ingestion_runs x
UNION ALL
SELECT 'timezone_areas', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM timezone_areas x;
```

`md5(x::text)` hashes the whole row, so the comparison only holds when both databases have the same columns in the
same order, i.e. the same migration head.

Quick plausibility checks (also useful after path A):

```sql
SELECT status, count(*) FROM destinations GROUP BY 1 ORDER BY 1;
SELECT country_code, count(*) FROM destinations WHERE status = 'active' GROUP BY 1 ORDER BY 1;
SELECT release, count(DISTINCT tzid) AS zones, count(*) AS parts FROM timezone_areas GROUP BY 1;  -- 2026f, 419, 71538
SELECT count(*) FILTER (WHERE timezone IS NULL) AS no_timezone FROM destinations WHERE status = 'active';
```

## Rollback

The target is a new database, so rollback means dropping it, before the API or any user writes to it:

```bash
dropdb -h db.example.internal -U postgres rova
```

A failed `pg_restore` (single transaction) leaves the tables empty; fix the cause and run step 3 again. Recreate the
database with step 2 after a `dropdb`.

## What not to do

* Do not restore over a live database with users. Wishlists, footprints and crowd rows reference destination ids
  and cascade on delete.
* Do not mix dumps and databases from different migration heads.
* Do not restore into a database that already has `data_sources` rows (no id remap).
* Do not use path A on a database whose app data already references venues: the re-import creates new ids.
* Do not restore a development dump with simulated data sources into a live database.
* Do not run imports on the source or the target while dumping or restoring.

## Measured restore test

### Final catalogue (Sprint 1 closure), 2026-12-25 16:06 UTC

Path B repeated on the final data: development database `rova` (14 countries, rules v3, latest run id 134)
restored into a new database `rova_restore` on the same server, then `rova_restore` was dropped and the dump
deleted. Raw values: `reproducibility_measurements.json`, key `final_catalogue_run`.

**Before the dump**: `venue_ingest.py status` showed no running import (0 rows with status `running`), Alembic head
`0009`, 0 simulated data sources, role `rova` is a superuser (needed for `--disable-triggers`).

**Dump**

| Measure | Value |
|---|---|
| Command | `pg_dump -Fc -Z 6 --data-only` of the 7 tables listed in path B |
| Size | 1,796,676,157 bytes |
| Time | 169.2 s, after a `VACUUM ANALYZE destinations` of 5.0 s |
| sha256 | `270c56dea0d08e53ccc3d52803ca328f5a217dab3a1a28203a5dbd2a864ed190` (checked with `sha256sum -c` before the restore) |

**Restore**

| Step | Seconds |
|---|---:|
| Create database + `postgis`, `pg_trgm` extensions | 0.6 |
| Migrate (`alembic upgrade head`; target rows in the 7 tables before the restore: 0) | 2.1 |
| `pg_restore --data-only --single-transaction --disable-triggers` | 108.5 |
| `setval` of `venue_ingestion_runs` (→ 134) and `timezone_areas` (→ 71,538) | 0.02 |
| `VACUUM ANALYZE` | 21.8 |
| **Total** | **138.7** |

**Checksums** (source = restored for every line)

| Check | Rows | Source = restored |
|---|---:|---|
| `destinations` (id, content_hash, status, timezone, boundary_type) | 1,199,680 | yes |
| `destination_osm_refs` (osm_type, osm_id, destination_id) | 1,211,545 | yes |
| `places` (id, source_ref) | 176,366 | yes |
| `timezone_areas` (tzid by id) | 71,538 | yes |
| `data_sources` (key, id) | 2 | yes |
| `venue_ingestion_runs` (id, status) | 72 | yes |
| `destination_photos` (id) | 0 | yes |
| Destination boundary bytes (`sum(pg_column_size(boundary))`) | 788,334 rows, 1,165,023,647 bytes | yes |
| Destination boundary geometry (md5 over `ST_AsBinary`, by id) | 788,334 | yes |
| Destination location geometry (md5 over `ST_AsBinary`, by id) | 1,199,680 | yes |
| Place boundary geometry (md5 over `ST_AsBinary`, by id) | 176,366 | yes |
| Timezone polygon geometry (md5 over `ST_AsBinary`, by id) | 71,538 | yes |
| Whole-row `verify_catalogue.sql` ([Verification](#verification)), all 7 tables | as above | yes |

Column checksums took 48.4 s on the source and 24.5 s on the restored database; `verify_catalogue.sql` 23.5 s and
25.9 s. The `UNION ALL` output of `verify_catalogue.sql` came back in a different row order on the two databases
(identical lines, `data_sources` first on one side), so compare the sorted outputs, as step 4 now does.

**Size and disk**

| Measure | Bytes |
|---|---:|
| Restored database | 3,056,431,587 |
| Source database | 4,790,514,147 |
| Source minus restored | 1,734,082,560 |
| Peak free disk needed (dump file + restored database) | 4,853,107,744 |

The source database grew by 1,013,792,768 bytes since the first test (re-imports and refreshes, runs 87–134); the
restored copy holds the same catalogue in 3.06 GB.

**Checks after the restore**

| Check | Result |
|---|---|
| `alembic current` | `0009 (head)` |
| `alembic check` | No new upgrade operations (exit 0); the same 3 `gin_trgm_ops` expression-index warnings as before |
| `destinations` indexes | 7 of 7 valid |
| Status counts | 1,199,403 active, 277 inactive |
| Timezones | release `2026f`, 419 zones, 71,538 parts; 72 active venues without timezone (the documented exceptions, `TIMEZONE_EXCEPTIONS.md`) |
| `GET /api/v1/destinations?lat=15.5&lon=73.8&radius_m=10000` | 200, 91.8 ms, 20 items |
| `GET /api/v1/destinations?bbox=73.7,15.4,73.9,15.6` | 200, 15.8 ms, 20 items |
| `GET /api/v1/destinations/{id}` ("Quegdevelim Beach", `boundary_type` mapped) | 200, 38.6 ms; `attributions` = one entry: OpenStreetMap, ODbL 1.0, `© OpenStreetMap contributors`, attribution URL `https://www.openstreetmap.org/copyright`, ODbL licence notice, `database_url` null (`ROVA_OPEN_DATA_URL` unset, B-31) |
| `GET /api/v1/destinations/{id}/boundary` (same venue) | 200, 19.8 ms, `Polygon` geometry |
| Index use, nearby 10 km in Goa (`EXPLAIN ANALYZE`) | `Limit → Sort (top-N heapsort) → Index Scan using idx_destinations_location`; 155 rows from the index, 42 removed by the filter; execution 56.7 ms, planning 13.0 ms |

API requests ran in-process (`httpx.ASGITransport` with the app lifespan) against `rova_restore`. Environment as
below.

### Earlier run (history), 2026-12-25 10:17 UTC

Path B, run on 2026-12-25 at 10:17 UTC against the development database `rova`, restored into a new database
`rova_restore` on the same server. Raw values: `reproducibility_measurements.json`.

The test ran **before** the rules v3 re-imports of India, Malaysia/Singapore and Great Britain (runs 87–89, from
10:32 UTC). Its row counts therefore differ slightly from the final catalogue (1,186,050 destination rows then,
1,186,052 now).

**Dump**

| Measure | Value |
|---|---|
| Command | `pg_dump -Fc -Z 6 --data-only` (custom format, compression level 6) of the 7 tables listed in path B |
| Size | 1,788,073,872 bytes |
| Time | 165.5 s, after a `VACUUM ANALYZE destinations` of 1.2 s |
| sha256 | `10a97fef4e8a3b8444320acf8d161d9570d03ea737a9e23d0cdc0a6b8010bfe4` |

A first dump of identical size was discarded because its timer failed. Its sha256 differs because the archive
header contains the dump timestamp.

**Restore** (one run of: create database, `alembic upgrade head`, `pg_restore --data-only --single-transaction
--disable-triggers`, `VACUUM ANALYZE`)

| Step | Seconds |
|---|---:|
| Migrate (`alembic upgrade head`) | 2.3 |
| `pg_restore` | 108.7 |
| `VACUUM ANALYZE` | 22.8 |
| **Total** | **133.7** |

The `setval` statements of step 3 were not part of the measured steps.

**Checksums** (row count and md5 per table, source vs restored)

| Table | Rows | Source = restored |
|---|---:|---|
| `destinations` | 1,186,050 | yes |
| `destination_osm_refs` | 1,197,653 | yes |
| `places` | 176,366 | yes |
| `timezone_areas` | 71,538 | yes |
| `data_sources` | 2 | yes |
| `venue_ingestion_runs` | 56 | yes |
| `destination_photos` | 0 | yes |
| Boundary bytes (`sum(pg_column_size(boundary))`) | 785,506 rows, 1,153,506,672 bytes | yes |
| Boundary geometry (md5 over `ST_AsBinary`) | 785,506 | yes |

The test used column checksums rather than the whole-row `verify_catalogue.sql` above: `destinations` (id,
content_hash, status, timezone, boundary_type), `destination_osm_refs` (osm_type, osm_id, destination_id),
`places` (id, source_ref), `timezone_areas` (tzid by id), `data_sources` (key, id), `venue_ingestion_runs` (id,
status), `destination_photos` (id), plus the two boundary checks. The checksum query took 44.6 s on the source and
25.7 s on the restored database.

**Size and disk**

| Measure | Bytes |
|---|---:|
| Restored database | 3,019,919,843 |
| Source database | 3,776,721,379 |
| Source minus restored | 756,801,536 |
| Peak free disk needed (dump file + restored database) | 4,807,993,715 |

The source is larger because of dead space from repeated re-imports and the timezone backfill, plus data in
tables outside the dump. A restore compacts the catalogue. The peak excludes WAL written during the restore
(checkpointed, not retained).

**Checks after the restore**

| Check | Result |
|---|---|
| `alembic current` | `0009 (head)` |
| `alembic check` | No new upgrade operations (exit 0); 3 warnings that the `gin_trgm_ops` expression indexes `ix_destinations_name_trgm`, `ix_map_regions_name_trgm`, `ix_places_name_trgm` cannot be compared |
| `destinations` indexes | 7 of 7 valid |
| `GET /api/v1/destinations?lat=15.5&lon=73.8&radius_m=10000` | 200, 92.4 ms, 20 items |
| `GET /api/v1/destinations?bbox=73.7,15.4,73.9,15.6` | 200, 15.1 ms, 20 items |
| `GET /api/v1/destinations/{id}` (first nearby item, "Quegdevelim Beach") | 200, 34.1 ms |
| `GET /api/v1/destinations/{id}/boundary` (same venue; `boundary_type` mapped, confidence high, checked in the database afterwards) | 200, 28.1 ms |
| Index use, nearby 10 km in Goa (`EXPLAIN ANALYZE`) | `Limit → Sort (top-N heapsort) → Index Scan using idx_destinations_location`; 155 rows from the index, 42 removed by the filter; execution 77.1 ms, planning 10.4 ms |

The API requests ran in-process (`httpx.ASGITransport` with the app lifespan) against `rova_restore`; startup
stamped the restored database as live. Items are page lengths (default page size 20).

**Environment**: Kiro Cloud sandbox, 8 CPUs, 33,093,271,552 bytes RAM, local loop-device disk, PostgreSQL 16.10
(conda-forge build), PostGIS 3.4.3 (GEOS 3.12.2, PROJ 9.5.1). Not a production server; times on production
hardware will differ.

## Kiro Cloud sandbox restore (Sprint 2)

The Sprint 1 dump was not kept, so on 2026-12-25/26 the development catalogue was rebuilt with path A in a new
Kiro Cloud sandbox, then dumped and restored with path B. No Docker; PostgreSQL comes from conda-forge.

**Install** (once, under `/projects/sandbox/.runtime`; root's `~/.local` is read-only there):

```bash
cd /projects/sandbox/.runtime
curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xvj bin/micromamba
./bin/micromamba create -y -q -p /projects/sandbox/.runtime/pg -c conda-forge postgresql=16 postgis=3.4
# -> postgresql 16.10, postgis 3.4.3. The cluster (pgdata, user rova, trust auth, 127.0.0.1, port 55432) is owned
#    by uid 65534 because PostgreSQL refuses to run as root.
export UV_PYTHON_INSTALL_DIR=/projects/sandbox/.runtime/uv-python UV_CACHE_DIR=/projects/sandbox/.runtime/uv-cache
cd /projects/sandbox/ROVA/backend && uv sync --group ingest
```

**`scripts/with_local_pg.sh`** starts the server, runs one command and stops it, because background processes do
not survive a tool call. It switches to uid 65534 with `setpriv`; where the sandbox denies setgroups/setresgid it
falls back to changing only the uid. `ROVA_PGDATA` and `ROVA_PG_PORT` select a separate data directory and port,
so concurrent agents each run their own cluster. Import settings were set with `ALTER SYSTEM`
(`maintenance_work_mem = 1GB`, `work_mem = 64MB`, `max_wal_size = 8GB`; `shared_buffers = 1GB`).

**Source data.** All 13 Geofabrik extracts were byte-identical to the Sprint 1 files (OSM timestamp
2026-12-24 21:21:14 UTC), and every run recorded rules version 5 (digest `1b98e37ef4f3`). The result therefore
equals the Sprint 1 coverage report per country: 1,199,216 active venues, 0 inactive (fresh database),
1,211,072 OSM refs, 176,142 places, 72 active venues without timezone (the documented exceptions).

**Measured times** (8 vCPU sandbox; downloads overlapped the imports up to Great Britain)

| Step | Result |
|---|---|
| Download, 13 extracts with `curl -C -` plus the Geofabrik `.md5` check | 40.2 GB in 2,470 s (16.3 MB/s average, 9–29 MB/s per file; the US alone 896 s) |
| Timezone polygons `2026f` | 55 s (419 zones, 71,538 parts) |
| Imports (`run --extract <key> --pbf <file>`), run elapsed in s, Sprint 1 in brackets | MY+SG 85 (85), AE 51 (103), PH 106 (143), NL 217 (351), IN 404 (376), AU 855 (424), ES 607 (432), IT 927 (510), GB 518 (505), DE 297 (1,124), FR 1,028 (525), CA 1,207 (1,558), US 1,138 (1,299) |
| Successful runs total | 7,436 s; plus 3 runs killed by the 30-minute tool limit (DE runs 10 and 11, US run 15), whose filter checkpoints the retries reused (DE pass A about 600 s, US 1,646 s) |
| Dump (`pg_dump -Fc -Z 6 --data-only`, 7 tables) | 176.5 s, 1,764,804,800 bytes, sha256 `85c30d63fc24920438aa5142bf1e7f69686a73f0e14c03fef072865b9493ed21` |
| Restore into scratch `rova_restore`: create + extensions, migrate, `pg_restore`, `setval`, `VACUUM ANALYZE` | 0.5 + 1.9 + 107.7 + 0.2 + 28.5 = 138.8 s; sorted `verify_catalogue.sql` output identical to the source; 3,032,691,171 bytes. Scratch database dropped afterwards |

**Slow admin attribution (not fixed).** `assign_admin` took 551 s (AU), 301 s (ES), 540 s (IT) and 1,654 s (DE,
killed) against 20–46 s in Sprint 1. Cause: the staging table `adm` is never analyzed after `assign_admin` sets
`adm.country`. When autovacuum has already analyzed `adm` with `country` all NULL, the planner estimates 1 row
(actual 8,331 in Spain) and seq-scans `admp` once per admin area (59 million rows removed by the join filter,
45 s per statement). A Spain dry run in a scratch database took 284 s with autovacuum on and 42 s with
`autovacuum = off`, so DE, FR, CA and US were imported with autovacuum off; it was turned back on and the database
vacuumed afterwards. Plans change only the speed, not the rows. Proposed fix, not applied in this task:
`ANALYZE` the `adm` table right after the country update in `staging.assign_admin`.

**Venue ids.** The rebuilt catalogue has new random UUIDs. They differ from the Sprint 1 database and from any
earlier export, and the same will happen on every re-import into an empty database. Ids stay stable only by
restoring a dump, so production must be loaded with path B from one chosen dump, not re-imported.

**Backup location** (decided later the same day: private `TirthC27/ROVA-DEV-DATA`; this dump was lost before upload
and replaced by the rebuild below). The dump was stored only on the sandbox disk
(`/projects/sandbox/.runtime/backup/`, outside the git repository) and was lost with the sandbox. The repository is
private, but uploading a database dump anywhere needs founder approval; never upload it to a public location.

**Head mismatch during the test.** The restore target migrated to `0011` (an uncommitted BestTime migration in the
working tree), the source was at `0010`. `0011` does not change the 7 catalogue tables, so the checksums matched;
production must still dump and restore at the same head.

## Kiro Cloud sandbox rebuild and publication (2026-12-26, canonical baseline)

The dump above (`85c30d63…`) was lost with its sandbox before upload. With founder approval, the catalogue was
rebuilt with path A in a new sandbox, dumped with path B, uploaded to the private `TirthC27/ROVA-DEV-DATA`,
downloaded again, checksum-verified, restore-tested from the downloaded copy and published, all in one session.
Raw values: `catalogue_baseline/rebuild_2026-12-26.json`. Baseline record: `docs/backend/DATABASE_RESTORE.md` § 1.

**Setup differences from the install above** (fresh sandbox, PostgreSQL run as uid 65534):

* micromamba needs a writable `HOME` (`HOME=/projects/sandbox/.runtime/home`), because `/root/.conda` is read-only.
* `initdb -D /projects/sandbox/.runtime/pgdata -U rova --auth=trust` as uid 65534, with `listen_addresses =
  '127.0.0.1'`, `port = 55432` and the import settings above in `postgresql.conf`.
* `unix_socket_directories = ''`: the sandbox `/tmp` is not writable for uid 65534, so the server could not
  create its socket lock file. All tools connect over TCP (`-h 127.0.0.1`).
* `/projects/sandbox/.runtime/pg.log` must exist and be owned by uid 65534 before `with_local_pg.sh` starts
  the server.
* Each tool call runs in a fresh process namespace, so nothing survives it in the background. Imports therefore
  ran in a resumable loop with a time budget per call: one extract after another, each marked done on exit 0.

**Source.** No local extracts existed in the sandbox, so none could be reused. All 13 Geofabrik extracts (14
countries) were downloaded, 40,223,141,578 bytes, 5 in parallel with `curl -C -`, and every one passed its
Geofabrik `.md5` check. The download took about 15 minutes (08:56–09:11 UTC). OSM timestamp 2026-12-25
21:21:35 UTC, one day newer than the lost dump. Timezone zip `2026f`: sha256 as documented, 419 zones and
71,538 parts in 57 s. All runs used rules v5 (`1b98e37ef4f3`, the current `venue_rules.yaml`).

**Imports.** Autovacuum was off during the imports (see "Slow admin attribution" above), then turned back on,
followed by `VACUUM ANALYZE` (32 s). Run elapsed in seconds:

| MY+SG | AE | PH | NL | IN | AU | ES | IT | GB | DE | FR | CA | US |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 84 | 51 | 105 | 221 | 382 | 333 | 341 | 169¹ | 503 | 309¹ | 1,017 | 1,195 | 1,109¹ |

¹ Retry after a run stopped by the tool-call window, reusing the completed filter checkpoints (IT run 8, DE run
11, US run 17). US run 16 and Canada run 14 were stopped before their first checkpoint. With autovacuum off,
`assign_admin` took AU 22 s, ES 41 s, IT 28 s and DE 55 s, against 551 s, 301 s, 540 s and 1,654 s (killed) in the
earlier rebuild.

**Result.** 1,199,311 active venues, 0 inactive; 176,141 places; 1,211,168 OSM refs; boundaries 65.7 %
(785,062 mapped, 3,001 associated, 411,248 point-only); 72 active venues without timezone. Integrity checks all
zero: invalid geometries, mapped points outside their boundary, orphan or duplicate refs, unknown or simulated
sources, running runs, invalid indexes.

**Dump, upload, restore**

| Step | Result |
|---|---|
| `verify_catalogue.sql` on the source | 24 s → `catalogue_baseline/source_checksums.txt` |
| Dump (`pg_dump -Fc -Z 6 --data-only`, 7 tables) | 170 s, 1,763,946,338 bytes, sha256 `6b9c2fa9b5979ae6e71f3c841dd10c9c626c75f57c63718f9ad74b7a1af79db5` |
| Content audit (decoded SQL, 4.33 GB) | No user, BestTime or secret data (`DATABASE_RESTORE.md` § 1) |
| Upload + re-download (`publish_catalogue_baseline.sh … upload`) | 130 s; downloaded sha256 = local = GitHub digest |
| Restore of the downloaded copy into scratch `rova_restore_test` (`restore_catalogue.sh`) | 176 s; sorted `verify_catalogue.sql` output identical; 3,033,543,139 bytes; 7 of 7 indexes valid; scratch database dropped |
| API on the restored copy (in-process) | nearby 10 km Goa 200 in 104.8 ms, bbox 200 in 15.2 ms, detail 200 in 38.1 ms, boundary 200 in 22.7 ms |
| Publish (`publish_catalogue_baseline.sh … publish`) | Release `catalogue-2026-12-26` published 12:10:01 UTC, repository still private |

Ids: as always after path A, every venue has a new UUID. The reference check before adoption is in
`DATABASE_RESTORE.md` § 1.
