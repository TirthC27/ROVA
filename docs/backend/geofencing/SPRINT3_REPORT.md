# Sprint 3 report: automatic venue presence and geofencing

Branch `backend/sprint3-geofencing-heartbeat`. Specification: `SPEC_V2.md` and the Stage B close-out directive.
Contract 0.9.0, frozen on 2026-12-26 (commit `4d74439`, `contracts/openapi.sha256` = `55ac846d…ac28`).

Labels used throughout:

* **Measured**: read from a run on the sandbox (8 vCPU shared VM, PostgreSQL 16.10, PostGIS 3.4, restored
  catalogue). Not production hardware.
* **Simulated**: computed from the workload assumptions in SPEC_V2 §23 and `workload.json`.
* **Projected**: simulated volumes multiplied by prices or host sizes from the cost policy.
* **Not measured**: no run exists. Listed where it matters, never estimated as a number.

No physical Android device was used. Nothing here shows background behaviour, GPS accuracy or battery use on a phone.
Presence figures count accounts that report presence. They do not measure total physical crowd size, do not produce
crowd predictions, and do not establish the accuracy of crowd data. This branch is not production-ready.

---

## Implementation

**Architecture implemented.** Two-level monitoring on Android. A 5,000 m region circle triggers refreshes. Up to 80
venue circles, plus the region, sit under the 100-geofence platform limit, and each venue circle is only a wake-up
signal. A local polygon check decides whether the device is inside. A dwell check (second inside fix at least 240 s
later) confirms presence. Then one `POST /crowds/presence` is sent, and a heartbeat job runs about every 30 minutes
while the device stays inside. The server stores one current record per account and counts distinct accounts.

**Existing components reused**

| Component | Use |
|---|---|
| Restored catalogue (`catalogue-2026-12-26`) | Venue data and canonical IDs. No re-import, no OSM download |
| `destinations` boundary columns (`boundary_type`, `boundary_confidence`, `crowd_contribution_eligible`, `boundary_updated_at`) | Eligibility predicate |
| Boundary simplification pattern and `parse_bbox` | Cell geometry delivery |
| Unified location authorization (`PUT /me/location-authorization`, ADR-B020) | Consent, extended with the 18+ declaration |
| Rate limiting, error envelope, `crowd_purge` | Limits, errors, hourly retention purge |
| WorkManager unique-work pattern, `play-services-location` | Android one-time jobs and geofences |
| DataStore, Tink encryption in `core/security` | Device state and offline queue |

**New components**

| Component | Location |
|---|---|
| Migration `0012` (additive) | `backend/migrations/versions/20261227_0012_venue_presence.py`: `user_consents.age_confirmed`, `sensitive.venue_presence`, `sensitive.presence_events` |
| Cell delivery and eligibility | `backend/app/domains/discovery/geofences.py` |
| Presence ingestion, lock and reads | `backend/app/domains/crowds/presence.py` |
| Device geometry (polygon, holes, multipolygon, overlap, accuracy) | `android/core/location/.../geometry/` |
| Device presence engine, jobs, queue, receivers, Android adapters | `android/core/data/.../presence/` |

Migration `0012` does not touch `destinations`. The presence tables are separate from `sensitive.crowd_observations`,
because that window table holds one row per user, venue and 15-minute window. A heartbeat cannot update such a row
(audit §14.3).

**API changes (contract 0.9.0, additive over 0.8.0)**

| Change | Detail |
|---|---|
| `GET /api/v1/geofences?cell=g1:A:B` | New. Public, no Authorization header, 600 per hour per IP, `ETag`, `Cache-Control: public, max-age=86400` |
| `POST /api/v1/crowds/presence` | New. Six-field body (`extra="forbid"`). User, location `granted`, `adult_confirmed`. 30 per hour per user |
| `GET /api/v1/crowds/presence?destination_id=` | New. Public, 120 per hour per IP, threshold 10, display off by default |
| `PUT /api/v1/me/location-authorization` | Adds optional `age_18_or_over`. Response adds `adult_confirmed` |
| `POST /api/v1/crowds/observations` | Deprecated. 503 `coordinate_observations_not_configured` unless `LEGACY_COORDINATE_OBSERVATIONS_ENABLED=true`. No app screen calls it |
| `CROWD_MIN_COHORT` default | Changed from 5 to 10 for all community data |

