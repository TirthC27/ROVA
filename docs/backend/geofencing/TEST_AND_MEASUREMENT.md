# Sprint 3 tests, fixtures and measurements

> **Status.** Fixtures, the measurement harness, backend and Android tests, and the sandbox measurements are complete
> for the implementation on `backend/sprint3-geofencing-heartbeat` (head `da820b9`); §4 was re-measured at the technical closure, whose test results are in SPRINT3_REPORT.md. The measurements ran on the
> sandbox, not on production hardware, and no physical device was used. Every number below is labelled **measured**,
> **simulated** or **projected**. The summary is in [SPRINT3_REPORT.md](SPRINT3_REPORT.md).

## 1. Fixtures (SPEC_V2 §24)

Location: `backend/tests/fixtures/geofencing/`. Android copies: `android/core/location/src/test/resources/geofencing/`.
Format and loading rules: `backend/tests/fixtures/geofencing/README.md`.

| File | Cases | Spec section |
|---|---:|---|
| `venue_geometry.json` | 15 | §24 Venue geometry tests: inside mapped venue, outside, hotel adjacent to beach, passing vehicle, nearby road, boundary edge, polygon hole, multipolygon, overlapping venues (specific and ambiguous), poor GPS accuracy, stale fix, point-only, ineligible accommodation, associated boundary disabled |
| `presence_heartbeat.json` | 21 | §24 Heartbeat tests: initial presence, successful 30-minute confirmation, record updates, leaving early, several hours, duplicate retry, too soon, delayed job, expired record, network outage (two variants), permission withdrawal, consent withdrawal, process restart, stale GPS, outdated boundary, superseded delayed event, future timestamp, ineligible venue, two devices on one account |
| `regional_switching.json` | 10 | §24 Regional switching tests: same city, regional exit inside cache, Mumbai to Goa without opening ROVA, cache available, download required, no network, repeated exit callbacks, late callback, rapid travel through several regions, withdrawal at exit |
| `workload.json` | 5 variants | §23 workload: baseline (6 visits, 2 h, 4 submissions per user per month), high travel, concentrated regional, internationally dispersed, frequent intercity |

### Validation (run before any test or measurement uses the fixtures)

```
cd backend
python3 scripts/geofencing_measure/check_fixtures.py --mirror ../android/core/location/src/test/resources/geofencing
```

Result at integration and verification (head `30a380b`): `{"checks": 920, "failures": 0}`. Stage C recorded 922 checks. No record explains the difference of two. The checker is standard library only and needs no database. It
recomputes the geometry labels and confirmations from the polygons, replays the contract 0.9.0 ingestion rules for
every timeline, recomputes the cell identifiers, checks the §23 arithmetic, rejects non-contract keys in presence
payloads, and compares the Android copies byte for byte.

### Loading

* Python: `from tests.fixtures.geofencing.loader import load` (in `backend/`), then `load("venue_geometry.json")`.
* Kotlin: read `geofencing/<name>.json` from the test classpath (`javaClass.classLoader.getResource`) in
  `:core:location` tests.

Geometry fixtures use synthetic coordinates in a local frame. The regional scenarios use catalogue cell and venue
centres from `contract.md` §2 (restored catalogue), and synthetic test positions.

## 2. Regression commands

Run from the backend or Android directory of the integration branch. Run the PostgreSQL suites one at a time, because the
PostgreSQL instance is shared.

### Backend full suite (exact command)

```
cd backend
uv sync --frozen --group ingest
scripts/with_local_pg.sh uv run pytest -q -W default
```

`pytest.ini` options in `pyproject.toml` deselect `perf` and `live` markers by default. Do not add `-m` unless a perf run
is intended.

### Sprint 1 regression (venues, discovery, ingestion)

```
cd backend
scripts/with_local_pg.sh uv run pytest -q -W default \
  tests/test_venue_classification.py tests/test_venue_pipeline.py tests/test_venue_api.py \
  tests/test_venue_corrections.py tests/test_venue_open_data.py tests/test_venue_refresh.py \
  tests/test_discovery.py tests/test_ingestion.py tests/test_osm_ingestion.py
```

The Sprint 1 closure reported 311 passed for the full backend suite at that time, in the sandbox (`docs/backend/venues/SPRINT1_CLOSURE.md`).

### Sprint 2 regression (BestTime, crowd, location authorization)

```
cd backend
scripts/with_local_pg.sh uv run pytest -q -W default \
  tests/besttime tests/test_crowds.py tests/test_location_authorization.py
```

The Sprint 2 report recorded a local run of 415 passed (`docs/backend/besttime/SPRINT2_REPORT.md`).

### Sprint 3 targeted tests

```
cd backend
scripts/with_local_pg.sh uv run pytest -q -W default \
  tests/test_geofences.py tests/test_presence.py tests/test_presence_integration.py \
  tests/test_location_authorization.py tests/test_crowds.py
```

`test_presence.py` includes the two-connection concurrency tests (`-k first`). `test_presence_integration.py` replays
the shared fixtures; the Android side replays them in `PresenceFixtureTest`. The restored-catalogue tests are opt-in
and read-only:

