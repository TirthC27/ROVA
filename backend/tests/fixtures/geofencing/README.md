# Sprint 3 geofencing fixtures

Deterministic test data for SPEC_V2 §24 (geometry, regional switching, heartbeat, workload). Every file is
synthetic. Coordinates are test points chosen by the author, or public city and venue centres from
`contract.md` §2 (restored catalogue). No recorded device location is included.

| File | Covers | Loaded by |
|---|---|---|
| `venue_geometry.json` | 15 venue geometry cases (§24 "Venue geometry tests") | Python: `loader.load`; Kotlin: `GeoPolygonTest`, `VisitDetectorTest` |
| `presence_heartbeat.json` | 21 timed heartbeat timelines (§24 "Heartbeat tests") with server outcomes | Python: backend presence tests against PostGIS; Kotlin: state machine tests with a fake clock |
| `regional_switching.json` | 10 regional scenarios (§24 "Regional switching tests") with cell requests and registrations | Python: registrar/cell fetch tests; Kotlin: `GeofenceRegistrarTest` with a fake client |
| `workload.json` | §23 workload: baseline and four variants, price inputs, measured inputs | `backend/scripts/geofencing_measure/run.py` |

The Kotlin copies live in `android/core/location/src/test/resources/geofencing/`. They must stay byte-identical to
these files. `backend/scripts/geofencing_measure/check_fixtures.py --mirror <dir>` checks this.

## Validation

```
cd backend
python3 scripts/geofencing_measure/check_fixtures.py --mirror ../android/core/location/src/test/resources/geofencing
```

The checker recomputes, without a database:

* Geometry labels, reasons, containment, dwell confirmation and monitoring-circle coverage, using a local
  equirectangular projection and the rules in `venue_geometry.json` `rules`.
* The contract 0.9.0 presence ingestion rules (`contract.md` §5 steps 1-8) replayed for each timeline.
* Cell identifiers (`g1:{floor((lat+90)*10)}:{floor((lon+180)*10)}`) and the 3x3 neighbourhood sizes.
* §23 arithmetic (users × 6 visits × 4 submissions = 2,400 at 100 users, and so on).
* Privacy: presence event payloads contain only the contract fields.

## Conventions

* Times are seconds after `time_origin_utc` (`2026-12-26T10:00:00Z`). `observation_window_s` is an offset too and is
  always a multiple of 300.
* `venue` in an event is a symbolic key. Map it to `venues[key].venue_id`.
* `boundary_version` `@current` means the venue's current version. The test builder computes the real value from
  PostGIS (`left(md5(ST_AsBinary(boundary)), 16)`) for real rows. `@stale` is a version that no longer matches.
  Android tests use any different 16-hex string.
* `event_id` values are deterministic UUIDs. A retry reuses the same id.
* `contributors` gives consent per contributor. Presence steps use contributor `A` unless stated.
* `device` is a fixture label (`phone-1`, `phone-2`). It never appears in a server payload.

## Geometry labels

Labels: `inside`, `outside`, `uncertain`, `stale`, `ineligible`. Reasons are listed in `venue_geometry.json`
`reasons`. Evaluation order: stale, mock, speed, accuracy, eligibility, then geometry (hole, edge margin, overlap).
A case is confirmed only when two `inside` fixes for the same venue are at least 240 s apart.

## Heartbeat step actions

| Action | Meaning |
|---|---|
| `fix` | Device-local inside check (`inside` true, false, or null with a reason) |
| `send` / `flush` | Server call. `flush` is an upload from the offline queue |
| `queue` | Event stored offline, no server call |
| `drop` | Device discards expired queued events |
| `observe` | Server state read at `venue` (distinct contributors, presence rows) |
| `consent` | Consent change. `granted=false` deletes the contributor's rows (in-app withdrawal) |
| `permission`, `network`, `restart`, `job`, `refetch` | Device lifecycle events with local expectations only |

Server status strings: `accepted`, `duplicate`, `too_soon`, `stale`, `superseded`,
`http_409:boundary_version_mismatch`, `http_403:location_authorization_required`,
`http_422:observation_time_invalid`, `http_422:venue_not_eligible`.

## Regional scenario fields

`events` are `location_fix` (with `cell`, which the checker verifies) and `region_exit` (`occurred_at_s`,
`delivered_at_s`). `expect` holds request counts (`cell_requests_total`, `download_cycles`), debounced work runs,
registration bounds and coverage. Request counts follow contract §2: only cells intersecting a 7.5 km circle
around the position are requested (often fewer than the 9 of a full 3x3 block). `cell_catalogue` values come from `contract.md` §2, except
`TODO-SPRINT3-FILL` entries. Do not assert exact venue counts for those cells.