The first contract review loop (`contract-review.md`) ended at its iteration limit, after iteration 2, with findings
16 to 19 still open. Finding 16 was the consent and deletion race. Finding 17 was the Juhu
Beach radius (2,302 m, not 2,251 m). Finding 18 was clock handling. Finding 19 was recheck cancellation. The close-out
step (`contract.md` and `contract-review.md`, close-out section, commit `4d74439`) resolved all four. The close-out
review (`contract-close-review.md`) approved it, and 0.9.0 was frozen. Tests cover them: the lock-ordering tests in
`backend/tests/test_presence.py`, and the clock and recheck cases in Android `PresenceEngineTest`. The code does not name
them by AC number.

**Deviations from the specification and the contract**

* The 100 native geofence limit is now explicit. The device removes stale registrations before it adds new ones. The
  planned total is 81 (80 venues and 1 region). The hard cap is 91, so the directive's limit of 100 keeps headroom.
* Declaring `age_18_or_over=false` also deletes the account's current presence record. The contract requires deletion
  only on withdrawal.
* The read threshold is `max(10, CROWD_MIN_COHORT)`, so a lower setting cannot publish fewer than 10 contributors.
* Rounding GeoJSON to 6 decimals, as the contract specifies, can move an outline outward by about 0.1 m.
* Three demo venues had their simulated counts raised to meet the threshold of 10 (Cola 8 to 16, Cabo de Rama 7 to 14,
  Rajbag 6 to 12). These are simulated demo values, not measured crowds.
* The lock key is derived from the user ID, not from the contributor secret, so withdrawal and deletion still lock if
  the secret is missing. The legacy coordinate route also takes the lock when its flag is on.
* The Android presence logic lives in `core/data`, not `core/location` as the plan said. Cells are cached as JSON
  files and state is in DataStore, both under `noBackupFilesDir`. No Room migration was added.
* The old coordinate-upload client remains in the Android network layer with no caller. The plan said to remove it.
  This is a follow-up.
* Integration added the three missing contract 0.8.0 items in the Android network layer (typical week, `fetch`,
  provider fields) because the Android suite failed without them. The UI is unchanged.
* The smoke script expects 503 from the old coordinate route. The smoke script itself was not run (see Verification).

---

## Geofencing

**Eligible venue coverage (measured on the restored catalogue, audit count)**

| Class | Active venues | Result |
|---|---:|---|
| Mapped, high or medium confidence, marked eligible | 604,905 (581,904 high, 23,001 medium) | Eligible. This is the audit count, before the geometry validity and 2,500 m radius filters. Those filters are part of the served predicate, and their effect on the count was not measured |
| Mapped, not eligible | 180,157 | Excluded by the existing flags |
| Associated, marked eligible by the flags (1,200 medium, 344 low) | 1,544 | Off by configuration (`PRESENCE_ASSOCIATED_ENABLED=false`). The importer attaches outlines by name, so a point attraction can inherit a hotel outline |
| Point-only, all active | 411,248 | Never eligible. A radius is not proof of presence |
| Accommodation | None in the catalogue | Excluded by a synthetic fixture only |

Of 1,199,311 active venues, 604,905 are eligible by this count, about 50 %.

**Regional switching (fixture replay with fakes, not a device run)**

* One region circle of 5,000 m. Region EXIT triggers a bounded fix, then a refresh.
* Only cells that intersect the 7.5 km circle are requested. Cached cells cost no request.
* Total registrations stay at or below 81 (80 venues and 1 region), and stale ones are removed first.
* Fixtures R03 (Mumbai to Goa without opening ROVA) and R05 to R08 check the expected request counts. The Android
  replay (`PresenceFixtureTest`) matches them.

**Polygon validation**

* Inside means inside the outer ring, outside every hole, and at least the fix accuracy away from every edge.
* A fix inside the native circle but outside the polygon is not a visit.
* Overlapping venues: the smallest polygon wins only when no other containing polygon is smaller than 1.5 times its
  area. Otherwise the fix is uncertain.
* Fixtures: 15 geometry cases (`venue_geometry.json`). They are replayed by `check_fixtures.py` and by the Kotlin
  geometry test (`VenueShapeTest`). All pass.