```
scripts/with_local_pg.sh sh -c 'ROVA_CATALOGUE_DATABASE_URL="$ROVA_DATABASE_URL" uv run pytest -q \
  tests/test_catalogue_geofences.py'
```

### Contract, lint and migration checks

```
cd backend
uv run ruff check app tests scripts migrations
uv run python scripts/export_openapi.py --check
uv run python scripts/gen_api_docs.py --check
uv run alembic upgrade head && uv run alembic downgrade base && uv run alembic upgrade head && uv run alembic check
python3 scripts/geofencing_measure/check_fixtures.py --mirror ../android/core/location/src/test/resources/geofencing
```

The migration line needs PostgreSQL and exclusive use.

### Android (run from `android/`, JDK 21, Android SDK per `docs/android/ENVIRONMENT_SETUP.md`)

```
sh ./gradlew :core:network:verifyContractPin
sh ./gradlew --continue testDebugUnitTest :app:testDemoDebugUnitTest :app:testLiveDebugUnitTest
sh ./gradlew :app:assembleDemoDebug :app:assembleLiveDebug
sh ./gradlew verifyExcludedFeatures verifyRoborazziDebug
```

The Android location tests for this sprint are `GeoPolygonTest`, `VisitDetectorTest`, `GeofenceRegistrarTest` and the
heartbeat and regional state tests.

## 3. Cost tests (SPEC_V2 §24)

The cost tests are assertions in the test files, not a separate harness:

| Requirement | Check | Where |
|---|---|---|
| No BestTime calls | No BestTime client invoked on any geofence, presence or refresh path | backend test (mock the client to raise) |
| No paid geofencing service | No external HTTP call in the device registrar path | Android host test with a fake client |
| No uncontrolled polling | Region refresh requests bounded by cooldown and cap | `regional_switching.json` expected counts |
| No unnecessary regional downloads | Cached cells not re-requested within 7 days | R04 (expected 0 requests) |
| No continuous coordinate uploads | Serialized event contains no `lat`, `lon`, accuracy metres | presence schema test, `check_fixtures.py` |
| No repeated counting | Heartbeats do not add visitors | H02, H03, H06, H21 |

## 4. `GET /geofences` benchmark (closure directive §5 and §6)

Before: code at `943e327`. After: gzip, an in-process response cache and a cheaper radius expression (below). Every
number in this section is **measured** on the sandbox. It is not production hardware.

### 4.1 Environment

* Host: 8 vCPU (Intel Xeon Platinum 8488C), 30.8 GiB RAM, Linux 6.1, shared with the load generator.
* PostgreSQL 16.10, PostGIS 3.4.3 (GEOS 3.12.2), Python 3.12.16. `shared_buffers` 128 MB, `work_mem` 4 MB,
  `effective_cache_size` 4 GB, `max_connections` 100, `max_parallel_workers_per_gather` 2, `jit` on.
* Database: restored canonical catalogue, 1,199,311 active venues, about 3.0 GB, migration `0012`. The benchmark
  only reads it. No venue IDs changed and no catalogue was rebuilt.
* API: one uvicorn worker, rate limits off, no Redis.

Indexes on `destinations`:

| Index | Size | Role |
|---|---:|---|
| `idx_destinations_location` | 81 MB | used by both queries (GiST on `location`) |
| `ix_destinations_country_status` | 10 MB | not used here |
| `ix_destinations_hidden_gem` | 0 MB | not used here |
| `ix_destinations_name_trgm` | 94 MB | not used here |
| `ix_destinations_place_id` | 15 MB | not used here |
| `pk_destinations` | 47 MB | not used here |
| `uq_destinations_source_ref` | 82 MB | not used here |

### 4.2 Reproduce

From `backend/`, with the catalogue restored (`docs/backend/DATABASE_RESTORE.md`) into the sandbox cluster:

```
uv sync --frozen
scripts/with_local_pg.sh uv run python scripts/geofencing_measure/bench_cell_query.py --out /tmp/after.json

# Before: the same script against a checkout of the previous code.
git worktree add --detach /tmp/rova-before 943e327
scripts/with_local_pg.sh uv run python scripts/geofencing_measure/bench_cell_query.py \
  --app-dir /tmp/rova-before/backend --out /tmp/before.json
git worktree remove /tmp/rova-before
```

The script imports `CELL_SQL`, the fingerprint query and the serializer from the application, so it holds no copy of
the SQL. `--modes db,http,cold` selects parts of the run. `cold` restarts the local PostgreSQL cluster and evicts its
files from the OS page cache with `posix_fadvise`.

### 4.3 Optimizations, in the directive's order

