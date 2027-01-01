# Current location architecture

Agent D, audit date 2026-12-31 (sandbox clock). Base: `main` at `63bcb0e`. Nothing was changed, and no device, database, provider API or real user location was used. Evidence classes follow section 24 of the task brief.

Path prefixes: `BE/` = `backend/app/`; `AL/` = `android/core/location/src/main/kotlin/com/rova/core/location/`; `AP/` = `android/core/data/src/main/kotlin/com/rova/core/data/presence/`; `AF/` = `android/feature/`.

## 1. Summary

ROVA has two separate location paths.

1. **Foreground discovery.** One-shot fix, rounded to 3 decimals, sent as `lat`/`lon`, answered by PostGIS radius queries from each venue's representative point. It works.
2. **Opt-in background venue presence.** Native circular geofences wake the phone, the phone checks the polygon itself, and the server receives a venue id and a rounded time with no coordinates. It is implemented end to end but has never run on a physical device (`docs/BLOCKERS.md:142`, B-35), and **nothing consumes what it produces** (section 4).

## 2. Trace

| Stage | What happens | Evidence (STATICALLY VERIFIED) |
|---|---|---|
| Permissions | `ACCESS_COARSE_LOCATION`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `RECEIVE_BOOT_COMPLETED` | `android/core/location/src/main/AndroidManifest.xml:9-11`, `android/core/data/src/main/AndroidManifest.xml:5-17` |
| Permission state | NotAsked, Granted(precise), Denied, PermanentlyDenied, Revoked; only four flags stored | `AL/permission/AndroidLocationPermissionController.kt`, `PermissionStateStore.kt` |
| Provider | Fused first (60 % of the timeout), platform GPS/network fallback; cached fix at most 60 s old; high accuracy if precise, balanced if approximate | `AL/DeviceLocationProvider.kt:37-63,100`; `AL/device/FusedLocationFixSource.kt:76-80` |
| App model | `LocationFix` (Available, PermissionMissing, ServicesDisabled, Unavailable); `AreaSelection` (None, DeviceLocation, Manual); coordinates redacted in `toString()` | `AL/Location.kt`, `android/core/model/src/main/kotlin/com/rova/core/model/Common.kt:107-117` |
| Discovery request | Rounded to 3 decimals (about 110 m) | `android/core/network/src/main/kotlin/com/rova/core/network/mapper/CommonMappers.kt:189-210` |
| Verification requests | Footprint and Local Awareness posts send the unrounded fix; the server does not store it | same file line 183; `BE/domains/engagement/schemas.py:33` |
| Geofence data | Device asks for 0.1 degree cells (`GET /geofences?cell=`), public, no token; server returns eligible polygons plus a monitoring circle | `BE/domains/discovery/geofences.py:31-111`, `router.py:266` |
| Geofence evaluation | Up to 80 venue circles plus one 5 km region circle; polygon test, accuracy and overlap rules on the device | `AP/PresenceEngine.kt:262,471`; `AP/PresenceModels.kt:83-87`; `AL/geometry/VenueShape.kt:151-163` |
| Backend request | `POST /crowds/presence`: venue id, event id, boundary version, event type, 5-minute window, accuracy band; unknown fields rejected | `BE/domains/crowds/schemas.py:94-111` |
| PostGIS | Eligibility predicate and boundary version re-checked; no device position exists to evaluate | `BE/domains/crowds/presence.py:56-64`, `geofences.py:31-52` |
| Aggregation | One expiring row per account; banded distinct count, minimum 10 | `presence.py:100-151` |
| Crowd consumption | **None** | section 4 |

## 3. Capability checklist