**Automatic registration.** On start, resume, boot, package replace, `GEOFENCE_NOT_AVAILABLE`, and after the origin
moves more than 2 km while the app is open. Verified with fakes only. The behaviour when the app was never opened is not
verified (see Verification).

**Dense-area boundary (measured, densest cell)**

The densest cell has 933 eligible venues. Only the nearest 80 are monitored. Venues beyond that are not monitored until
the next refresh.

---

## Heartbeat

**Configured timings** (`ROVA_PRESENCE_*`, contract §9)

| Parameter | Value |
|---|---:|
| Minimum dwell (two inside fixes) | 240 s |
| Heartbeat interval (best effort) | 1,800 s |
| Fresh window | 1,800 s |
| Grace | 900 s |
| Expiry (`expires_at = confirmed_at + 2,700`) | 2,700 s (45 min) |
| Minimum interval between submissions for one venue | 600 s (`too_soon`) |
| Observation window bucket | 300 s |
| Maximum future skew | 120 s |
| Server stale limit | Window older than 2,100 s is `stale` |
| Maximum fix accuracy for confirmation | 50 m |

**Duplicate prevention (measured, sandbox)**

* Each event carries a keyed hash, stored for 48 hours. A replay returns `duplicate`.
* One record per account (primary key = keyed contributor hash). Heartbeats update that record and do not add a row.
* 600 replayed events returned `duplicate` and added no rows. 100 extra heartbeats returned `too_soon`. 100 events with
  a window one hour old returned `stale`. Five heartbeating users stayed five rows. Two devices on one account left one.

**Expiry**

* Reads filter on `expires_at > now()`, so no per-user timer runs on the server. The hourly purge deletes expired rows
  and events older than 48 hours.
* 100,000 expired rows were not counted (`below_threshold`). The purge removed them in 79 ms (measured).
* A missed heartbeat does not prove the user left. The count drops only when the record expires, at most 45 minutes
  after the last accepted confirmation.

**Background execution limitations (design; not verified on a device)**

* Each heartbeat is a one-time WorkManager job, not periodic work and not an exact alarm. Doze, App Standby and battery
  optimisation can delay or skip it. Background fixes often fail the 60-second age rule.
* A geofence broadcast has 9 seconds to finish. An ENTER with a slow fix can be missed.
* Force stop stops everything. Android does not deliver broadcasts or callbacks to a force-stopped app. ROVA does not
  work around this.
* No claim is made that the 30-minute interval holds, that monitoring works with the app closed, or that it works when
  permissions are missing. The delay distribution of the device job is not measured.

**Server timings (measured, sandbox, 1 API worker, head `30a380b`)**

Paced at 10 requests per second for 600 requests: P50 16.3 ms, P95 18.7 ms, P99 19.5 ms. Closed loop with 20 in flight
and 100,000 users: about 200 requests per second, with latency dominated by queueing.

---

## Privacy

**Data collected by the server**

| Data | Notes |
|---|---|
| Keyed hash of the account ID (`contributor_hash`) | Pseudonymous. Still personal data |
| Destination ID of the venue confirmed | A client claim. One venue per account at a time |
| `confirmed_at` (floored to 5 minutes), `expires_at` | Used for expiry only |
| Accuracy band (`high` or `medium`) | No metres |
| Keyed hash of each event ID, 48 hours | Duplicate detection only. Holds no venue |
| Consent state and the 18+ self-declaration (`age_confirmed`) | The self-declaration is a placeholder wording (B-37) |

**Data not collected**

* Latitude, longitude, altitude, speed, accuracy in metres. The request schema rejects unknown fields.
* Device identifiers. The IP is used only in the rate-limit window, not stored with a presence record.
* Home, hotel or workplace locations, routes, travel history, continuous tracks.
* Exit or outside-venue events. The device never reports departure.
* Visit history per user. Only the current record exists.
* Cell coordinates per user. Boundary requests are not logged with the cell value and are not counted per user. The
  access log omits the query string.

Pseudonymous presence rows are personal data for retention, access, deletion and disclosure. Aggregates must not reveal
individuals, and below 10 distinct contributors the response is `insufficient_data`.

**Consent handling**