| Step | Result |
|---|---|
| 1. HTTP compression | **Applied** to this route only: gzip level 6 when `Accept-Encoding` allows it. Densest cell 1,028,403 to 253,532 bytes (75.3% less). No global middleware, so authenticated responses are unchanged |
| 2. Removing fields | **Rejected.** Every field of `GeofenceVenue` is required in contract 0.9.0 and non-nullable in the Android DTOs, so removing one breaks released parsing |
| 3. ETag and conditional requests | **Applied.** A 304 no longer builds the body. Gzipped responses carry the weak form `W/"…"` of the same validator |
| 4. Reusing cached data | **Applied.** Each API process keeps serialized cells (identity and gzip, at most 32 MiB, least recently used). Every request first reads a fingerprint of the row versions (`id` and `xmin`) of all rows in the cell envelope, plus the attribution row. A committed insert, update or delete changes it, so no time-to-live is needed and no stale body is served. Settings that shape the body are part of the key. The Android client already keeps a cell for 7 days before revalidating |
| 5. Geometry serialization | **No change.** Coordinates already have 6 decimals. Fewer decimals or a coarser tolerance could move an outline outside the stored boundary |
| 6. Query and indexes | **Applied:** the monitoring radius now measures the convex hull vertices only, with the centroid computed once. Compared over all 606,105 venues the delivery filter can select: 0 radius differences and 0 eligibility changes. **No new index:** both queries already use `idx_destinations_location` |

Cell partitioning was not considered further: compression alone passes the 60% target. No polygon, venue, cap,
policy value or boundary version changed. The identity bodies and ETags before and after are byte-identical for all
seven cells below.

### 4.4 Transferred bytes

| Cell | Id | Venues | Uncompressed bytes (before = after) | Bytes sent before | Bytes sent after (gzip) | Reduction |
|---|---|---:|---:|---:|---:|---:|
| Goa | `g1:1055:2537` | 25 | 25,988 | 25,988 | 7,292 | 71.9% |
| Mumbai | `g1:1089:2528` | 100 | 65,103 | 65,103 | 15,929 | 75.5% |
| Mumbai 2 | `g1:1091:2528` | 149 | 95,531 | 95,531 | 23,354 | 75.6% |
| Densest | `g1:1388:1823` | 933 | 1,028,403 | 1,028,403 | 253,532 | 75.3% |
| Melbourne (AU) | `g1:521:3249` | 345 | 314,078 | 314,078 | 73,855 | 76.5% |
| Berlin (DE) | `g1:1425:1934` | 227 | 254,943 | 254,943 | 65,069 | 74.5% |
| Rural France | `g1:1370:1816` | 4 | 7,260 | 7,260 | 2,360 | 67.5% |

A 304 has no body and about 341 header bytes (316 before; the difference is `Vary` and the `W/` prefix). A 200 has about 410 header bytes.

### 4.5 Latency, P50 / P95 / P99 (ms)

100 requests at 1 client, 200 at 10 and 50 clients, closed loop. "After" requests are served from a warm cache; the
cost of a cache miss is in §4.7 and §4.8. P99 of 200 requests is the third-slowest request.

200 with `Accept-Encoding: gzip` (the Android case; "before" ignored the header):

| Cell | 1 client, before | 1 client, after | 10 clients, before | 10 clients, after | 50 clients, before | 50 clients, after |
|---|---|---|---|---|---|---|
| Goa | 12.8 / 14.2 / 14.9 | 4.2 / 5.4 / 5.8 | 31.9 / 77.3 / 135 | 11.2 / 53.7 / 127 | 154 / 457 / 770 | 61.7 / 245 / 326 |
| Mumbai | 16.4 / 18.0 / 20.5 | 4.4 / 5.7 / 6.2 | 51.0 / 152 / 168 | 10.0 / 31.9 / 60.4 | 247 / 739 / 939 | 70.2 / 266 / 372 |
| Mumbai 2 | 231 / 236 / 329 | 4.8 / 6.3 / 6.7 | 476 / 698 / 763 | 10.6 / 27.9 / 38.2 | 2,198 / 4,613 / 5,541 | 70.4 / 237 / 350 |
| Densest | 400 / 513 / 526 | 14.0 / 15.4 / 15.9 | 1,515 / 1,934 / 2,166 | 24.4 / 36.5 / 42.6 | 6,498 / 13,026 / 18,103 | 214 / 554 / 622 |
| Melbourne (AU) | 69.7 / 171 / 172 | 8.7 / 10.9 / 11.3 | 324 / 468 / 601 | 15.5 / 30.4 / 40.7 | 1,631 / 3,075 / 4,533 | 131 / 456 / 536 |
| Berlin (DE) | 79.4 / 182 / 184 | 10.1 / 12.9 / 14.0 | 315 / 463 / 491 | 19.1 / 31.3 / 35.2 | 1,322 / 2,889 / 3,735 | 127 / 347 / 495 |
| Rural France | 9.0 / 10.3 / 10.7 | 4.4 / 6.3 / 6.8 | 19.4 / 26.6 / 32.2 | 10.8 / 38.1 / 54.0 | 85.8 / 332 / 422 | 80.7 / 274 / 380 |

304 (`If-None-Match`):

