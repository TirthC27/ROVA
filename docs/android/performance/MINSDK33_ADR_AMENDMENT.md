# Proposed ADR amendment: minimum Android version raised to Android 13 (API 33)

Intended destination: ADR-A003 (Android SDK levels) in `docs/ARCHITECTURE_DECISIONS.md`, and the SDK table in `docs/android/ENVIRONMENT_SETUP.md`. Those shared files are not edited by this workflow (user decision D11); this file holds the amendment until the user or the owning agent applies it.

Date: 2026-12-30. Decision source: user, verbatim in `.agents/tasks/android-perf-audit/phase2/MINSDK33_DECISION.md`.

## Decision
- `minSdk` goes from 26 to 33 (Android 13) for every module. It is defined once, in `android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/RovaBuild.kt` (`RovaSdk.MIN`), and applied by the application and library convention plugins. No module overrides it.
- `targetSdk` stays at 36 and `compileSdk` stays at 37.2.
- Supported range: Android 13 to the newest platform the installed SDK and AGP 9.5.3 support. On 2026-12-30 that is API 33 to API 36 for runtime checks (API 36 is the newest system image installed) and compileSdk 37.2 for compile-time APIs. "Android 17" is not tied to a specific API level here. A version is called verified only after it has been tested.
- Android 10, 11 and 12 (API 29 to 32) are no longer supported. They are removed from acceptance criteria and the testing matrix. No API 32 or lower emulator is created or used.

## Reason
User decision: "Prioritise UI smoothness, stability and performance across Android 13–17 without changing existing UI designs or functionality."

## Code changes made with the decision
Only branches that are always true or always false at minSdk 33 were removed. The API 33+ path is the same code as before.
| File | Before | After |
|---|---|---|
| `app/.../ui/RovaAppShell.kt` | `if (SDK_INT >= 29) window.isNavigationBarContrastEnforced = false` | unconditional call |
| `core/location/.../device/PlatformLocationFixSource.kt` | approximate-only provider list depended on `SDK_INT >= S` (31) | always `NETWORK, GPS` (the former API 31+ branch) |
| `core/maps/.../offline/DownloadNotifications.kt` | `ForegroundInfo` with `FOREGROUND_SERVICE_TYPE_DATA_SYNC` only on `SDK_INT >= Q` (29) | always with the type |
| `feature/notifications/.../NotificationPermission.kt` | `POST_NOTIFICATIONS` check only on `SDK_INT >= TIRAMISU` (33) | always checked |
| `feature/creator/.../art/Stage.kt` | hardware copy skipped on `SDK_INT < 28`; WebP format chosen on `SDK_INT >= 30` | guard removed; `WEBP_LOSSY` |
| `feature/creator/.../art/StageMotion.kt` | two `SDK_INT >= 33` checks and `@RequiresApi(33)` | removed |
| `feature/setup/.../SetupPermissionsScreen.kt` | `notificationsNeedPrompt` (`SDK_INT >= TIRAMISU`) gated the prompt and the row | removed; the prompt and the row always apply (`notificationsApplicable = true`) |

Left in place on purpose:
- `app/src/main/res/xml/backup_rules.xml` and `android:fullBackupContent`: read only on Android 11 and lower, so they are unused at minSdk 33. They are harmless, and removing them changes the manifest without a runtime benefit. They can be removed later together with the lint `FullBackupContent` notes.
- `feature/creator/.../art/Stage.kt` `TRIM_MEMORY_RUNNING_LOW` branch: still delivered on API 33. The platform does not send it on API 34 and later, but the `UI_HIDDEN` eviction there works on every version.
- Robolectric tests keep `sdk = 36`.

## Permissions and platform features re-checked at API 33+
- `POST_NOTIFICATIONS` is declared (`feature/setup` manifest) and is a runtime permission on every supported version. On a fresh API 33 install it is `granted=false` until the user is prompted.
- Media: ROVA declares no storage or `READ_MEDIA_*` permission. Photos come through the system Photo Picker (`PickVisualMedia`) and `GetContent`, which need no permission. API 34 partial media access (`READ_MEDIA_VISUAL_USER_SELECTED`) does not apply.
- Location: foreground `ACCESS_COARSE_LOCATION` and `ACCESS_FINE_LOCATION` only. The API 31+ approximate-location behavior is now the only path.
- Foreground service: `FOREGROUND_SERVICE` and `FOREGROUND_SERVICE_DATA_SYNC` (enforced from API 34, ignored on API 33). The worker always passes the `dataSync` type.
- Predictive back: the manifest does not set `android:enableOnBackInvokedCallback`. With targetSdk 36 the system enables predictive back on Android 16 and later; this is unchanged by the minSdk change. On API 33 to 35 it stays opt-in and off.
- Dependencies: the merged demoDebug and demoPerf manifests build at minSdk 33, and no dependency requires more than 33. The demoPerf APK reports `minSdkVersion 33` and `targetSdkVersion 36` (aapt2).

## Testing matrix (Android 13 to 17)
| Target | API / Android | Role | Status 2026-12-30 |
|---|---|---|---|
| realme RMX3782 (MT6835, about 3.5 GB RAM) | 35 / 15 | budget device; 120/90/60 Hz; performance numbers | used for FEAT-001/002 measurements; disconnected during the minSdk step, so the minSdk 33 build smoke is still to do |
| Nothing Phone (3a) | 36 / 16 | capable device; adaptive 120 Hz; performance numbers | unplugged; test when reconnected |
| Emulator, Google APIs x86_64 | 33 / 13 | floor; functional only | minSdk 33 demoPerf installed, cold start, signed-out sign-in screen, offline account sheet, Terms/Privacy links, back, landscape, dark mode, kill and relaunch: no crash. Signed-in screens not reached (demo backend not running). AVD and image deleted afterwards |
| Emulator `Medium_Phone_API_36.0` | 36 / 16 | functional fallback | available |
| API 37 ("Android 17") | not installed | compile-time only (compileSdk 37.2) | no runtime check |

## Rollback
Restore the files listed in `.agents/tasks/android-perf-audit/rollback/MINSDK33/manifest.tsv` from `rollback/MINSDK33/before/` (ROADMAP section 1.4) and delete this file.