* Ingestion requires `granted` (403 `location_authorization_required` otherwise) and `adult_confirmed` (403
  `age_confirmation_required` otherwise).
* In-app withdrawal stores a device flag before it contacts the server. The device stops monitoring until a grant made on
  that device succeeds (`da820b9`, final review blocker B1).
* Open gap: a withdrawal request that fails is not retried. The server keeps the consent as granted until the user
  withdraws again online. The device submits nothing in the meantime, and server records expire within 45 minutes.
* The device flag belongs to the device, so another account on the same device must grant again there.

**Retention**

| Data | Retention | Deleted by |
|---|---|---|
| Current presence record | Until `expires_at` (45 min after confirmation) | Expiry, withdrawal, deletion, or age declaration `false` |
| Event hashes | 48 hours | Hourly purge, withdrawal, deletion |
| Device boundary cache | 7-day revalidation, 30-day offline use, 5,000 venues | Eviction; excluded from backup |
| Device upload queue | Observation window plus 5 min, queue expiry 30 min | Expiry, sign-out, withdrawal |

**Account deletion compatibility.** Deletion takes the same per-account advisory lock as ingestion and withdrawal, then
purges presence and event rows before deleting the user. Two-connection PostgreSQL tests cover both orderings
(AC-16a to AC-16d; 4 passed). Measured: 100 accounts deleted with all 200 responses (P50/P95 50.9/139.4 ms). Their rows
left the tables exactly (presence 600 to 400, events 700 to 400). Sign-out keeps the device preferences, so the consent
flag survives sign-in, which errs toward not monitoring.

**Open privacy items.** The secret-rotation purge and runbook do not exist. A rotation would make withdrawal and
deletion unable to find old rows (`PRIVACY.md` §7). The reverse-proxy query-string rule is a deployment requirement,
not confirmed, because no host is chosen (B-07). The 18+ wording and the disclosure text need owner and legal approval
(B-29, B-37).

---

## Costs

**Actual spend**

| Item | Result |
|---|---|
| BestTime credits consumed | 0. No request. A socket check during the load runs saw no non-loopback connection or DNS lookup, and all `besttime_*` tables stayed empty (measured) |
| Infrastructure provisioned | None. Actual spend $0 |
| Paid geofencing or location service | None. Devices use the on-device `GeofencingClient`. The server makes no outbound call |

**Measured storage (sandbox)**

| Item | Value |
|---|---|
| `venue_presence` bytes per row, with indexes | About 213 bytes (measured at 100,000 rows) |
| `presence_events` bytes per row, with indexes | About 295 bytes (measured at 100,000 rows) |
| Table total at 100,000 rows, all current (worst case) | 21.3 MB `venue_presence`; 29.5 MB `presence_events` |
| Catalogue (for context) | `destinations` 2.07 GB table and 0.33 GB indexes (measured) |
| Device boundary cache per user | About 179 kB for 163 Goa venues (simulated, from measured sizes) |

**Measured data transfer (sandbox)**

| Item | Value |
|---|---|
| Presence request body / accepted response | 240 bytes / 174 bytes |
| `GET /geofences`, Goa cell `g1:1055:2537` (25 venues) | 25,988 bytes uncompressed, 7,273 gzip |
| `GET /geofences`, Mumbai cells (100 and 149 venues) | 65,103 and 95,531 bytes |
| `GET /geofences`, densest cell (933 venues) | 1,028,403 bytes uncompressed, 252,143 gzip |

The app does not compress the cell response. A 304 costs the same server time as a 200.

**Projected expenses (cost policy §14.2; host prices from §13.2 and §14)**

Simulated assumptions: 6 visits per user per month, 2 hours each, 4 submissions per visit, 1 trip and 4 re-centres
per user per month, cache hit 0.5, peak 10 times average. Egress is $0.1093 per GB above 100 GB in `ap-south-1`, and the
allowance is shared across services.