| Cell | 1 client, before | 1 client, after | 10 clients, before | 10 clients, after | 50 clients, before | 50 clients, after |
|---|---|---|---|---|---|---|
| Goa | 12.8 / 14.1 / 14.6 | 4.2 / 5.7 / 5.9 | 31.8 / 72.5 / 138 | 10.5 / 34.0 / 50.4 | 143 / 555 / 700 | 65.7 / 226 / 274 |
| Mumbai | 16.2 / 17.9 / 19.7 | 4.7 / 6.2 / 6.6 | 50.9 / 156 / 160 | 10.2 / 24.6 / 34.5 | 222 / 804 / 1,248 | 76.2 / 218 / 302 |
| Mumbai 2 | 232 / 235 / 237 | 5.1 / 6.8 / 7.2 | 475 / 650 / 734 | 11.5 / 35.2 / 66.7 | 2,064 / 4,951 / 6,883 | 137 / 289 / 400 |
| Densest | 398 / 505 / 516 | 13.9 / 15.4 / 15.5 | 1,481 / 1,936 / 2,121 | 24.5 / 33.6 / 40.6 | 6,034 / 11,632 / 14,980 | 142 / 470 / 574 |
| Melbourne (AU) | 68.7 / 169 / 174 | 8.1 / 10.0 / 10.5 | 316 / 457 / 481 | 16.4 / 35.5 / 124 | 1,441 / 3,262 / 4,417 | 114 / 421 / 487 |
| Berlin (DE) | 78.0 / 177 / 182 | 9.9 / 11.6 / 12.8 | 304 / 454 / 467 | 18.5 / 27.7 / 31.4 | 1,473 / 3,126 / 3,897 | 113 / 300 / 349 |
| Rural France | 9.1 / 10.3 / 11.4 | 4.0 / 5.4 / 6.7 | 20.6 / 27.4 / 30.5 | 10.2 / 33.4 / 72.4 | 124 / 350 / 366 | 73.1 / 250 / 363 |

200 with `Accept-Encoding: identity`:

| Cell | 1 client, before | 1 client, after | 10 clients, before | 10 clients, after | 50 clients, before | 50 clients, after |
|---|---|---|---|---|---|---|
| Goa | 12.3 / 13.7 / 14.4 | 2.9 / 4.5 / 5.3 | 32.2 / 82.9 / 138 | 9.9 / 42.0 / 49.1 | 151 / 588 / 656 | 62.1 / 208 / 256 |
| Mumbai | 16.6 / 17.9 / 18.2 | 4.8 / 6.2 / 6.8 | 50.5 / 154 / 171 | 11.4 / 31.0 / 39.2 | 252 / 833 / 1,022 | 80.6 / 302 / 377 |
| Mumbai 2 | 231 / 237 / 327 | 5.2 / 6.5 / 7.2 | 472 / 647 / 717 | 11.1 / 30.0 / 44.4 | 2,153 / 4,478 / 5,764 | 80.5 / 310 / 394 |
| Densest | 392 / 502 / 506 | 14.9 / 16.6 / 16.9 | 1,405 / 1,857 / 1,969 | 27.0 / 40.0 / 43.4 | 6,219 / 11,809 / 16,126 | 161 / 611 / 739 |
| Melbourne (AU) | 68.2 / 165 / 168 | 8.5 / 9.8 / 10.2 | 316 / 459 / 490 | 17.1 / 25.6 / 31.6 | 1,486 / 3,713 / 4,725 | 108 / 522 / 661 |
| Berlin (DE) | 78.6 / 179 / 183 | 10.1 / 13.1 / 13.5 | 315 / 456 / 483 | 18.8 / 30.4 / 38.1 | 1,378 / 2,790 / 4,965 | 139 / 536 / 600 |
| Rural France | 8.9 / 10.8 / 11.2 | 4.4 / 6.0 / 6.5 | 20.5 / 28.6 / 48.3 | 11.6 / 43.6 / 53.4 | 58.9 / 366 / 430 | 60.6 / 253 / 300 |

Throughput:

| Cell, 200 gzip | req/s at 10 clients before / after | req/s at 50 clients before / after |
|---|---|---|
| Goa | 257.4 / 506.9 | 247.3 / 530.8 |
| Mumbai | 151.0 / 718.0 | 157.4 / 478.2 |
| Mumbai 2 | 19.4 / 721.6 | 20.3 / 499.0 |
| Densest | 6.6 / 385.3 | 7.1 / 185.5 |
| Melbourne (AU) | 28.0 / 557.6 | 29.3 / 265.6 |
| Berlin (DE) | 30.2 / 483.7 | 31.4 / 281.2 |
| Rural France | 485.1 / 652.9 | 362.7 / 413.0 |

### 4.6 CPU per request (ms, API process + PostgreSQL), 1 client

| Cell | 200 gzip, before | 200 gzip, after | 200 identity, after | 304, before | 304, after |
|---|---|---|---|---|---|
| Goa | 3.5 + 8.0 | 1.4 + 1.7 | 1.1 + 0.8 | 3.6 + 7.6 | 1.3 + 1.5 |
| Mumbai | 5.8 + 9.9 | 1.4 + 1.7 | 1.5 + 2.0 | 5.8 + 10.3 | 1.4 + 1.9 |
| Mumbai 2 | 10.0 + 222.5 | 1.3 + 2.3 | 1.5 + 2.2 | 7.9 + 224.1 | 1.5 + 2.0 |
| Densest | 89.2 + 350.7 | 2.3 + 10.0 | 2.3 + 10.2 | 88.0 + 350.8 | 2.2 + 9.9 |
| Melbourne (AU) | 29.3 + 55.3 | 2.1 + 5.4 | 1.9 + 4.6 | 27.7 + 55.1 | 1.8 + 5.3 |
| Berlin (DE) | 23.2 + 66.7 | 2.2 + 6.7 | 2.1 + 7.1 | 22.9 + 66.1 | 2.1 + 6.7 |
| Rural France | 2.7 + 4.5 | 1.5 + 1.5 | 1.5 + 1.6 | 2.6 + 4.1 | 1.5 + 1.3 |

