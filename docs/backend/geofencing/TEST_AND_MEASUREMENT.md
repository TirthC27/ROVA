# Sprint 3 tests, fixtures and measurements

> **Status.** Fixtures and the measurement harness are in place (Stage C). Backend and Android implementation
> tests run in Stage 3 and Stage 4. The database measurements are not run yet (`TODO-SPRINT3-FILL`).
> Every number below is labelled **measured**, **simulated** or **projected**.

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

Stage C result: `{"checks": 922, "failures": 0}`. The checker is standard library only and needs no database. It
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

### Sprint 3 targeted tests (added in Stage 3)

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
heartbeat and regional state tests. They are added in Stage 3.

## 3. Cost tests (SPEC_V2 §24)

The cost tests are assertions in the Stage 3 test files, not a separate harness:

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

Status: **not run in Stage C** (`TODO-SPRINT3-FILL`). The plan-only path was run to check the envelope arithmetic and
the parameters. The database path has not been executed, and it must be run once by the owner of the database
step. Stage B measured 4–830 ms for cell queries in the sandbox (`contract.md` §4). The Stage 5 run replaces that with
the final implementation's numbers.

## 5. Resource measurement harness (SPEC_V2 §23, directive §6)

```
python3 backend/scripts/geofencing_measure/run.py --help
python3 backend/scripts/geofencing_measure/run.py --scale 100 --variant all --out <path outside the repository>/simulate-100.json
```

Scales: 100, 1,000, 10,000 and 100,000 participating users. Variants: baseline, high travel, concentrated regional,
internationally dispersed, frequent intercity. Modes:

* `simulate` (default): no database, no network. Payload sizes are measured locally. Other values are simulated or
  projected from `workload.json`. Host metrics are `TODO-SPRINT3-FILL`.
* `database`: read-only catalogue and table sizes, the aggregation time on a TEMP table, and API P50, P95 and P99 against a
  running backend (`--api-base`). Writes nothing persistent. **Not run in Stage C.** Its code has not been executed
  against PostgreSQL yet, so the first run may need fixes.

Measurement files go to `.kiro/tasks/sprint3-geofencing/measurements/` and are never committed. The harness refuses an
output path inside the repository.

### Results, simulate mode (Stage C, sandbox run of the harness)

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
| Presence table size estimate | 271 B | 2.7 kB | 27 kB | 271 kB | simulated (row estimate, replace with measured) |
| Presence events, 48 h retention, size estimate | 26 kB | 260 kB | 2.6 MB | 26 MB | simulated |
| Device boundary cache per user | 179 kB | 179 kB | 179 kB | 179 kB | simulated (163 Goa venues × 1.1 kB) |
| Inbound transfer per month | 0.003 GB | 0.025 GB | 0.25 GB | 2.5 GB | projected (inbound is free) |
| Outbound transfer per month | 0.02 GB | 0.22 GB | 2.2 GB | 21.7 GB | projected |
| Egress above the 100 GB free allowance | $0 | $0 | $0 | $0 | projected (not reached by any variant at these scales) |
| Infrastructure, Plan A (AWS credit-supported) | $53.51–55.00 | same | $100–110 | not priced | projected from policy §13.2, §14 |
| Infrastructure, Plan B (lowest cost) | $44–67.59 | same | $68–98 | not priced | projected from policy §13.2, §14 |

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

Not measured in this step, and `TODO-SPRINT3-FILL`:

| Metric | Why it is missing |
|---|---|
| Aggregation time at 100 to 100,000 contributors | Needs the implemented aggregation query and PostgreSQL (database mode) |
| API P50, P95, P99 | Needs a running backend on the target host (database mode) |
| Peak CPU and memory of the API host | Needs host metrics during a load test |
| Actual `pg_total_relation_size` for presence tables | Needs migration 0012 applied and rows written |
| Regional cache hit rate on devices | Needs physical-device data. The variant values are assumptions |
| Battery consumption | Physical device only |

## 6. Infrastructure cost policy

The cost policy (`docs/backend/INFRASTRUCTURE_COST_POLICY.md`) is not edited on this branch, because PR #6 changes the
same file (audit §13, plan O-8). The Sprint 3 update to §4, §7, §8, §9, §11, §12, §13.1 and §16 is held until PR #6 is
resolved, and the figures above are its input. Both deployment plans stay in the policy: Plan A (credit-supported,
AWS `ap-south-1`) and Plan B (lowest cost). The same application and database run under both plans, so the
projections above apply to both.