| Capability | State | Notes |
|---|---|---|
| Foreground location | Yes | |
| Approximate location | Yes, discovery only | Presence requires fine + background (`AP/PresenceAndroid.kt:126-127`). Coarse distances are shown without an "approximate" qualifier (LOC-010) |
| Precise location | Yes | |
| Manual location selection | Yes | Place search stores a manual area (`AF/search/.../SearchViewModel.kt:141-143`) |
| Current user coordinates | In memory and in requests; not persisted by the app or the server | |
| Nearby discovery | Yes | Radius from the representative point; explore default 25 km, Quiet Nearby 15 km (`BE/domains/discovery/router.py`, `crowds/router.py:431-440`) |
| Destination proximity | Straight-line `ST_Distance` from a point, not to the boundary and not by road | `BE/core/geo.py`, `discovery/service.py:416-437` |
| Geofence entry | Yes (native circle, then polygon) | |
| Geofence exit | Local only | The server is never told; the record expires |
| Dwell detection | Yes | Two samples at least 240 s apart, not a continuous observation (`AP/PresenceEngine.kt:306-329`) |
| Venue presence | Implemented, opt-in | Unverified on devices |
| Presence expiration | Yes | 45 minutes after the last accepted confirmation (`presence.py:105`, `config.py:92-93`) |
| Anonymous or pseudonymous aggregation | Pseudonymous; public display off by default | `config.py:102` |
| Permission refusal | Yes | Discovery asks the user to choose an area (`AF/explore/.../ExploreViewModel.kt:194,265`) |
| GPS unavailable | Partial | Discovery shows the same "choose area" state as refusal; only posting flows distinguish services off, unavailable and low accuracy |
| Background restrictions | Partial | Boot, package replace and `GEOFENCE_NOT_AVAILABLE` re-register; Doze and vendor limits are not measured |
| Battery-efficient collection | Designed for it, unmeasured | `BATTERY_AND_PRIVACY_AUDIT.md` |

## 4. The consumption gap (LOC-001)

- `presence.py:3-4` states that presence never writes `crowd_aggregates` or `crowd_conditions`, and no other code reads `VenuePresence` except `community()`, the consent purge and secret rotation. STATICALLY VERIFIED.
- `community()` returns `display_disabled` unless `presence_public_enabled` is set; the default is `False` (`presence.py:128`, `config.py:102`).
- `refresh_conditions` builds conditions only from `CrowdSourceReading` (operator feed) and `CrowdAggregate`, which is aggregated from `CrowdObservation` (`BE/domains/crowds/engine.py:106-265`).
- `CrowdObservation` is filled by the legacy coordinate endpoint, disabled by default (`router.py:86`, `config.py:79`), and by the demo simulator. No Android code calls that endpoint.

**Consequence:** in a default live configuration, ROVA's first-party location system contributes no crowd signal to any screen. The intended role "aggregated first-party presence signals" (brief section 4A) is stored but not used.

## 5. Other inconsistencies

- Onboarding shows "With your consent, location data helps estimate crowds" but offers no consent control. The strings describing that consent are unreferenced, and `setCrowdContribution` has no caller in the UI and sends version `pending-b13`, which the server would reject unless configured to that exact value (`AF/setup/.../SetupPermissionsViewModel.kt:29,91`; `BE/domains/users/location.py` `set_authorization`). The only reachable grant is Settings, Privacy, "Venue visit detection" (`AF/settings/.../PrivacyScreen.kt:143-210`), and it appears only when the server publishes a disclosure version, which live mode does not yet have (B-13).
- `AL/Location.kt:7` says ROVA never requests background location. The manifest and `PrivacyScreen.kt:195` do.

## 6. Branches

- `fix/sprint4-5-validation-defects` (PR #11, inherited by #13 to #15) adds a consent generation so an event queued before a withdrawal can never count after a new grant (`presence.py`, `location.py`, `PresenceEngine.kt`, migration `0014`). `main` does not have it (LOC-012).
- `backend/perf-batch3` adds no other location or geofencing change relevant here (`git diff --stat` on `geo.py`, `geofences.py`, `presence.py`, `core/location`).
- `backend/sprint3-geofencing-heartbeat` is fully contained in `main`.

## 7. Checks run

| Command | Result |
|---|---|
| `python3 scripts/geofencing_measure/check_fixtures.py --mirror ../android/core/location/src/test/resources/geofencing` (stdlib only, no network or database) | `{"checks": 920, "failures": 0}` (VERIFIED). This checks the fixtures and a replay of the rules, not the Kotlin or server code |
| Offline geometry calculations on the Phase 0 catalogue extract (`.agents/tasks/rova-regional-destination-audit/agent-d/*.py`) | Figures in the other files (ESTIMATED) |

Not run: backend pytest (needs PostgreSQL, unavailable) and Android tests (`ANDROID_HOME` unset). Android official documentation was reachable.