Values come from `/proc` CPU ticks over 100 requests, so treat differences below about 1 ms as noise.

### 4.7 Database and serialization, warm PostgreSQL cache

| Cell | `CELL_SQL` P50 before (ms) | `CELL_SQL` P50 after (ms) | Fingerprint P50 (ms) | Build response before / after (ms) | gzip level 6 (ms) |
|---|---:|---:|---:|---|---:|
| Goa | 7.3 | 5.6 | 1.7 | 9.1 / 6.8 | 0.6 |
| Mumbai | 10.3 | 8.8 | 2.1 | 13.2 / 11.4 | 1.3 |
| Mumbai 2 | 230.2 | 14.1 | 2.1 | 225.9 / 17.1 | 2.1 |
| Densest | 359.8 | 141.8 | 9.1 | 409.2 / 170.4 | 31.4 |
| Melbourne (AU) | 55.0 | 38.5 | 3.7 | 62.1 / 46.0 | 7.4 |
| Berlin (DE) | 65.9 | 39.6 | 5.3 | 71.5 / 45.7 | 7.4 |
| Rural France | 4.4 | 2.4 | 0.8 | 5.4 / 3.1 | 0.1 |

"Build response" is the query, the attribution read and object construction, which happen on a cache miss. A miss also
pays JSON encoding (6 ms for the densest cell) and gzip. A hit pays only the fingerprint query.

### 4.8 Cold cache

PostgreSQL restarted, its files evicted from the OS page cache, and a new API process. One sample per cell, so read
these as orders of magnitude. The second request hits the response cache.

| Cell | First request before / after (ms) | Second request before / after (ms) | Cold `CELL_SQL` before / after (ms) | Cold buffers after |
|---|---|---|---|---|
| Goa | 59 / 66 | 12.3 / 4.0 | 10 / 8 | hit=83 read=61 |
| Mumbai | 53 / 60 | 16.6 / 4.0 | 17 / 16 | hit=86 read=140 |
| Mumbai 2 | 297 / 72 | 231.9 / 4.7 | 232 / 24 | hit=176 read=188 |
| Densest | 607 / 434 | 384.3 / 14.4 | 455 / 214 | hit=845 read=1660 |
| Melbourne (AU) | 126 / 120 | 68.1 / 7.4 | 109 / 56 | hit=205 read=530 |
| Berlin (DE) | 164 / 139 | 114.0 / 8.4 | 139 / 83 | hit=166 read=817 |
| Rural France | 45 / 47 | 7.6 / 4.5 | 5 / 6 | hit=80 read=30 |

### 4.9 Query plans, densest cell (`EXPLAIN (ANALYZE, BUFFERS)`, warm)

Before (`CELL_SQL` at `943e327`):

```
Nested Loop Left Join  (cost=13191.66..13192.83 rows=1 width=278) (actual time=251.954..348.951 rows=933 loops=1)
  Join Filter: (st_npoints(candidates.g) > 64)
  Rows Removed by Join Filter: 823
  Buffers: shared hit=36884
  CTE candidates
    ->  Index Scan using idx_destinations_location on destinations d  (cost=0.29..13191.63 rows=1 width=157) (actual time=0.145..250.273 rows=934 loops=1)
          Index Cond: (location && '<cell envelope>'::geography)
          Filter: (crowd_contribution_eligible AND ((boundary_confidence)::text = ANY ('{high,medium}'::text[])) AND ((status)::text = 'active'::text) AND ((boundary_type)::text = 'mapped'::text) AND (floor(((st_y((location)::geometry) + '90'::double precision) * '10'::double precision)) = '1388'::double precision) AND (floor(((st_x((location)::geometry) + '180'::double precision) * '10'::double precision)) = '1823'::double precision) AND st_intersects(location, '<cell envelope>'::geography) AND st_isvalid((boundary)::geometry))
          Rows Removed by Filter: 1530
          Buffers: shared hit=36884
          SubPlan 1
            ->  Aggregate  (cost=13157.50..13157.51 rows=1 width=8) (actual time=0.249..0.249 rows=1 loops=934)
                  Buffers: shared hit=34533
                  ->  Function Scan on st_dumppoints dp  (cost=12.50..22.50 rows=1000 width=32) (actual time=0.008..0.010 rows=39 loops=934)
                        Buffers: shared hit=20
  ->  Limit  (cost=0.03..0.04 rows=1 width=294) (actual time=251.468..251.734 rows=933 loops=1)
        Buffers: shared hit=36884
        ->  Sort  (cost=0.03..0.04 rows=1 width=294) (actual time=251.466..251.655 rows=933 loops=1)
              Sort Key: candidates.id
              Sort Method: quicksort  Memory: 1045kB
              Buffers: shared hit=36884
              ->  CTE Scan on candidates  (cost=0.00..0.02 rows=1 width=294) (actual time=0.148..251.010 rows=933 loops=1)
                    Filter: (radius_m <= '2500'::double precision)
                    Rows Removed by Filter: 1
                    Buffers: shared hit=36884
  ->  Result  (cost=0.00..0.01 rows=1 width=32) (actual time=0.099..0.099 rows=1 loops=933)
Planning:
  Buffers: shared hit=1
Planning Time: 1.158 ms
Execution Time: 349.177 ms
```

