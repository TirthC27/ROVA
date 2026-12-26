# Sprint 3 report: automatic venue presence and geofencing

Branch `backend/sprint3-geofencing-heartbeat`. Specification: `SPEC_V2.md` and the Stage B close-out directive.
Contract 0.9.0, frozen on 2026-12-26 (commit `4d74439`, `contracts/openapi.sha256` = `55ac846d…ac28`).

**Technical closure (2026-12-26).** [§ Technical closure](#technical-closure-2026-12-26) records what changed after the
first version of this report, the verification results on the integrated branch and the remaining issues. Where an
older figure differs, the closure section is current.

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
* The old coordinate-upload client in the Android app was removed at the technical closure.
* Integration added the three missing contract 0.8.0 items in the Android network layer (typical week, `fetch`,
  provider fields) because the Android suite failed without them. The UI is unchanged.
* The smoke script expects 503 from the old coordinate route. The smoke script was not run during implementation; it passed in the final verification (see Verification).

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
* A withdrawal that cannot reach the server is stored per account and retried by WorkManager until the server confirms
  it (technical closure). The server keeps the consent as granted until then, and records expire within 45 minutes.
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

**Open privacy items.** The reverse-proxy query-string rule is a deployment requirement, not confirmed, because no host
is chosen (B-07). The 18+ wording and the disclosure text need owner and legal approval (B-29, B-37). Secret rotation
has a documented procedure (`SECRET_ROTATION.md`); no production secret was rotated.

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

These are the figures before the technical closure. The cell response is now gzip-compressed and a 304 no longer builds
the body (see Technical closure).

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

**CI.** Recorded on the PR for the head before the closure. See Technical closure for the current state.

**Remaining blockers.** See Technical closure, "Remaining issues".

### Densest-cell query results

The pre-closure timings that stood here are superseded by `TEST_AND_MEASUREMENT.md` §4, which the committed script
reproduces.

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

## Technical closure (2026-12-26)

### Changes by directive section

| § | Change | Commits |
|---|---|---|
| 1 Approvals | Decisions recorded in ADR-B033 and ADR-A410, blockers B-36 to B-38 (all still open), `DEVELOPMENT_STATUS.md` and `PRIVACY.md` | `49f6171` |
| 2 Offline withdrawal | Android stores the withdrawal per account and a unique WorkManager job (network constraint, exponential backoff from 30 s, WorkManager's 5-hour cap) sends it until the server confirms. It is sent only with that account's token. Monitoring stays off while it is pending, and the privacy screen says the server is not yet updated. The server treats a repeat as a no-op | `4b47bdc`, `2e2c082` |
| 3 Secret rotation | Migration `0013` stores a fingerprint of the secret in use. A process with another secret gets 503 on writes; its withdrawals and deletions remove every transient record. `scripts/rotate_contributor_secret.py` purges and registers in one transaction under an exclusive lock. Runbook: `SECRET_ROTATION.md`. Tested with synthetic secrets only | `2e2c082` |
| 4 Legacy coordinates | Android upload path, DTOs, mapper and models removed. Server route kept, deprecated and off (decision below). Tests assert that heartbeats carry no coordinates | `4b47bdc`, `2e2c082` |
| 5 Cell responses | gzip on this route, a per-process cache checked against the cell's row versions on every request, 304 without rebuilding, radius measured over convex hull vertices | `7355a55` |
| 6 Reproducible benchmarks | `bench_cell_query.py` imports the production query and serializer. The stale SQL copy is gone. Commands, configuration, indexes and plans are in `TEST_AND_MEASUREMENT.md` §4 | `7355a55` |
| 7 Cost projections | `INFRASTRUCTURE_COST_POLICY.md` §14.3 and §16.4 | `abb9ac6` |
| 8 PR #6 | Reconciled (below) | `3bdddfc` |
| 9 Device plan and Play drafts | `PHYSICAL_DEVICE_CHECKLIST.md` and `PLAY_DECLARATIONS_DRAFT.md`. Nothing on a device was run | `aab77ba` |
| 12 Lint | Android lint reported 5 errors in `backup_rules.xml`, a file unchanged since the scaffold. The redundant excludes were removed. What is backed up does not change | integration commit |

Contract stays **0.9.0**, SHA-256 `55ac846d…ac28`. No file under `contracts/` changed during the closure.

### Benchmarks before and after (measured, sandbox, one API worker)

| Cell | Venues | Bytes sent before → after | 10 clients, 200 gzip, P50/P95/P99 ms, before | after |
|---|---:|---|---|---|
| Goa | 25 | 25,988 → 7,292 | 31.9 / 77.3 / 135 | 11.2 / 53.7 / 127 |
| Mumbai | 100 | 65,103 → 15,929 | 51.0 / 152 / 168 | 10.0 / 31.9 / 60.4 |
| Mumbai 2 | 149 | 95,531 → 23,354 | 476 / 698 / 763 | 10.6 / 27.9 / 38.2 |
| Densest | 933 | 1,028,403 → 253,532 (75.3 % less; target 60 %) | 1,515 / 1,934 / 2,166 | 24.4 / 36.5 / 42.6 |
| Melbourne | 345 | 314,078 → 73,855 | 324 / 468 / 601 | 15.5 / 30.4 / 40.7 |
| Berlin | 227 | 254,943 → 65,069 | 315 / 463 / 491 | 19.1 / 31.3 / 35.2 |
| Rural France | 4 | 7,260 → 2,360 | 19.4 / 26.6 / 32.2 | 10.8 / 38.1 / 54.0 |

"After" latencies are warm response-cache hits. A cache miss costs the query and build: the densest cell took 434 ms on a
cold first request (607 ms before). Full results, 1 and 50 clients, 304s, CPU, cold cache and plans are in
`TEST_AND_MEASUREMENT.md` §4. The script was run again on the integrated branch: payload sizes are identical and the
latencies agree (densest, 10 clients, gzip: P50 24.9, P95 35.9, P99 40.6 ms).

### Legacy coordinate route: kept, deprecated, off

`POST /api/v1/crowds/observations` returns 503 unless `ROVA_LEGACY_COORDINATE_OBSERVATIONS_ENABLED=true`. Evidence: the
only release, `v0.1.0`, contains the client call but no production caller of it; no file under `deploy/` sets the flag;
the path is part of frozen contract 0.9.0, so removing it is a breaking change with no privacy gain while it is off.
The geofence presence path is therefore the only enabled automatic contribution. Remove the route in the next breaking
contract version.

### PR #6

PR #6 (catalogue backup, head `c8f10a1`) was open and unmerged when checked. Its documentation, including the verified
backup records, is copied onto this branch, and both sides of the cost policy are kept. `git merge-tree` gave the same
clean tree in either merge order on `aab77ba`. PR #6 changes no contract, application or test file. Its
`restore_catalogue.sh`, `publish_catalogue_baseline.sh` and steering change arrive with PR #6 itself.

### Cost-policy headline (planning estimates, not quotes)

| MAU | Plan A before credits, USD/month | Plan B, cash, USD/month |
|---:|---|---|
| 100 and 1,000 | 56.05 to 56.54 | 69.50 (about 46 at the constrained floor) |
| 10,000 | 101.45 to 101.94 | 69.60 |
| 100,000 | 314.90 to 331.67 | 188.86 |

Plan A after credits is $0 cash only while a credit balance covers it; no credit is assumed. Sprint 3 is allocated 7.8 to
13.6 % of host compute and forces no host step at any tier. Assumptions and sources: cost policy §14.3. Nothing was
provisioned and nothing was charged.

### Verification on the integrated branch

| Check | Result |
|---|---|
| Targeted backend: privacy (withdrawal, rotation), presence, presence integration, geofences, location authorization, crowds, contract | 82 passed |
| Full backend suite, restored-catalogue tests enabled (includes Sprint 1 and 2 tests) | 475 passed, 0 failed, 2 perf/live deselected |
| `ruff check app tests scripts migrations` | Clean |
| `export_openapi.py --check`, `gen_api_docs.py --check`, `openapi.sha256` | Clean, hash matches |
| Migrations on a scratch database: upgrade, downgrade to base, upgrade, `alembic check` | Passed, head `0013` |
| Android unit tests (demo and live), `verifyContractPin`, `verifyExcludedFeatures`, `verifyRoborazziDebug` | 826 tests, 0 failed, 3 skipped (pre-existing, `core/maps`) |
| `assembleDemoDebug`, `assembleLiveDebug` | Both APKs built |
| `:app:lintDemoDebug`, `:app:lintLiveDebug` | 0 errors, 11 warnings (mostly newer dependency versions) |
| `bench_cell_query.py` | Reproduced (above) |
| `scripts/smoke_demo_http.sh` | Not run |
| Emulator or physical device | Not run |

CI for the final head is checked after the push, by a later step. This report does not claim it. The repository has no
Android CI workflow.

#### Final verification (2026-12-26, head `8af18d2`)

The two "Not run" smoke rows above describe earlier stages.

* `scripts/smoke_demo_http.sh`: 10 of 10 checks passed against an isolated demo database with simulated providers.
  The ranged map download used a synthetic published package (200,000 random bytes, local storage) registered for the
  seeded South Goa region. It tests the manifest, signed URL and `206` range response. It does not test real PMTiles
  content or the `--with-maps` build, which downloads external basemaps and was not run.
* The development database `rova` was upgraded from `0012` to `0013`. It holds 1,199,311 active venues, and the
  fingerprint of their IDs was the same before and after.

### Final review of the closure

The focused review (directive §10) requested one change. The foreground disclosure draft said that turning location off
in Android settings removes the server visit record when the phone reconnects, but the app makes no such call. The draft
and its app rules now say that the record expires within 45 minutes and that in-app withdrawal removes it sooner. The fix
changes documentation only, so no test suite or APK build was rerun.

### Remaining issues

#### 1. Technical implementation

No open item blocks this sprint's scope. Known limits:

* The legacy coordinate route stays in the contract, off, until the next breaking version.
* The cell cache is per process, and concurrent misses for one cell are not merged.
* A withdrawal made while signed out of that account waits until the same account signs in on the device. If the app is
  uninstalled or its data cleared first, the pending withdrawal is lost, and the server keeps the consent as granted
  (presence records still expire within 45 minutes).
* The reverse proxy must not log the cell query string. This is set when a host exists.
* Revoking the location permission in Android settings stops monitoring on the phone but is not reported to the server.
  The server keeps the consent as granted until the user withdraws in the app; presence records expire within 45 minutes.

#### 2. Physical-device verification

Nothing was run on a device (B-35): geofence callbacks, screen-off and background behaviour, removal from recents, force
stop, reboot, Doze and battery savers, heartbeat timing, intercity switching, offline withdrawal and synchronization,
permission revocation, account switching, GPS accuracy and battery use. Plan: `PHYSICAL_DEVICE_CHECKLIST.md`.

#### 3. External founder, legal, Google Play and deployment approvals

| ID | Item | Owner | Status |
|---|---|---|---|
| B-36 | Google Play background-location declaration, prominent disclosure review, Data safety update (drafts only) | Founder | Open |
| B-29, B-13 | Disclosure text approval and legal review | Owner, counsel | Open |
| B-37 | 18+ self-declaration wording, adult threshold, users aged 13 to 17 under India's DPDP Act. The declaration is not age verification | Founder, counsel | Open |
| B-38 | Founder sign-off for background release | Founder | Open |
| B-07 | Hosting plan and deployment. No production host exists | Founder | Open |
| — | Merging PR #7 (PR #6 is merged, `45f1f3a`) | Founder | Open until the PR #7 merge is recorded |
| — | Credential rotation before production | Owner | Open (`SECRET_ROTATION.md`) |

Sprint 4 is not started. Nothing is deployed or publicly released. Sprint 3 is not production-ready until gates 1 to 8 close.

### Status and release gates (2026-12-26)

Sprint 3 is **technically complete**. The implementation, the backend and Android test suites, the migration check, the
contract checks and the measurements listed above support that status. Eight release gates stay open. Each one must close
before production or public release, and none is closed by this report:

1. Physical-device verification (B-35). Not performed. The copy-pastable Kiro Local prompt is
   `KIRO_LOCAL_DEVICE_TEST_PROMPT.md`, derived from `PHYSICAL_DEVICE_CHECKLIST.md`.
2. Google Play background-location declaration (B-36).
3. Data safety review (B-36).
4. Privacy disclosure approval and legal review (B-29, B-13).
5. Adults-only contribution eligibility and age-assurance review (B-37).
6. Production background-monitoring authorization (B-38).
7. Hosting selection (B-07).
8. Credential rotation before production (`SECRET_ROTATION.md`; no blocker ID yet).

**Age policy.** The general application age range stays at 13 or over. Automatic background contributions are restricted to
adults through `age_18_or_over` (`adult_confirmed`). That restriction is subject to final release approval (gate 5). The
declaration is a self-statement and not age verification.

PR #6 is merged into `main` (`45f1f3a`). PR #7 is synchronized with that `main` (`6f43c55`). The PR #7 merge and its final
CI are recorded in `.kiro/tasks/sprint3-geofencing/merge-results.md`.