| Users | Presence submissions per month (simulated) | Peak per second (projected) | Cell requests per month (simulated) | Outbound per month, average cell (projected) | Plan A, AWS credit-supported (projected) | Plan B, lowest cost (projected) |
|---:|---:|---:|---:|---:|---|---|
| 100 | 2,400 | 0.009 | 450 | 0.02 GB | $53.51–55.00 | $44–67.59 |
| 1,000 | 24,000 | 0.09 | 4,500 | 0.22 GB | $53.51–55.00 | $44–67.59 |
| 10,000 | 240,000 | 0.91 | 45,000 | 2.2 GB | $100–110 | $68–98 |
| 100,000 | 2,400,000 | 9.1 | 450,000 | 21.7 GB | Planning range $250–400, to be priced | Planning range $200–300, to be priced |

At 100,000 users the worst case, where every cell request is the densest cell, is about 463 GB a month (about $40 of
egress above the allowance). It is projected, not measured. The host rows depend on the host decision (B-07). No host is
provisioned for them.

**Battery.** Not measured. The design uses one-shot bounded fixes, native geofences and one-time jobs, with no location
stream and no periodic polling. Consumption must be measured on a device (checklist item 11).

---

## Development efficiency

**Configured routing** (from the workflow plan; the step reports do not record which model ran each step):

| Model | Steps |
|---|---|
| claude-haiku-5.5 | setup, audit, restore, delta-audit, worktrees, testdocs, report, pr, ci-check |
| claude-sonnet-5.6 | contract, contract-close, backend, android, integrate, verify, ci-fix |
| claude-opus-5.5 | contract-review, contract-close-review, final-review, and the workflow architect steps (initial design, re-plans after SPEC_V2.md and after the Stage B directive) |

**Agent responsibilities.** Backend (Sonnet): presence and cell API, migration, lock, tests. Android (Sonnet): geometry,
engine, jobs, queue, receivers, Settings row, tests. Testing and documentation (Haiku): fixtures, measurement harness,
docs. Coordinator: contract, integration and final verification. Review: contract loop (Opus), close-out review (Opus),
final review (Opus, two passes).

**Where the step reports contradict or qualify the routing**

1. The step reports do not name the model used for any step. The routing above is configured, not verified.
2. The testdocs step is configured for Haiku, but it produced the fixture checker and the measurement harness
   (commit `7d38998`), not only documentation.
3. The integrate step (Sonnet) added Android network code for three contract 0.8.0 items that the Android step had
   left open, which the Android step did not do. This went beyond the integration scope.
4. The contract-close step did the close-out review itself, because no `contract-close-review.json` existed. The Opus
   review that ran after it approved the result.
5. Fixture checks were 922 at Stage C and 920 at integration and verification. No record explains the change.
6. The first final review (pass 1, blocker B1) is not in the run folder. Only the pass 2 document and its JSON are
   present. The B1 fix was made by the verify step.

**Measured Kiro credit consumption.** Not measurable. The records hold no credit or usage figures for any step.

**Work avoided**

* Setup, audit and restore ran under the v1 specification and were reused, not redone. The v2 delta audit covers SPEC_V2
  §6 items 4, 9 and 10.
* The catalogue was restored from the verified release (`catalogue-2026-12-26`). Nothing was re-imported or downloaded.
* PR #6 was read with `git show` and never checked out.
* The full backend suite ran at verification on the integrated backend. The Android-only fix (B1) was verified with an
  Android-only run, because the backend had not changed.
* The timings used the implemented SQL, and the committed copy was not rewritten in this step.

**Steps still to run.** `pr`, `ci-check` and `ci-fix` run after this report.

---

## Verification

**Backend tests**

| Check | Result |
|---|---|
| Full backend suite, `scripts/with_local_pg.sh uv run pytest` (restored-catalogue tests enabled), head `da820b9` (backend unchanged since `30a380b`) | 462 passed, 0 failed, 0 skipped, 2 perf/live deselected |
| Targeted Sprint 3 run (geofences, presence, crowds, location authorization, demo live, auth, contract, engagement, discovery, venue API, billing, rewards), on `d6d269d` | 134 passed, 0 failed |
| Lock ordering, withdrawal and deletion, both orders (`test_presence.py -k first`) | 4 passed |
| Presence integration: 21 heartbeat timelines against PostGIS, shared fixtures, 100-user workload | Passed (included in the full suite) |
| Restored-catalogue reads (`test_catalogue_geofences.py`, opt-in, read-only) | Passed |
| Sprint 1 and Sprint 2 tests | Included in the full suite, which passed |
| `scripts/smoke_demo_http.sh` | Not run |

