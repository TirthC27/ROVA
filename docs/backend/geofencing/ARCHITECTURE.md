# Geofencing and presence architecture (Sprint 3)

> **Status: implemented on `backend/sprint3-geofencing-heartbeat`** (backend `d6d269d`, Android `00fc40b` with fix
> `da820b9`, integration `30a380b`). Contract 0.9.0 is frozen (`contracts/openapi.yaml`, additive over 0.8.0). Nothing
> here is verified on a physical Android device. Measured, simulated and projected figures are labelled in
> [TEST_AND_MEASUREMENT.md](TEST_AND_MEASUREMENT.md) and [SPRINT3_REPORT.md](SPRINT3_REPORT.md).

Scope: automatic detection of a consenting user inside an eligible destination boundary, and a minimized presence
observation for that venue. Not in scope: crowd predictions, BestTime changes, continuous tracking, route history,
new map or location providers, Kafka or Kubernetes, a separate geofencing database.

## 1. Two-level monitoring

| Level | Mechanism | What it decides | What it never does |
|---|---|---|---|
| 1. Region | One native circle of 5,000 m around the device's monitored position (`rova:region`). Fires EXIT only. | When the user has moved far enough to refresh the nearby venue set | Count anything. Upload coordinates |
| 2. Venue | Up to 80 native circles, one per eligible venue (`rova:v:<venue_id>:<version>`). ENTER and EXIT. Initial trigger ENTER. | When to take one bounded local fix | Confirm presence. A circle is a wake-up signal only |

The device never monitors all 1.2 million catalogue venues. It selects the eligible venues of its cached 3x3 cell
neighbourhood, nearest first (contract §10). The hard platform limit of 100 native geofences per app and device user
is kept by removing stale registrations before adding new ones.

Region identifiers are fixed 0.1° cells, `g1:{floor((lat+90)*10)}:{floor((lon+180)*10)}`. Cells are computed on the
device without any network call, and the server filters with the same expression. A cell request reveals only the
cell, which is about 11 km across (contract §2).

## 2. Data flow

```
Android                                             Backend (FastAPI + PostgreSQL/PostGIS)
-------                                             ----------------------------------------
Region EXIT (debounced 60 s)
  -> one bounded fix (no upload)
  -> cached cells? else GET /geofences?cell=  ----> eligible venues in the cell (no account, no log of cell)
  -> re-register venue + region geofences
Venue ENTER -> bounded fix, polygon check locally
  -> CANDIDATE -> second inside fix >= 240 s later
  -> CONFIRMED_INSIDE -> POST /crowds/presence --->  auth, consent, age, per-account lock, eligibility,
                                                    current record per account, dedupe, expiry
  -> ACTIVE_PRESENCE: heartbeat job ~30 min later
Venue EXIT / uncertain -> OUTSIDE (no upload)       No exit endpoint. Records expire after 45 min.
```

No raw coordinate, accuracy in metres, device identifier or route is sent. The request body has six fields
(contract §5).

## 3. Eligibility

One SQL predicate serves delivery and ingestion (contract §3):

* Active venue, `crowd_contribution_eligible`.
* Mapped boundary with high or medium confidence. Associated boundaries are off (`PRESENCE_ASSOCIATED_ENABLED=false`)
  because the importer attaches any named building outline to a venue on a name match.
* Valid geometry (`ST_IsValid`).
* Category and venue-id disable lists in configuration (no dashboard, no data edit, survives re-import).
* Monitoring circle at most 2,500 m. Juhu Beach needs 2,302 m, so the limit keeps it.

Point-only venues are never eligible. Accommodation and sensitive venues are excluded at import, and associated
outlines cannot be screened yet, so they stay off (follow-up in §8).

## 4. Boundary delivery

* `GET /api/v1/geofences?cell=g1:A:B` (public, no Authorization header, 600 per hour per IP).
* Geometry is sent unchanged when it has 64 vertices or fewer. Otherwise it is simplified with a 5 m tolerance and
  intersected with the original, so the simplified polygon cannot grow outward. The stored geometry is never modified.
* Monitoring circle: centroid, and radius = farthest vertex + 50 m, at least 100 m.
* `boundary_version = left(md5(ST_AsBinary(boundary)), 16)`. It changes only when the geometry changes.
* Strong ETag, `Cache-Control: public, max-age=86400`, `If-None-Match` returns 304.
* At most 1,000 venues per cell (`truncated=true` beyond that).

