# Android location behaviour for venue presence

> **Status: implemented (Android `00fc40b`, fix `da820b9`; contract 0.9.0, §10). Not device-tested.** Host tests
> (Kotlin unit tests with fake clients and fixture replay) and the debug APK builds pass. Nothing in this document is
> verified on a physical device or emulator. The checklist for that work is in
> [PHYSICAL_DEVICE_CHECKLIST.md](PHYSICAL_DEVICE_CHECKLIST.md) and is not performed (B-35).

## 1. Permissions and eligibility to monitor

Monitoring runs only when all of these hold:

1. Fine location granted. Approximate-only registers nothing, and the screen says "precise location needed".
2. Background location granted (`ACCESS_BACKGROUND_LOCATION`), requested separately after the disclosure. This reverses
   the foreground-only decision of ADR-A307 (ADR-A410).
3. Location authorization `granted` on the server and `adult_confirmed` (18+ self-declaration).

If any condition is missing, the device registers nothing, cancels its work and clears its state. Users who decline
keep every unrelated feature. Nothing is forced.

Withdrawal is checked at app start and resume and before every job. Withdrawal removes all geofences, cancels all
work, clears the state, the pending set and the upload queue. An in-app withdrawal also calls
`PUT /me/location-authorization` with `granted=false`.

**Withdrawal, target behaviour (directive 2026-12-26 §2).** An in-app withdrawal takes effect on the phone at once:
monitoring, heartbeat collection and pending presence uploads stop. The withdrawal is kept as a durable pending record
across app restarts. A WorkManager job sends `PUT /me/location-authorization` with `granted=false` when the network
returns, with bounded exponential backoff. Monitoring does not resume while the record is pending. The record belongs to
the account that made it and is never sent under another account's session. The server deletes the account's presence
rows when it processes the request, so the app must not say the server data is deleted while the request is pending.
This is the required behaviour of the section 2 change. Until that change is merged and verified, scenario S11 of
`PHYSICAL_DEVICE_CHECKLIST.md` is the check, and it is not performed (B-35).

## 2. Monitoring cycle

| Step | Trigger | Action |
|---|---|---|
| Region set-up | Start, resume, boot, package replace, `GEOFENCE_NOT_AVAILABLE`, origin moved more than 2 km while open | Register `rova:region` (5,000 m) at the current position. Select venues from cached cells and register them |
| Region EXIT | Native callback | Unique work `rova-presence-region`, KEEP, 60 s delay. Checks permissions, takes one bounded fix (age at most 60 s, accuracy at most 100 m), re-centres the region |
| Fast movement | Fix speed above 20 m/s | Remove venue geofences, keep the region at the fix, recheck in 15 min. After 12 fast rechecks, continue as normal |
| Downloads | Missing or expired cells | Only if cooldown (15 min), daily cap (100 requests, 304 included) and connectivity allow. Otherwise one deferred job `rova-presence-cells` (CONNECTED) |
| Venue ENTER | Native callback | One bounded check. Inside (polygon, holes respected, edge margin, accuracy) makes CANDIDATE, otherwise a bounded recheck |
| Dwell | Unique work at +240 s | A second inside fix at least 240 s after the first confirms presence |
| Venue EXIT | Native callback | Leave the venue. No location is uploaded |

Only the nearest 80 venues of the cached neighbourhood are monitored. In dense areas, venues beyond that set are not
monitored until the next region refresh.

## 3. Local polygon validation

* Input is the cached GeoJSON Polygon or MultiPolygon. Invalid or unparsable geometry is skipped and never registered.
* A fix is inside only if it is inside the outer ring, outside every hole, and at least its accuracy distance from every
  ring edge.
* Overlapping venues: the smallest containing polygon wins only if no other containing polygon is smaller than 1.5 times
  its area. Otherwise the fix is uncertain and no contribution is made.
* A fix inside the native circle but outside the polygon is not a visit (for example a hotel next to a beach).
* Fix rules for confirmation: age at most 60 s, accuracy at most 50 m, speed at most 5 m/s when reported, not a mock
  location. Accuracy at most 20 m gives the `high` band, otherwise `medium`.

Geometry, state and registration logic is pure Kotlin with an injectable clock and a fake `GeofencingClient`, so it
can run as host tests. Fixtures: `android/core/location/src/test/resources/geofencing/`.

## 4. Heartbeat and offline queue

See [PRESENCE_HEARTBEAT.md](PRESENCE_HEARTBEAT.md) for timings, states and result handling. In short:

* Each heartbeat is one unique one-time WorkManager job, scheduled after each local inside check. It is not a periodic
  job and not an exact alarm.