After:

```
Nested Loop Left Join  (cost=12584.80..12585.97 rows=1 width=278) (actual time=44.355..140.155 rows=933 loops=1)
  Join Filter: (st_npoints(candidates.g) > 64)
  Rows Removed by Join Filter: 823
  Buffers: shared hit=2391
  CTE candidates
    ->  Index Scan using idx_destinations_location on destinations d  (cost=0.29..12584.77 rows=1 width=157) (actual time=0.171..43.106 rows=934 loops=1)
          Index Cond: (location && '<cell envelope>'::geography)
          Filter: (crowd_contribution_eligible AND ((boundary_confidence)::text = ANY ('{high,medium}'::text[])) AND ((status)::text = 'active'::text) AND ((boundary_type)::text = 'mapped'::text) AND (floor(((st_y((location)::geometry) + '90'::double precision) * '10'::double precision)) = '1388'::double precision) AND (floor(((st_x((location)::geometry) + '180'::double precision) * '10'::double precision)) = '1823'::double precision) AND st_intersects(location, '<cell envelope>'::geography) AND st_isvalid((boundary)::geometry))
          Rows Removed by Filter: 1530
          Buffers: shared hit=2391
          SubPlan 1
            ->  Aggregate  (cost=12550.64..12550.65 rows=1 width=8) (actual time=0.028..0.028 rows=1 loops=934)
                  Buffers: shared hit=40
                  ->  Nested Loop  (cost=12.50..45.64 rows=1000 width=64) (actual time=0.014..0.016 rows=12 loops=934)
                        Buffers: shared hit=40
                        ->  Result  (cost=0.00..13.14 rows=1 width=64) (actual time=0.011..0.011 rows=1 loops=934)
                              Buffers: shared hit=40
                        ->  Function Scan on st_dumppoints dp  (cost=12.50..22.50 rows=1000 width=32) (actual time=0.003..0.003 rows=12 loops=934)
  ->  Limit  (cost=0.03..0.04 rows=1 width=294) (actual time=43.860..44.104 rows=933 loops=1)
        Buffers: shared hit=2391
        ->  Sort  (cost=0.03..0.04 rows=1 width=294) (actual time=43.858..44.021 rows=933 loops=1)
              Sort Key: candidates.id
              Sort Method: quicksort  Memory: 1045kB
              Buffers: shared hit=2391
              ->  CTE Scan on candidates  (cost=0.00..0.02 rows=1 width=294) (actual time=0.174..43.575 rows=933 loops=1)
                    Filter: (radius_m <= '2500'::double precision)
                    Rows Removed by Filter: 1
                    Buffers: shared hit=2391
  ->  Result  (cost=0.00..0.01 rows=1 width=32) (actual time=0.098..0.098 rows=1 loops=933)
Planning:
  Buffers: shared hit=1
Planning Time: 0.659 ms
Execution Time: 140.282 ms
```

Fingerprint:

```
Aggregate  (cost=25.26..25.28 rows=1 width=32) (actual time=8.152..8.154 rows=1 loops=1)
  Buffers: shared hit=2272
  InitPlan 1 (returns $0)
    ->  Seq Scan on data_sources s  (cost=0.00..1.03 rows=1 width=32) (actual time=0.008..0.010 rows=1 loops=1)
          Filter: ((key)::text = 'osm-destinations'::text)
          Rows Removed by Filter: 1
          Buffers: shared hit=1
  ->  Sort  (cost=22.87..23.04 rows=68 width=20) (actual time=7.255..7.348 rows=2397 loops=1)
        Sort Key: d.id
        Sort Method: quicksort  Memory: 209kB
        Buffers: shared hit=2271
        ->  Index Scan using idx_destinations_location on destinations d  (cost=0.29..20.80 rows=68 width=20) (actual time=0.032..6.885 rows=2397 loops=1)
              Index Cond: (location && '<cell envelope>'::geography)
              Filter: st_intersects(location, '<cell envelope>'::geography)
              Rows Removed by Filter: 67
              Buffers: shared hit=2271
Planning:
  Buffers: shared hit=1
Planning Time: 0.413 ms
Execution Time: 8.178 ms
```

### 4.10 Limits

* The load generator shares the host, and one uvicorn worker is used. These are not target-host numbers.
* The cache is per process. Each extra worker builds a cell once itself.
* The first request after a change to any row in a cell pays the miss cost. A venue refresh therefore makes the
  touched cells cold once.
* Concurrent misses for the same cell are not merged, so a burst on a cold cell builds it more than once.