Measured on the restored catalogue (sandbox, measured): the densest mapped cell `g1:1388:1823` has 933 venues, 370 ms
SQL P50 (100 warm runs, index scan on `idx_destinations_location`), and a 1,028 kB uncompressed HTTP response (about
252 kB gzipped). The 700 kB recorded in Stage B is the GeoJSON geometry alone. The Goa reference cell `g1:1055:2537`
returns 25 venues in 26 kB, with 7 ms SQL P50. The Mumbai reference cells return 100 to 149 venues in 65 to 96 kB, with
10 ms and 242 ms SQL P50. The full table is in [TEST_AND_MEASUREMENT.md](TEST_AND_MEASUREMENT.md) §4.
The response is not compressed by the app, and a 304 costs the same server time as a 200 (the body is built before the
ETag check). Both are open items for a host decision.

## 5. Presence storage

* `sensitive.venue_presence`: one row per contributor (primary key = keyed hash of the account). Holds the venue,
  `confirmed_at`, `expires_at` and an accuracy band. One account counts at one venue at a time.
* `sensitive.presence_events`: event hashes only, kept 48 hours, for replay and duplicate detection.
* The existing `sensitive.crowd_observations` window table is not reused for presence. It counts one row per user,
  venue and 15-minute window, and a heartbeat cannot update such a row (audit §14.3). Presence never writes
  `crowd_aggregates` or `crowd_conditions`.

Migration `0012` (contract §8) adds `user_consents.age_confirmed` and the two tables above. It changes no venue
data and keeps canonical venue IDs.

## 6. Concurrency

Presence ingestion, consent withdrawal and account deletion take the same per-account transaction-level advisory
lock, `pg_advisory_xact_lock(0x524F5650, key)`, where the key is derived from the account id with SHA-256 and does not
depend on the contributor secret. The lock is taken before authorization and the adult check. Isolation is READ
COMMITTED. So either ingestion commits first and the purge removes its rows, or the purge commits first and
ingestion refuses with 403. Two-connection tests cover both orders (acceptance AC-16a to AC-16d, contract §12).
No Redis or distributed lock is used. Correctness does not depend on Redis.

## 7. Audit summary (Stage 1, condensed)

Full findings: `.kiro/tasks/sprint3-geofencing/audit.md` (not in git). Result:

| Area | Finding | Decision |
|---|---|---|
| Android location | Foreground only. `play-services-location` is already a dependency. No geofence, boot or background-work receiver | Add registrar, boot receiver and background permission (ADR-A410) |
| Background work | `WorkManagerSyncScheduler`, `UserDataSyncWorker` and `SyncTriggers` are reusable | Reuse the one-time unique-work pattern. No periodic presence worker, no foreground service |
| Crowd contribution | `POST /crowds/observations` accepts coordinates and matches a circle. The Android raw-fix submit has no caller | Keep the route, deprecated and off by default. Retire the raw-fix client path |
| Aggregation | Window table, `uq_obs_dedupe`, threshold 5, publication on by default | Threshold 10. ROVA estimates stay unpublished by default. Presence has its own current-record table |
| Consent and deletion | Account deletion does not purge retained observations | Deletion calls the purge first, under the account lock |
| Venue schema | `boundary_type`, `boundary_confidence`, `crowd_contribution_eligible` and `boundary_updated_at` exist. No bulk boundary endpoint | Add `GET /geofences`, reuse the simplification pattern and `parse_bbox` |
| Catalogue | Restored from `ROVA-DEV-DATA` (`catalogue-2026-12-26`), 1,199,311 active venues, migration 0011 | No re-import. Canonical IDs unchanged |

## 8. Known limits and follow-up

* Associated boundaries: the import attaches outlines by name, so a point attraction can inherit a hotel outline. A
  re-import that screens outlines against the `exclude:` rules is needed before enabling them (follow-up, not Sprint 3).
* The catalogue has no accommodation category. Accommodation exclusion is tested with a synthetic fixture.
* Presence is a client claim. The server does not verify physical location (see [PRIVACY.md](PRIVACY.md)).
* WorkManager and geofence callbacks are best effort. See [PRESENCE_HEARTBEAT.md](PRESENCE_HEARTBEAT.md) and
  [ANDROID.md](ANDROID.md).
