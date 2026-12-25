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
| Disk space | Database: 2.66 GB (Sprint 1 development database) plus 143 MB for `timezone_areas`. Path A also needs the temporary space above; path B needs room for the dump file |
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
diff source_checksums.txt target_checksums.txt && echo "catalogue identical"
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

MEASUREMENTS: to be filled from reproducibility_measurements.json
