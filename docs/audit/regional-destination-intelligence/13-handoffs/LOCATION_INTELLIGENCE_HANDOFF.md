# Handoff: background location dependencies (for the future location intelligence workflow)

Self-contained. Prepared 2026-12-31 on `main` at `63bcb0e` by static reading of source. No device, emulator or build
was run. **Nothing has been removed or changed.** The founder has decided that background location must not be
removed automatically. This document records what depends on it so that a later, explicit decision can be made.

The findings of `04-location/` (LOC-001 to LOC-014) stand unchanged. This handoff adds the dependency map.

## 1. What background location is used for

One feature only: **opt-in venue presence detection** ("venue detection"). The manifest states this directly:
"The map and nearby features use location in the foreground only (ADR-A307). Background location is used only for
opt-in venue presence detection" (`android/core/location/src/main/AndroidManifest.xml:3-5`). STATICALLY VERIFIED.

| Item | Where | Evidence class |
|---|---|---|
| Permission declared | `android/core/location/src/main/AndroidManifest.xml:11` (`ACCESS_BACKGROUND_LOCATION`, with coarse and fine at 9-10) | STATICALLY VERIFIED |
| Boot and update re-registration | `android/core/data/src/main/AndroidManifest.xml:5-17` (`RECEIVE_BOOT_COMPLETED`, `PresenceGeofenceReceiver`, `PresenceBootReceiver`); `PresenceReceivers.kt:35`, `:54` | STATICALLY VERIFIED |
| Gate: monitoring needs fine **and** background | `android/core/data/src/main/kotlin/com/rova/core/data/presence/PresenceAndroid.kt:126-127` (background required on API 29+; minSdk is 33, `android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/RovaBuild.kt:18`, so it is always required) | STATICALLY VERIFIED |
| Where the user is asked | `android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyScreen.kt:191-209` (disclosure dialog, then precise, then background as a separate request); `:253-254` | STATICALLY VERIFIED |
| Stale comment | `android/core/location/src/main/kotlin/com/rova/core/location/Location.kt:7` says ROVA never requests background location; the manifest and Privacy screen do | STATICALLY VERIFIED |

## 2. Features that depend on background location

| # | Feature | What it does | Depends how | Visible to users today? |
|---|---|---|---|---|
| F1 | Native venue geofences | Registers circles around nearby venues and a region fence; woken on enter/exit | `PresenceAndroid.kt:44`, `:75-76`; `PresenceEngine.kt:183-216` | No (background mechanism) |
| F2 | On-device visit confirmation | On enter, one high-accuracy fix, polygon check on the phone, then a dwell check | `PresenceAndroid.kt:103-124`; `PresenceEngine.kt:259`, `:306` (`runDwell`) | No |
| F3 | Rechecks and heartbeat | Re-confirms a visit while the user stays, and lets the record lapse on exit | `PresenceEngine.kt:338` (`runHeartbeat`), `:378` (`runRecheck`); WorkManager one-time jobs `PresenceAndroid.kt:133-161` | No |
| F4 | Region refresh and geofence cell download | Downloads public venue boundaries for the area and re-registers fences | `PresenceEngine.kt:412` (`runRegion`); `GET /api/v1/geofences` (`android/core/network/src/main/kotlin/com/rova/core/network/service/Services.kt:283`) | No |
| F5 | Presence upload | Sends venue id, rounded time window and accuracy band, with no coordinates | `PresenceEngine.kt:658` (`runUpload`); `POST /api/v1/crowds/presence` (`Services.kt:292`; backend `backend/app/domains/crowds/router.py:95-112`) | No |
| F6 | "Recent activity from participating ROVA users" line | Shows a banded count (10–24, 25–99, 100 or more) in the Crowd Insights sheet | Reads `GET /api/v1/crowds/presence` (`Services.kt:295`; `android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt:88-89`); UI `android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/CrowdInsightsSheet.kt:134`, `:145-149`; strings `feature/quietnearby/src/main/res/values/strings.xml:63-66` | **No by default.** The backend returns `insufficient_data` unless `presence_public_enabled` is true (`backend/app/core/config.py:102`, default False; `backend/app/domains/crowds/presence.py:120-130`) and a cohort of at least 10 is reached (LOC-011) |
| F7 | Venue detection consent and withdrawal | Privacy-screen toggle, 18+ declaration, withdrawal that purges local and server data | `VenuePresence.kt:40-65`; `ConsentWithdrawals.kt:189-199`; `PrivacyViewModel.kt:66` | Yes, in Settings > Privacy only |
| F8 | Backend presence store | One current, expiring record per account; purge task | `backend/app/domains/crowds/presence.py:1-6`, `:88-157`; `backend/app/workers/tasks.py:45` | No |

## 3. Features that do not depend on background location

These use foreground location, a manual area, or no location. Removing background location would not affect them
(STATICALLY VERIFIED by the manifest statement and the request sites below; not device-tested).

