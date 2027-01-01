# Battery and privacy audit

Agent D, 2026-12-31. No battery figure was measured; all are UNAVAILABLE until B-35 is run (scenario S14, three 24-hour configurations, `docs/backend/geofencing/PHYSICAL_DEVICE_CHECKLIST.md`). This is not legal advice.

## 1. Power design (STATICALLY VERIFIED)

- No continuous background updates, periodic work, alarms or foreground service. Background fixes are single high-accuracy requests with a 7 s timeout (`PresenceAndroid.kt:103-124`).
- Daily caps: 48 enter checks, 24 recheck fixes, 100 cell downloads (`PresenceModels.kt:99-106`). Region refresh fixes have no daily cap.
- Foreground updates are used only by offline maps (`OfflineMapsViewModels.kt:348`).

Ceiling on app-requested background fixes, **calculated, not a battery estimate**: 48 enter + 24 recheck + 96 heartbeat (48 slots with one retry each, only if inside a venue all day) = 168, or about 20 minutes of a 7 s request window per day, excluding dwell and region fixes and the cost of Play services geofencing itself. Typical use would be far lower.

Improvement to test, not adopt blindly: Google recommends raising geofence notification responsiveness to save power; ROVA sets none (`PresenceAndroid.kt:64-77`). It trades latency for battery.

## 2. Data minimisation (STATICALLY VERIFIED)

| Data | Handling |
|---|---|
| Presence | No coordinates. Venue id, 5-minute window, accuracy band, keyed account hash; one current row, no history; purged after expiry (`presence.py:88-157`) |
| Event hashes | 48 hours |
| Discovery coordinates | Rounded to about 110 m; not stored; access log records the path without the query string (`backend/app/core/middleware.py:91`) |
| Footprint / Local Awareness fix | Sent unrounded, used to verify, not stored; Local Awareness stores the subject location snapped to 3 decimals (`local_awareness.py:250`) |
| Legacy coordinate route | Disabled by default |
| Device | Presence state and cells under `noBackupFilesDir`; no coordinates persisted; queue holds no coordinates |
| Withdrawal | Deletes presence rows and event hashes; offline withdrawal stops the phone at once and is retried; 18+ self-declaration required |
| Sensitive places | Religious sites and other `sensitive` rules excluded from presence |

This meets the brief's preference for on-device evaluation and no movement history. Keep it.

## 3. Residual privacy points

- A keyed hash is pseudonymous, not anonymous; the rows are personal data (the repository says so, `PRIVACY.md` section 2).
- Cell ids and rounded coordinates travel in query strings. Any proxy, CDN or load balancer in front of a future host must not log query strings (no host chosen, B-07).
- A cell request reveals a roughly 11 km area and the client IP to the server; neither is stored per user.
- Disclosure text (B-13), legal review of bundled purposes (B-29) and age handling (B-37) are open.
- Approximate-location users see distances such as "1.2 km" computed from a fix that Android places within about 3 km² ([permissions guide](https://developer.android.com/develop/sensors-and-location/location/permissions)). `AreaQuery` drops the accuracy value and no distance string says "approximate" (LOC-010).

## 4. Without location

Permission refusal does not block setup or discovery: the user picks an area by search, and Quiet Nearby works from a selected destination. Footprint verification and Local Awareness posting need a fix, which is appropriate.

## 5. Google Play requirements (DOCUMENTED, LOC-005)

| Requirement | ROVA today | Risk |
|---|---|---|
| Background location only for core functionality with significant user benefit; a feature aggregating location to show congestion is listed among those that can usually work in the foreground ([Play help 9799150](https://support.google.com/googleplay/android-developer/answer/9799150)) | Background use exists only to contribute crowd presence, and nothing is shown from it | High likelihood of a rejected declaration (judgement, HYPOTHESIS; Google decides) |
| Prominent disclosure shown in normal use, not only reachable through a menu or settings | Reachable only through Settings, Privacy | Does not meet the stated rule |
| Disclosure names the data collection, the features and background use | Says it works when the app is closed; does not use the recommended "collects location data to enable ..." form | Wording review |
| Declaration form, a short video, privacy policy link | Drafts only (`PLAY_DECLARATIONS_DRAFT.md`) | Open |
| Every app requesting `ACCESS_FINE_LOCATION` files a declaration justifying why the location button or coarse location is not enough; mandatory **January 27, 2027**, with a 60-day extension available ([Play help 17033915](https://support.google.com/googleplay/android-developer/answer/17033915)) | Requests fine location; discovery alone would work with coarse | Date is four weeks after this audit; owner action |

The location button becomes mandatory for transactional precise access only for apps targeting Android 17; ROVA targets 36. Android also reminds users after background access is used.

## 6. External sources (all accessed 2026-12-31)

| Title | Publisher | URL | Claim used | Limitation |
|---|---|---|---|---|
| Geofencing (create and monitor geofences) | Google, Android Developers | https://developer.android.com/develop/sensors-and-location/location/geofencing | 100 geofences; 100 to 150 m minimum radius; Wi-Fi 20 to 50 m; latency; re-registration | General guidance, not device data |
| Background Location Limits | Google, Android Developers | https://developer.android.com/about/versions/oreo/background-location-limits | Few updates per hour; geofence responsiveness of minutes | Written for Android 8; vendor behaviour differs |
| Access location in the background | Google, Android Developers | https://developer.android.com/develop/sensors-and-location/location/background | Background access only when critical | Summary page |
| Request location permissions | Google, Android Developers | https://developer.android.com/develop/sensors-and-location/location/permissions | Approximate about 3 km²; precise usually about 50 m | Typical values, not guarantees |
| Optimize for Doze and App Standby | Google, Android Developers | https://developer.android.com/training/monitoring-device-state/doze-standby | Jobs and WorkManager deferred in Doze | Does not quantify delay for this app |
| Location API reference | Google, Android Developers | https://developer.android.com/reference/android/location/Location | Accuracy is a 68 % radius | |
| Understanding location in the background permissions | Google Play Help | https://support.google.com/googleplay/android-developer/answer/9799150 | Core-functionality test, disclosure and video rules | Policy can change; approval is case by case |
| Minimum Scope: Foreground Location Access and the Location Button | Google Play Help | https://support.google.com/googleplay/android-developer/answer/17033915 | Fine-location declaration and timeline | Enforcement dates described by Google as still firming up |