**Android tests and build**

* Toolchain, as reported by the Android step: JDK Corretto 21 (installed through mise). Android SDK at the sandbox SDK
  path, with command-line tools build 13114758, `platforms;android-37.2`, `build-tools;36.0.0` and `platform-tools`.
  Gradle 9.6.0 wrapper. The local properties file is gitignored.
* Command, as run on head `da820b9`:
  `sh ./gradlew --continue testDebugUnitTest :app:testDemoDebugUnitTest :app:testLiveDebugUnitTest :app:assembleDemoDebug :app:assembleLiveDebug verifyExcludedFeatures verifyRoborazziDebug :core:network:verifyContractPin`
* Result: BUILD SUCCESSFUL. 816 tests, 0 failed, 3 skipped (all in `core/maps`). Debug demo and live APKs were built:
  `android/app/build/outputs/apk/demo/debug/app-demo-debug.apk` and
  `android/app/build/outputs/apk/live/debug/app-live-debug.apk`.
* Not run on an emulator or device. The sandbox has no `/dev/kvm`.

**API contract and lint**

* `export_openapi.py --check` and `gen_api_docs.py --check`: clean (contract 0.9.0).
* `ruff check app tests scripts migrations`: clean.
* `verifyContractPin` passed. The Android pin matches `contracts/openapi.sha256`.
* `ContractConformanceTest` passed after the integration fix.

**Migrations.** `alembic upgrade head`, `downgrade base`, `upgrade head` and `alembic check` passed on a scratch database
(`0011` to `0012`, additive). The load measurements used a copy of the restored catalogue migrated from `0011` to `0012`.

**Fixtures.** `check_fixtures.py --mirror`: 920 checks, 0 failures. Stage C recorded 922 (see Development efficiency).

**Concurrency and benchmarks.** Lock tests (above) passed. Measurements are in `TEST_AND_MEASUREMENT.md` §4 and §5.

**Physical-device validation.** Not performed (B-35). No device or emulator run exists. The checklist is in
`PHYSICAL_DEVICE_CHECKLIST.md`. Every item there reads "Not performed".

**CI.** CI: checked on the PR after push; the result is recorded in the PR description.

**Remaining blockers**

* Physical-device validation (B-35).
* Google Play background-location requirements (B-36).
* Disclosure and legal review (B-29, B-13), and the 18+ placeholder (B-37).
* Founder approval for background contribution and associated boundaries (B-38).
* Hosting decision (B-07), which fixes the priced 10,000 and 100,000 user rows.
* Repository: PR #6 changes the cost policy, so the merge conflicts with this branch.

### Densest-cell query results (measured)

The cell query on the restored catalogue, 100 timed runs per cell after 5 warm-ups. Every plan is an index scan on
`idx_destinations_location`. Every buffer was a shared hit, so this is a warm-cache result, and no cold-cache run exists.

| Cell | Venues | GeoJSON bytes | SQL P50 / P95 / P99 (ms) | `EXPLAIN ANALYZE` (ms) | Buffers |
|---|---:|---:|---|---:|---:|
| `g1:1388:1823` (densest) | 933 | 698,975 | 370.3 / 388.1 / 391.7 | 371.7 | 36,884 |
| `g1:1415:1798` | 606 | 377,185 | 165.0 / 177.2 / 179.8 | 168.3 | 11,634 |
| `g1:1413:1923` | 582 | 203,754 | 67.3 / 71.0 / 75.0 | 63.9 | 739 |
| `g1:561:3312` | 571 | 370,744 | 253.0 / 262.9 / 268.8 | 249.9 | 31,545 |
| `g1:561:3311` | 567 | 290,103 | 88.7 / 93.8 / 106.5 | 86.2 | 943 |
| `g1:1055:2537` (Goa) | 25 | 16,583 | 7.3 / 7.9 / 8.5 | 6.0 | 53 |
| `g1:1089:2528` (Mumbai) | 100 | 29,387 | 10.3 / 11.6 / 12.0 | 8.5 | 135 |
| `g1:1091:2528` (Mumbai) | 149 | 42,798 | 242.1 / 251.0 / 256.6 | 246.8 | 43,843 |