## 5. Resource measurement harness (SPEC_V2 §23, directive §6)

```
python3 backend/scripts/geofencing_measure/run.py --help
python3 backend/scripts/geofencing_measure/run.py --scale 100 --variant all --out <path outside the repository>/simulate-100.json
```

Scales: 100, 1,000, 10,000 and 100,000 participating users. Variants: baseline, high travel, concentrated regional,
internationally dispersed, frequent intercity. Modes:

* `simulate` (default): no database, no network. Payload sizes are measured locally. Other values are simulated or
  projected from `workload.json`. It produces no host metrics. Those come from the load runs below.
* `database`: read-only catalogue and table sizes, the aggregation time on a TEMP table, and API P50, P95 and P99 against a
  running backend (`--api-base`). Writes nothing persistent. Run on 2026-12-26 for 100 to 100,000 users. Its
  aggregation figure is a temp-table proxy, not the implemented query. Its API latency and host CPU rows were not
  used, because the load runs below took those values on the same host and load generator.

Measurement files go to `.kiro/tasks/sprint3-geofencing/measurements/` and are never committed. The harness refuses an
output path inside the repository.

### Measured load and storage (sandbox, head `30a380b`)

One `POST /crowds/presence` per simulated active user, closed loop, 20 in flight, all records current at once (worst
case, see Little's law below). The sandbox has 8 vCPU shared with the load generator. Concentrated means the 933 venues
of one cell. Dispersed means 5,287 venues in 14 countries. All values measured; users synthetic.

| Users | Distribution | Accepted | req/s | P50 / P95 / P99 ms | API cores peak / MiB | PostgreSQL cores peak / MiB | `venue_presence` bytes | `presence_events` bytes | Community GET P95 ms | All-venue aggregation P50 ms |
|---:|---|---:|---:|---|---|---|---:|---:|---:|---:|
| 100 | concentrated | 100 | 146.0 | 104.4 / 289.6 / 301.0 | 0.97 / 159 | 0.7 / 318 | 229,376 | 253,952 | 4.94 | 0.52 |
| 100 | dispersed | 100 | 177.2 | 99.7 / 220.2 / 226.7 | 0.99 / 159 | 0.0 / 281 | 253,952 | 253,952 | 4.92 | 0.53 |
| 1,000 | concentrated | 1,000 | 193.1 | 98.1 / 117.0 / 215.3 | 1.01 / 155 | 0.54 / 289 | 376,832 | 434,176 | 5.14 | 1.42 |
| 1,000 | dispersed | 1,000 | 197.3 | 97.7 / 110.3 / 210.9 | 1.01 / 155 | 0.55 / 284 | 376,832 | 434,176 | 4.56 | 2.00 |
| 10,000 | concentrated | 10,000 | 195.5 | 97.7 / 112.7 / 207.3 | 1.04 / 155 | 0.65 / 285 | 2,293,760 | 2,940,928 | 4.99 | 5.91 |
| 10,000 | dispersed | 10,000 | 197.0 | 97.2 / 111.0 / 207.5 | 1.03 / 155 | 0.73 / 290 | 2,441,216 | 2,998,272 | 4.80 | 6.50 |
| 100,000 | concentrated | 100,000 | 199.6 | 95.8 / 110.8 / 204.8 | 1.07 / 142 | 0.83 / 273 | 21,274,624 | 29,540,352 | 5.28 | 83.63 |
| 100,000 | dispersed | 100,000 | 198.5 | 96.5 / 110.7 / 206.5 | 1.12 / 146 | 0.91 / 274 | 21,348,352 | 29,270,016 | 5.06 | 77.66 |

* The closed loop is limited by one API worker (about 1 core, about 200 requests per second). Its latency is queueing
  latency. PostgreSQL CPU is a lower bound, because exited backends are not counted. The 1-second windows at 100
  users are too short for reliable CPU figures.
* Paced at 10 requests per second for 600 requests (the projected 100,000-user peak is 9.1 per second): P50 16.31 ms,
  P95 18.68 ms, P99 19.45 ms. API 0.07 cores and 155 MiB. PostgreSQL 0.02 cores and 240 MiB.
* Payloads: request body 240 bytes. Accepted response body 174 bytes serialised, 181 bytes median on the wire.
* Storage with indexes, measured at 100,000 rows: about 213 bytes per `venue_presence` row and 295 bytes per
  `presence_events` row. The table sizes above are the worst case, where every row is current at once. The realistic
  concurrent count is in §5 below (1,644 rows at 100,000 users).

Behaviour checks from the same runs (measured): 600 duplicate replays added no rows. 100 extra heartbeats returned
`too_soon`. 100 events with a 1-hour-old window returned `stale`. 100 accounts withdrew consent (all 200, P50/P95
49.3/58.2 ms). 100 accounts were deleted (all 200, P50/P95 50.9/139.4 ms). Their rows left the tables exactly
(presence 600 to 400, events 700 to 400). 20 of 20 submissions after withdrawal returned 403. 100,000 expired rows were
not counted (`below_threshold`), and the purge removed them in 79 ms.

### Results, simulate mode (sandbox run of the harness, projections from `workload.json`)

Measured payloads (serialised by the harness with the contract field names):

| Item | Value | Basis |
|---|---:|---|
| Presence event request body | 240 bytes | measured |
| Presence event response body (accepted) | 174 bytes | measured |
| Boundary response, Goa cell (Stage B, restored catalogue) | 8–17 kB | measured |
| Boundary response, Mumbai cell (Stage B) | 30–114 kB | measured |
| Boundary response, densest mapped cell (Stage B) | 700 kB | measured (geometry only; full response sizes are in §4.4) |

Simulated and projected values, baseline variant (SPEC_V2 §23 arithmetic: 6 visits, 2 h, 4 submissions per visit):

| Metric | 100 users | 1,000 | 10,000 | 100,000 | Basis |
|---|---:|---:|---:|---:|---|
| Presence submissions per month | 2,400 | 24,000 | 240,000 | 2,400,000 | simulated (matches §23 table) |
| Presence submissions, average per second | 0.0009 | 0.009 | 0.09 | 0.91 | simulated |
| Presence submissions, peak per second (10× average) | 0.009 | 0.09 | 0.91 | 9.1 | projected (peak factor is an assumption) |
| Regional refreshes per month | 500 | 5,000 | 50,000 | 500,000 | simulated (assumed 1 trip and 4 re-centres per user per month) |
| Native registration operations, upper bound per month | 81,000 | 810,000 | 8.1 M | 81 M | simulated (80 removals, 80 adds, 2 regional per refresh) |
| Boundary cell requests per month | 450 | 4,500 | 45,000 | 450,000 | simulated (cache hit 0.5 assumed) |
| Current presence rows (Little's law) | 2 | 16 | 164 | 1,644 | simulated |
| Presence table size estimate | 271 B | 2.7 kB | 27 kB | 271 kB | simulated (row estimate; measured 213 bytes per row at 100,000 rows, load table above) |
| Presence events, 48 h retention, size estimate | 26 kB | 260 kB | 2.6 MB | 26 MB | simulated |
| Device boundary cache per user | 179 kB | 179 kB | 179 kB | 179 kB | simulated (163 Goa venues × 1.1 kB) |
| Inbound transfer per month | 0.003 GB | 0.025 GB | 0.25 GB | 2.5 GB | projected (inbound is free) |
| Outbound transfer per month | 0.02 GB | 0.22 GB | 2.2 GB | 21.7 GB | projected |
| Egress above the 100 GB free allowance | $0 | $0 | $0 | $0 | projected (not reached by any variant at these scales) |
| Infrastructure, Plan A (AWS credit-supported) | $53.51–55.00 | same | $100–110 | planning range $250–400, to be priced (policy §14) | projected from policy §13.2, §14 |
| Infrastructure, Plan B (lowest cost) | $44–67.59 | same | $68–98 | planning range $200–300, to be priced (policy §14) | projected from policy §13.2, §14 |

Variant results at 100,000 users (simulated and projected):

| Variant | Submissions per month | Cell requests per month | Outbound transfer per month |
|---|---:|---:|---:|
| Baseline | 2.4 M | 0.45 M | 21.7 GB |
| High travel (12 visits, 2 trips) | 4.8 M | 0.90 M | 43.4 GB |
| Concentrated regional (cache hit 0.9) | 2.4 M | 0.09 M | 3.5 GB |
| Internationally dispersed (cache hit 0.1) | 2.4 M | 0.81 M | 37.2 GB |
| Frequent intercity (4 trips) | 2.4 M | 1.80 M | 79.8 GB |

The frequent intercity variant at 100,000 users stays below the 100 GB free allowance, so the simulated egress cost is
$0. Egress would be charged above that point, at $0.1093/GB in ap-south-1 (policy §13.2). The allowance is shared
across all AWS services, so the real cost is higher than this estimate.

Still not measured, or measured only on the sandbox:

| Metric | Status |
|---|---|
| Aggregation time | Measured for the community query (load table above). The temp-table proxy in database mode is not used |
| API latency | Measured on the sandbox (load table above). Not measured on the target host, which is not chosen (B-07) |
| Peak CPU and memory | Measured on the sandbox, shared with the load generator. Not measured on the target host |
| `pg_total_relation_size` for presence tables | Measured at 100,000 rows (worst case, load table above). The sizes in `db-N.json` were read on an empty table and are not used |
| Regional cache hit rate on devices | Not measured. The variant values are assumptions (0.5 in the baseline) |
| Battery consumption | Not measured. Physical device only (checklist item 11) |
| Geofence callback and heartbeat job delays | Not measured. Physical device only (checklist items 3, 7 and 8) |

## 6. Infrastructure cost policy

The cost policy (`docs/backend/INFRASTRUCTURE_COST_POLICY.md`) is updated on this branch: §9, §11, §12, §13.1, §14
(Sprint 3 subsection) and §16.3. PR #6 (`backend/catalogue-baseline-rebuild`, unmerged) changes the same file. Its changes are
already merged into this branch, so either pull request can merge first. Both deployment plans stay in the
policy: Plan A (credit-supported, AWS `ap-south-1`) and Plan B (lowest cost). The same application and database run
under both plans, so the projections above apply to both.