| Feature | Evidence |
|---|---|
| Map, nearby discovery, Explore, search, manual area selection | Manifest `:3-5`; `android/core/maps/src/main/kotlin/com/rova/core/maps/ui/RovaMap.kt:397` requests fine/coarse only |
| Quiet Nearby and crowd conditions (BestTime) | Presence never writes `crowd_aggregates` or `crowd_conditions` (`backend/app/domains/crowds/presence.py:3-4`); LOC-001 |
| Offline maps (foreground updates only) | `android/feature/offlinemaps/src/main/kotlin/com/rova/feature/offlinemaps/OfflineViewer.kt:104`, `:137` |
| Footprints and Local Awareness tips | User-initiated repositories, no presence dependency (`android/core/data/src/main/kotlin/com/rova/core/data/community/CommunityRepositories.kt:77`, `:175`) |
| Background data sync and offline download jobs | WorkManager with a network constraint, no location (`android/core/data/src/main/kotlin/com/rova/core/data/sync/SyncScheduling.kt:46-63`) |

## 4. What would be lost if the permission were removed

| Loss | Effect today | Effect later |
|---|---|---|
| F1–F5: presence collection while the app is closed or in the background | None visible: nothing reads presence for crowd labels (LOC-001) and F6 is off by default | ROVA could not collect first-party presence under the current design. Stage 2 and later of the crowd strategy (`05-crowd-intelligence/HYBRID_INTELLIGENCE_STRATEGY.md`, gates G1–G8) would have no data source unless a foreground-only variant is built |
| F6: community activity line | None visible in the default configuration | The line could not be enabled, because no presence would arrive |
| F7: venue detection toggle | The toggle would request a permission the app no longer declares; it must be hidden or removed | Withdrawal and purge must stay, so users who already opted in can still delete their data |
| Case H (user stays at a venue while the app is closed) | Not measured on any device (LOC-006) | Not detectable without background access |

What removal would **not** lose: any launch screen, any BestTime-based crowd label, discovery, Quiet Nearby or offline
maps (section 3).

What removal would gain (DOCUMENTED Play policy, HYPOTHESIS on review outcome): no background-location declaration,
disclosure video or core-functionality review (LOC-005; Play help 9799150). The separate fine-location declaration,
mandatory from 2027-01-27 (Play help 17033915), still applies while `ACCESS_FINE_LOCATION` is declared.

## 5. Options for the decision (none chosen)

| Option | Summary | Work required | Risk |
|---|---|---|---|
| K: Keep | Ship with background location and venue detection as today | Prominent disclosure in normal use, not only in Settings; Play declaration, video and privacy policy (`docs/backend/geofencing/PLAY_DECLARATIONS_DRAFT.md`, `docs/LOCATION_DISCLOSURE_DRAFT.md`); physical-device run (`docs/backend/geofencing/PHYSICAL_DEVICE_CHECKLIST.md`); PR #11's consent-generation guard (LOC-012) | Play rejection can block releases; a user-visible benefit is hard to show while F6 is off (LOC-005, D4) |
| R: Remove from launch build | Drop the permission and boot receiver for launch; keep the code behind a build flag | Manifest change; hide the toggle; keep withdrawal and purge working; update `Location.kt:7`, onboarding strings (LOC-013) and the privacy policy; adjust the tests in section 6 | Loses future first-party data until re-added; a later re-add needs a new Play review |
| F: Foreground-only presence | Confirm visits only while ROVA is open | New design: no geofence wake-ups, no dwell while closed; fine location still needed for the polygon check | Smaller, biased sample (users with the app open at the venue); Case H not covered |

Disagreement D4 (severity of the background-location risk) remains open in `UNRESOLVED_DECISIONS.md`.

## 6. Tests and documents the future workflow must handle

* Android unit tests touching presence: `android/core/data/src/test/kotlin/com/rova/core/data/presence/PresenceEngineTest.kt`,
  `PresenceSchedulerTest.kt`, `ConsentWithdrawalsTest.kt`, `PresenceFixtureTest.kt`, `Sprint45AdultDeclarationTest.kt`;
  DI graph `android/core/data/src/test/kotlin/com/rova/core/data/di/DataGraphTest.kt`.
* Backend presence tests: `backend/tests/test_presence.py`, `test_presence_privacy.py`, `test_presence_integration.py`,
  fixtures in `backend/tests/fixtures/geofencing/` (not run here; they need PostGIS).
* Contract: presence endpoints since contract 0.9.0 §10 (manifest comment). Removing the Android side does not require
  a contract change; removing the endpoints would.

## 7. Acceptance checks for whichever option is chosen

1. Play Console pre-launch report and policy status show no background-location issue (R, F) or an approved
   declaration (K).
2. On a physical Android 13+ device: discovery, Quiet Nearby and offline maps work with foreground location, with
   approximate location, and with location denied (manual area).
3. A user who opted in before the change can still withdraw, and the server record is purged (`ConsentWithdrawals.kt`).
4. For K only: the device checklist passes, and F6 stays off until the validation gates in
   `05-crowd-intelligence/HYBRID_INTELLIGENCE_STRATEGY.md` pass.

## 8. Owner and dependencies

| Item | Owner |
|---|---|
| Keep, remove or foreground-only decision | Founder |
| Play declarations and disclosure wording | Release owner |
| PR #11 consent-generation guard | Integration workflow |
| Device checklist | Local Kiro (`13-handoffs/LOCAL_KIRO_HANDOFF.md`) |