HTTP for the densest cell (measured, 200 P50/P95/P99): 411.5 / 510.2 / 513.6 ms, 1,028,403 bytes. With 10 concurrent
clients (200 requests), P50 was 1,439.6 ms and P99 2,223.9 ms, at 6.8 requests per second. The API used 0.61 cores and
165 MiB, and PostgreSQL averaged 3.8 cores with a 7.65 peak. The 700 kB in the Stage B notes is the geometry alone. The
HTTP body is larger.

**Reproducibility gap.** These timings used the implementation's `CELL_SQL`. The committed
`scripts/geofencing_measure/geofence_cell_query.sql`, which `bench_cell_query.py` reads, is an earlier copy. It was
used only for the densest-cell selection. Until `bench_cell_query.py` imports the implemented SQL, a run from the
repository will not reproduce these figures exactly.

### Directive §6 validation items

Each item is labelled. Sandbox means the 8-vCPU shared VM.

| Item | Result | Label |
|---|---|---|
| Geofence registration and regional refresh frequency | 5 refreshes per user per month (1 trip and 4 re-centres). 500 per month at 100 users, 500,000 at 100,000 users. Total registrations at most 81 | Simulated (assumption), plus fixture counts with fakes |
| Heartbeat request volume | 2,400 submissions per month at 100 users; 2,400,000 at 100,000 users. Peak 9.1 per second at 100,000 users | Simulated, peak projected |
| Actual payload sizes | 240 and 174 bytes (presence). Cell responses 26 kB to 1.03 MB | Measured |
| PostgreSQL storage consumption | 213 and 295 bytes per row. 21.3 MB and 29.5 MB at 100,000 worst-case rows. About 0.35 MB realistic at 100,000 users | Measured (row sizes, worst case). Realistic size simulated |
| API P50, P95, P99 latency | Presence paced 10 per second: 16.3 / 18.7 / 19.5 ms. Densest cell HTTP: 411.5 / 510.2 / 513.6 ms. Community GET P95 about 5 ms | Measured, sandbox |
| Peak CPU and memory | API 0.97–1.12 cores and 142–159 MiB under presence load. PostgreSQL 0.0–0.91 cores (lower bound). Densest cell, 10 clients: API 0.61 cores and 165 MiB | Measured, sandbox, shared with the load generator |
| Estimated monthly infrastructure costs | Plan A $53.51–55.00 (100 and 1,000 users), $100–110 (10,000). Plan B $44–67.59 and $68–98. 100,000 users: planning range, to be priced | Projected from policy §13.2 and §14 |
| Battery-related considerations | One-shot fixes, native geofences and one-time jobs. No consumption measured | Design; not measured |
| Behaviour under poor connectivity | Queue of at most 5 items held up to 30 min, cached cells used, 429 and 5xx handled by retry rules. The server marks late events `stale` and repeats `duplicate` | Fixtures and fakes on the device. Not measured on a device |
| Consent withdrawal and account deletion | Withdrawal 100 accounts, all 200, P95 58.2 ms. Deletion P95 139.4 ms. 20 of 20 later submissions 403. Rows removed exactly | Measured, sandbox. Device side not tested |
| Duplicate and delayed events | 600 duplicates added no rows. 100 too soon, 100 stale | Measured, sandbox |
| Expired presence records | 100,000 expired rows not counted. Purge 79 ms | Measured, sandbox |
| Automatic geofence registration after intercity travel | Mumbai to Goa fixture R03 and R05–R08 request counts and 81-registration cap | Fixtures with fakes. Not verified on a device |
| Behaviour when the application is not open | Relies on geofence callbacks and WorkManager. Force stop and revoked permission stop monitoring | Not verified. Physical device required (B-35) |

---

## Sprint status

**Overall: partially complete.** The implementation, the contract, the local tests, the documentation, backend CI and
the pull request are done. Physical-device validation is not done. The release is also blocked by external
approvals.

**PR link:** https://github.com/TirthC27/ROVA/pull/7 (PR #7, head `557a1fb6a4d25cc47ee94abc4416c7a496798dfa` at the time of opening)

Checklist from directive §7:

