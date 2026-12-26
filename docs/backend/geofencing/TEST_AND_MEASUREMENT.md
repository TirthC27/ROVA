# Sprint 3 tests, fixtures and measurements

> **Status.** Fixtures, the measurement harness, backend and Android tests, and the sandbox measurements are complete
> for the implementation on `backend/sprint3-geofencing-heartbeat` (head `da820b9`). The measurements ran on the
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

## 4. Densest-cell benchmark (directive §4)

Measures the final geofence cell query (`backend/scripts/geofencing_measure/geofence_cell_query.sql`, contract §3-§4) on
the densest cells of the restored catalogue (most eligible venues per cell), plus the Goa and Mumbai reference cells.

```
# Plan only. No database connection. Safe to run at any time.
python3 backend/scripts/geofencing_measure/bench_cell_query.py --plan-only

# Measurement. Read-only. Uses the database URL from the named environment variable (never printed).
python3 backend/scripts/geofencing_measure/bench_cell_query.py --top 5 --repeat 20 \
  --database-url-env ROVA_DATABASE_URL --out <path outside the repository>/densest_cells.json
```

Output per cell: rows returned, truncation at the 1,000 cap, total GeoJSON bytes, wall-clock P50, P95, P99 and median
over 20 runs after 2 warm-ups, the `EXPLAIN ANALYZE` execution time, and the index names used. Every output is
`measured`.

**Measured results (sandbox, restored catalogue, 2026-12-26).** 100 timed runs per cell after 5 warm-ups. Every plan is an
index scan on `idx_destinations_location`, and every buffer was a shared hit (warm cache, no cold-cache run).
The first five rows are the densest cells. The last three are the Goa and Mumbai reference cells.

| Cell | Venues | GeoJSON bytes | SQL P50 / P95 / P99 (ms) | `EXPLAIN ANALYZE` (ms) | Buffers |
|---|---:|---:|---|---:|---:|
| `g1:1388:1823` | 933 | 698,975 | 370.3 / 388.1 / 391.7 | 371.7 | 36,884 |
| `g1:1415:1798` | 606 | 377,185 | 165.0 / 177.2 / 179.8 | 168.3 | 11,634 |
| `g1:1413:1923` | 582 | 203,754 | 67.3 / 71.0 / 75.0 | 63.9 | 739 |
| `g1:561:3312` | 571 | 370,744 | 253.0 / 262.9 / 268.8 | 249.9 | 31,545 |
| `g1:561:3311` | 567 | 290,103 | 88.7 / 93.8 / 106.5 | 86.2 | 943 |
| `g1:1055:2537` (Goa) | 25 | 16,583 | 7.3 / 7.9 / 8.5 | 6.0 | 53 |
| `g1:1089:2528` (Mumbai) | 100 | 29,387 | 10.3 / 11.6 / 12.0 | 8.5 | 135 |
| `g1:1091:2528` (Mumbai) | 149 | 42,798 | 242.1 / 251.0 / 256.6 | 246.8 | 43,843 |

The HTTP responses of the same cells (`GET /geofences`, measured, uncompressed, no `Content-Encoding`): densest cell
1,028,403 bytes (252,143 gzipped), 200 P50 / P95 / P99 411.5 / 510.2 / 513.6 ms. Goa 25,988 bytes, 12.4 ms P50. A 304
response costs as much server time as a 200, because the body is built before the ETag check.

Stress case, densest cell: with 10 concurrent clients and 200 requests, P50 was 1,439.6 ms, P99 2,223.9 ms and
6.8 requests per second. The API used 0.61 cores and 165 MiB. PostgreSQL averaged 3.8 cores and peaked at 7.65.
A device caches a cell for days, so this case is a stress test. It would saturate a 2-vCPU host.

**Reproducibility gap.** The timings above used the implementation's `CELL_SQL` (imported by the run artifact
`work/bench.py`, not committed). The committed `scripts/geofencing_measure/geofence_cell_query.sql`, which
`bench_cell_query.py` reads, is an earlier copy and differs from the implementation. The densest-cell selection was
taken from that file. Until `bench_cell_query.py` imports the implementation's SQL, a re-run from the repository
will not reproduce these numbers exactly. The plan-only path still works:
`python3 backend/scripts/geofencing_measure/bench_cell_query.py --plan-only`.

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
| Boundary response, densest mapped cell (Stage B) | 700 kB | measured |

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
(Sprint 3 subsection) and §16.3. PR #6 (`backend/catalogue-baseline-rebuild`, unmerged) changes the same file. A merge
conflict is therefore expected, and the resolution keeps the entries of both changes. Both deployment plans stay in the
policy: Plan A (credit-supported, AWS `ap-south-1`) and Plan B (lowest cost). The same application and database run
under both plans, so the projections above apply to both.