* The queue holds minimized payloads only (no coordinates), at most five items, one per venue. Upload uses one unique
  job with a network constraint and exponential backoff from 30 s. Expired items are dropped before every attempt.
* The queue is encrypted at rest (Tink AEAD through `core/security`) and excluded from backup.

## 5. Battery and background limits

* No continuous GPS. Fixes are one-shot and bounded, and only near a venue boundary or after a region exit.
* No foreground service, no exact alarms, no Firebase high-priority messages, no periodic location updates.
* The 30-minute heartbeat is a best-effort target. Doze, App Standby and battery optimisation can delay or skip it.
  Background fixes often fail the 60-second age rule, which leaves heartbeats skipped. The server accepts late
  heartbeats (see the expiry rules).
* A user who stays inside a venue circle past the last recheck before walking into the polygon is missed. This is a
  known limit.
* Force stop stops everything. Android does not deliver broadcasts or geofence callbacks to a force-stopped app. This
  is platform behaviour to confirm on a device. The app does not work around it.
* Battery consumption is not measured. Measure it on a physical device (checklist items on battery saver and battery
  use).

## 6. Poor connectivity and offline behaviour

* Boundary data comes from the local cache first. Cells are revalidated after 7 days (ETag) and usable offline for up to
  30 days. Cache holds at most 5,000 venues.
* No network with missing cells: register from cached cells, and mark coverage as unavailable for the missing cells.
  No boundary is guessed.
* 429 stores `Retry-After` and makes no request before it ends. 5xx gets one retry through the deferred job, never a loop.
* Presence uploads wait for the network. A 401 refreshes the session. A 403 purges the queue and stops monitoring.
  429 and 5xx keep the item until its expiry. See the result table in [PRESENCE_HEARTBEAT.md](PRESENCE_HEARTBEAT.md).

## 7. App not open

Monitoring runs without the app on screen only where Android delivers geofence callbacks and WorkManager jobs to a
background app with background location permission. Those callbacks are the basis of the design. Force stop, missing
permission, battery restrictions or vendor-specific killing stop them. Before any claim that monitoring works with
the app closed, physical-device validation must show it.

## 8. Intercity travel without opening ROVA

Expected sequence, from the contract's Mumbai to Goa scenario (`regional_switching.json`, R03):

1. The region EXIT callback fires after a drive of about 5 km from the last registration. The device takes one fix.
2. The device computes the new cell. If its neighbourhood is cached, it registers the new venues without a request.
3. If not, it downloads at most 9 cells, subject to the cooldown. Venues from the old region are removed by request id.
4. Venue geofences for the new region are registered. Total registrations stay at or below 81 (80 venues and 1 region).

Intermediate highway exits are not in the fixture. Their request volume is covered by the simulated workload
(`TEST_AND_MEASUREMENT.md`).

## 9. Permission rationale and disclosure

The disclosure (version id set by the owner, `ROVA_LOCATION_DISCLOSURE_VERSION`, empty in live until approved) must
explain background venue monitoring, local polygon validation, minimized submissions from eligible venues, coarse
region downloads, how to withdraw, and the 18+ declaration. The draft is in `docs/LOCATION_DISCLOSURE_DRAFT.md`. It is
not approved. Google Play background-location declaration and prominent disclosure review are external blockers
(see DEVELOPMENT_STATUS.md, "External blockers and approvals").

## 10. Implementation map and known code limits

| Concern | Location (`android/`) |
|---|---|
| Geometry: polygon, holes, multipolygon, overlap, accuracy rules | `core/location/.../geometry/` |
| State machine, regional switching, dwell, recheck and heartbeat jobs, offline queue, clock handling | `core/data/.../presence/` |
| Native geofence registration and receivers (boot, package replace, geofence, region) | `core/data/.../presence/` (Android adapters) and the app manifest |
| Cached cells (JSON files) and state (DataStore), both under `noBackupFilesDir` | `core/data/.../presence/` (no Room migration) |
| Privacy row in Settings: disclosure, 18+ self-declaration, background permission prompts | `app/` Settings > Privacy (hidden until the server publishes a disclosure version; B-29) |
| Tests: geometry | `core/location/src/test/kotlin/.../geometry/VenueShapeTest.kt` |
| Tests: engine, scheduler, fixture replay | `core/data/src/test/kotlin/.../presence/`: `PresenceEngineTest`, `PresenceSchedulerTest`, `PresenceFixtureTest` |

Known limits in the code:

* The old coordinate-upload client remains in the network layer with no caller. Removing it is a follow-up.
* The contract mentions `DemoBackendInterceptor` coverage, but that interceptor does not exist in the code.
* A geofence broadcast has 9 seconds to finish. An ENTER with no usable triggering location and a slow GPS fix can be
  missed.
* "App start" means the app is opened, not every background process start.
