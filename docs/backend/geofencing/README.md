# Geofencing and venue presence (Sprint 3)

Index of the Sprint 3 documentation. Each topic is documented once, in the file named below.

| Document | Covers |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Two-level monitoring, data flow, eligibility, boundary delivery, storage, concurrency, audit summary |
| [PRESENCE_HEARTBEAT.md](PRESENCE_HEARTBEAT.md) | Device states, timings, server outcomes, expiry, counting |
| [ANDROID.md](ANDROID.md) | Permissions, monitoring cycle, local polygon validation, battery, connectivity, app-not-open behaviour |
| [PRIVACY.md](PRIVACY.md) | Data collected and not collected, consent, age, advisory lock, retention, deletion, logging, open legal items |
| [PHYSICAL_DEVICE_CHECKLIST.md](PHYSICAL_DEVICE_CHECKLIST.md) | Device validation required by SPEC_V2 §25 (not performed) |
| [TEST_AND_MEASUREMENT.md](TEST_AND_MEASUREMENT.md) | Fixtures, regression commands, densest-cell benchmark, resource measurements |
| [SPRINT3_REPORT.md](SPRINT3_REPORT.md) | Consolidated Sprint 3 report: implementation, measured and projected results, verification, status, external blockers |

Status and blockers: [DEVELOPMENT_STATUS.md](../../DEVELOPMENT_STATUS.md) (section "Sprint 3: geofencing and venue presence").
Implementation is on `backend/sprint3-geofencing-heartbeat`. Physical-device validation is not performed.

## API contract (contract 0.9.0, additive over 0.8.0)

The authoritative schemas are in `contracts/openapi.yaml` with its `openapi.sha256`. `docs/backend/API_ROUTES.md` and
`docs/INTEGRATION_MATRIX.md` are regenerated and updated by the coordinator at contract freeze.

| Method and path | Operation | Auth | Limit | Purpose |
|---|---|---|---|---|
| `GET /api/v1/geofences?cell=g1:A:B` | `getGeofenceCell` | Public. No Authorization header from Android | 600 per hour per IP | Eligible venue boundaries in one 0.1° cell, with `ETag` |
| `POST /api/v1/crowds/presence` | `submitPresenceEvent` | User, location `granted`, `adult_confirmed` | 30 per hour per user | One `confirmed_presence` or `presence_heartbeat` |
| `GET /api/v1/crowds/presence?destination_id=` | `getCommunityPresence` | Public | 120 per hour per IP | Aggregated presence, with the threshold of 10 |
| `PUT /api/v1/me/location-authorization` | unchanged | User | | Adds optional `age_18_or_over`; response adds `adult_confirmed` |
| `POST /api/v1/crowds/observations` | unchanged, deprecated | User | | 503 `coordinate_observations_not_configured` unless the legacy flag is on |

Presence request body (`extra="forbid"`): `venue_id`, `event_id`, `boundary_version`, `event_type`,
`observation_window`, `accuracy_band`, `consent_generation` (0.12.0). Result statuses: `accepted`, `duplicate`, `too_soon`, `stale`, `superseded`.
Presence responses include `expires_at`, `next_heartbeat_seconds` (1800), `server_time` and `consent_generation`.

**Consent generation (0.12.0, migration 0014).** `LocationAuthorization.consent_generation` moves forward on each
withdrawal, including withdrawal of the 18+ declaration. A device stamps each event with the generation in force when
it made the observation and never updates it. Any other value than the current one is answered `stale`, so an event
made before a withdrawal cannot count after a new grant, whatever its timestamp says. An omitted value counts as 1:
an older client keeps working until its account withdraws once. Deploy the server before the app, because an older
server rejects the new field (422).

Error codes used by the new operations: `403 location_authorization_required`, `403 age_confirmation_required`,
`404`, `409 boundary_version_mismatch`, `422 observation_time_invalid`, `422 venue_not_eligible`, `422 validation_failed`,
`429`, and `503` (`geofences_not_configured`, `venue_presence_not_configured` while a route is disabled, and
`coordinate_observations_not_configured` for the legacy route). The exact error envelope is in `contracts/openapi.yaml`.