| Requirement | Status | Evidence |
|---|---|---|
| All blocking contract findings resolved | Done | Findings 16 to 19 closed in `contract.md` and `contract-review.md` (close-out). `contract-close-review.md`: APPROVED. Freeze in `4d74439` |
| Backend implementation complete | Done, with gaps | `d6d269d`, `30a380b`. Gaps: secret-rotation purge not implemented; smoke script not run; legacy route off |
| Android implementation complete | Done, with gaps | `00fc40b`, `da820b9`. Gaps: not device-tested; old coordinate client still present |
| Relevant unit and integration tests passing | Done | Backend 462 passed (full suite). Android 816 tests, 0 failed |
| Full backend regression suite passing | Done | 462 passed, 0 failed (`da820b9`) |
| Android build successful | Done | BUILD SUCCESSFUL. Demo and live debug APKs built |
| Database concurrency tests passing | Done | 4 lock-ordering tests passed. Integration concurrency tests passed |
| Performance benchmarks recorded | Done, sandbox only | Measured tables in `TEST_AND_MEASUREMENT.md`. Target host not measured (B-07) |
| Infrastructure cost policy updated | Done on this branch | §9, §11, §12, §13.1, §14.2, §16.3. Merge conflict with PR #6 expected |
| API contract synchronized | Done | 0.9.0. Export and docs checks clean. Android pin matches |
| Sprint 1 and Sprint 2 functionality preserved | Suite passes | Full backend suite includes Sprint 1 and 2 tests. Smoke script not run |
| CI green | Done (backend workflow) | `backend.yml` runs 51972640675 (push) and 51972642835 (pull_request) succeeded on `e93a8be`. No Android CI workflow exists in the repository |
| Sprint 3 report completed | Done | This document |
| Pull request created or updated | Done | https://github.com/TirthC27/ROVA/pull/7 |

**Items that do not block the code but block release or claims**

* Physical-device validation of every item in SPEC_V2 §25 is not performed. No background, GPS, Doze or battery
  behaviour is verified.
* Background location needs the Google Play declaration and disclosure review (B-36, B-29, B-13).
* The 18+ self-declaration is a placeholder, and the app-wide age range is undecided (B-37).
* Background contribution and associated boundaries need founder approval (B-38).

Sprint 4 is not started. Nothing has been merged, deployed or released.

---

## External blockers and approvals

These are not technical implementation tasks. None is closed. No record shows any of them done.

| ID | Item | Owner | Status |
|---|---|---|---|
| B-35 | Physical-device validation of SPEC_V2 §25 (`PHYSICAL_DEVICE_CHECKLIST.md`): screen-off monitoring, background operation, real entry and exit, intercity switching, battery saver, GPS drift, delayed geofence events, delayed heartbeat, internet interruption, permission revocation, battery consumption, app not open, poor connectivity, withdrawal and deletion on device | Owner, Kiro Local | **Not performed.** Needs a physical device and Kiro Local time |
| B-36 | Google Play background-location requirements: `ACCESS_BACKGROUND_LOCATION` declaration, the prominent in-app disclosure review, and the Data safety update | Founder | **Open.** The records hold no evidence of a filing or review |
| B-29 and B-13 | Disclosure text (`ROVA_LOCATION_DISCLOSURE_VERSION`) approval and legal review of the visit-based draft (`docs/LOCATION_DISCLOSURE_DRAFT.md`) | Owner, counsel | **Open.** Settings row stays hidden until a disclosure version is published |
| B-37 | 18+ self-declaration: wording is a placeholder. App-wide age range undecided (contract §11). DPDP review (§9 of `PRIVACY.md`) | Founder, counsel | **Open** |
| B-38 | Founder approval to reverse the foreground-only rule (ADR-A307, replaced for venue monitoring by ADR-A410), and to keep associated boundaries off | Founder | **Open** |
| B-07 | Hosting plan (Plan A AWS credits, not assumed, or Plan B). Fixes the priced rows for 10,000 and 100,000 users | Founder | **Open** |

Technical follow-ups, separate from the table above: the secret-rotation purge and runbook, the reverse-proxy
query-string configuration on the chosen host, the failed-withdrawal retry (not implemented), the removal of the old
coordinate client, the import of the implemented SQL in `bench_cell_query.py`, and the merge of the cost-policy update
with PR #6.
