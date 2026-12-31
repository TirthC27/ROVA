# Nothing Phone (3a) testing guide (audit deliverable J)

How to install the optimized demo build on the Nothing Phone (3a), collect traces and numbers, and check each optimization. Scenario-level procedures and the result format are in [BENCHMARKING.md](BENCHMARKING.md).

Supported range since 2026-12-30: Android 13 (API 33) and newer; the device and emulator matrix is in section 7.

Device recorded in the baseline: Nothing Phone (3a), model A059, Snapdragon 7s Gen 3 (SM7635), Android 16 (API 36), 7.6 GB RAM, 1080 × 2392, display size overridden to 375 dpi, 120/90/60/30 Hz with adaptive selection.

## 0. What is available

> **Implementation status (2026-12-31):** see [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for what is implemented, measured, open and how to roll back. The final APK has not been measured on a physical device; your run on this phone is the first.

### Install and check the final APK

Use the saved APK; no build is needed. Run from the repo root with only the phone connected.

```powershell
cd "C:\Users\chuda\OneDrive\Desktop\Tirth Projects\rova"
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$apk = ".agents\tasks\android-perf-audit\measurements\after\apk\app-demo-perf-final-r3.apk"
(Get-FileHash $apk).Hash   # 4CDA1749D66F30C5F1947A3460B84ED4A92C7242D98EA2471B810233893104D5
./android/scripts/demo-backend.ps1        # backend and adb reverse (section 2)
& $adb install -r $apk                    # com.rova.app.demo.perf; keeps its data, leaves other apps alone
& $adb logcat -b crash -c
```

Open the app, sign in as `plus`, use all three tabs for 30 s, then run `& $adb shell cmd package compile -f -m speed-profile com.rova.app.demo.perf`. Check by hand:

1. Explore: pull to refresh online (the indicator ends), and with the API stopped (the indicator ends, content stays, "Saved" with a time appears).
2. Switch tabs quickly and come back to Explore: scroll position and content are kept.
3. Quiet Nearby: photos appear and no badge reads "Live". Pull down: the indicator appears and ends, and the content does not move. Swipe the hero card and the alternatives row, including slightly diagonal swipes: they page and do not refresh. With the API stopped, pull: content stays and "Couldn't refresh" shows for 5 s. If the hero card disappears after a refresh, record it (open finding IR2-01).
4. Offline Maps: download a region, leave the screen and return; the thumbnail matches the live map.
5. Offline viewer: press Home, then `& $adb shell dumpsys location | Select-String rova` lists no active request.
6. `& $adb logcat -b crash -d` is empty.

`demoPerf` and the `Fully drawn` time are available, so steps marked *(needs P0-01)* can run. Macrobenchmark (P2-08) is not implemented; use the adb procedures here. P1-14 is not implemented, so skip its row in section 6. Demo builds show "Map unavailable" on the destination and Crowd maps (`MAP_STYLE_URL` is empty), so skip the map pin and map preview checks there; the offline viewer and Offline Maps do render maps.

Package names: `com.rova.app.demo.debug` and `com.rova.app.demo.perf`. Both install side by side with separate data. Activity: `com.rova.app.MainActivity`.

## 1. One-time setup

1. On the phone: Settings → About phone → tap Build number 7 times; Developer options → USB debugging on. Leave "Window/Transition/Animator animation scale" at 1x for normal tests.
2. On the laptop, in PowerShell:
   ```powershell
   $adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
   & $adb devices            # the phone must show as "device"
   ```
3. Perfetto UI: open https://ui.perfetto.dev in a browser to view traces (nothing to install).
4. Pick a time when the phone is not needed for 30 to 45 minutes. The tests force-stop ROVA and take over the screen. They do not uninstall anything or clear data unless a step says so.

## 2. Start the demo backend

```powershell
cd "C:\Users\chuda\OneDrive\Desktop\Tirth Projects\rova"
./android/scripts/demo-backend.ps1            # starts PostgreSQL, API and worker in WSL; runs adb reverse tcp:8000 tcp:8000
./android/scripts/demo-backend.ps1 status
& $adb reverse --list                         # must list tcp:8000
```

Without the backend every screen shows its offline or error state (baseline section 7), which is not what we want to measure. Note: Android's connectivity monitor requires a validated network; over `adb reverse` with the phone's Wi-Fi off, the offline banner can show even though requests succeed. Keep Wi-Fi on.

## 3. Build and install the release-like build *(needs P0-01)*

```powershell
cd "C:\Users\chuda\OneDrive\Desktop\Tirth Projects\rova\android"
./scripts/gw.ps1 :app:assembleDemoPerf --max-workers=2
$apk = "$env:LOCALAPPDATA\rova-android-build\f018493e\app\outputs\apk\demo\perf\app-demo-perf.apk"
& $adb install -r $apk
```

- The build root is redirected outside OneDrive by `RovaRootConventionPlugin`; if the path above does not exist, search `%LOCALAPPDATA%\rova-android-build` for `app-demo-perf.apk`.
- `-r` keeps existing data on reinstall. The first install starts with empty data: sign in with a demo account.
- Keep the matching `mapping.txt` (`...\app\outputs\mapping\demoPerf\mapping.txt`) to read crash stack traces.
- Compilation state. Pick one per measurement session and record it:
  - **speed-profile (default for comparisons)**: launch the app once, use it for 30 s, then
    ```powershell
    & $adb shell cmd package compile -f -m speed-profile com.rova.app.demo.perf
    ```
  - **first install (no AOT)**: `& $adb shell cmd package compile --reset com.rova.app.demo.perf` before the session.
- Check the build is release-like:
  ```powershell
  & $adb shell dumpsys package com.rova.app.demo.perf | Select-String "flags=|pkgFlags|versionName"   # no DEBUGGABLE flag
  & $adb shell dumpsys package dexopt | Select-String -Context 0,3 "com.rova.app.demo.perf"         # compilation filter
  ```

## 4. R8 smoke journey *(needs P0-01)*

Clear the crash buffer, run the journey, then check it. Any crash or a screen that stays empty is an R8 issue to report with the stack trace and the `mapping.txt`.

```powershell
& $adb logcat -b crash -c
```

1. Cold start → demo sign-in → Explore shows content.
2. Each bottom tab: Explore, Quiet Nearby, Offline Maps; then back to Explore.
3. Explore → open a destination → its map preview renders (MapLibre native code) → back.
4. Quiet Nearby → swipe the carousel → open an alternative → Crowd Insights sheet.
5. Offline Maps → open an installed package in the viewer (map renders with labels, which needs the glyph assets) → start and cancel a download (WorkManager).
6. Toggle a wishlist item (sync worker), open Wishlist.
7. Leave a footprint (Creator / sticker picker), open My Footprints.
8. Settings → switch theme → force-stop and restart (persisted enum names).
9. Settings → data export (FileProvider).
10. Simulated purchase in Plus.
11. Deep link: `& $adb shell am start -a android.intent.action.VIEW -d "rova://quiet-nearby" com.rova.app.demo.perf` (allowlisted links are listed in `android/core/navigation/src/main/kotlin/com/rova/core/navigation/DeepLinks.kt`).

```powershell
& $adb logcat -b crash -d        # must be empty
```

## 5. Measurement session (M0 "before", and every "after")

Run the same session before any optimization (M0, roadmap P0-06) and after each work package. Save everything under `.agents\tasks\android-perf-audit\measurements\<label>\`, for example `M0-demoPerf-speedprofile`.

### 5.1 Record conditions first (every session)

```powershell
$pkg = "com.rova.app.demo.perf"      # or com.rova.app.demo.debug, labelled "debuggable"
$out = ".agents\tasks\android-perf-audit\measurements\M0-demoPerf-speedprofile"; New-Item -ItemType Directory -Force $out | Out-Null
& $adb shell "getprop ro.build.fingerprint; dumpsys display | grep -E 'mActiveRenderFrameRate|mActiveModeId|renderFrameRate'; settings get system peak_refresh_rate; settings get system min_refresh_rate; dumpsys thermalservice | grep -E 'Thermal Status|mStatus'; dumpsys battery | grep -E 'level|powered|temperature'; settings get global low_power; dumpsys connectivity | grep -m1 'NetworkAgentInfo'" > "$out\conditions.txt"
& $adb shell dumpsys package dexopt | Select-String -Context 0,3 $pkg >> "$out\conditions.txt"
```

Also write by hand into `conditions.txt`: variant and compilation state, network (Wi-Fi to laptop over `adb reverse`), whether the phone is charging, and the time. Wait for thermal status 0 before starting; if it rises above 1 during the session, stop and note it.

### 5.2 Startup

```powershell
# cold start x10 (TotalTime = time to initial display). -S force-stops ROVA first.
1..10 | % { & $adb shell am start-activity -S -W -n "$pkg/com.rova.app.MainActivity" | Select-String "TotalTime|WaitTime"; Start-Sleep 4 } | Tee-Object "$out\cold-start.txt"
# warm start x10: press Home, then start again without -S
1..10 | % { & $adb shell input keyevent KEYCODE_HOME; Start-Sleep 2; & $adb shell am start-activity -W -n "$pkg/com.rova.app.MainActivity" | Select-String "TotalTime"; Start-Sleep 2 } | Tee-Object "$out\warm-start.txt"
# after P0-04: time to full display
& $adb logcat -d | Select-String "Fully drawn $pkg" | Tee-Object "$out\ttfd.txt"
```

Report median and spread of the 10 runs; discard none silently.

### 5.3 Frame timing for a scenario

```powershell
& $adb shell dumpsys gfxinfo $pkg reset
#   perform the scenario on the phone (see BENCHMARKING.md, e.g. S3: 20 tab switches, 1 per second)
& $adb shell dumpsys gfxinfo $pkg > "$out\gfxinfo-S3.txt"
```

Read: "Total frames rendered", "Janky frames", "50th/90th/95th/99th percentile", "Number Missed Vsync", "Number Frame deadline missed". At 120 Hz the budget is 8.33 ms; check the active rate in `conditions.txt`.

### 5.4 Perfetto system trace

```powershell
& $adb shell perfetto -o /data/misc/perfetto-traces/S3.pftrace -t 20s -a $pkg sched freq idle am wm gfx view input dalvik res memory binder_driver
#   start the scenario on the phone within 2 s; the trace stops after 20 s
& $adb pull /data/misc/perfetto-traces/S3.pftrace "$out\S3.pftrace"
```

Open the file in https://ui.perfetto.dev. Find the ROVA process, its main thread and `RenderThread`. Look at:
- `Choreographer#doFrame` slices longer than the frame budget;
- decode slices (`decodeBitmap`, `BitmapFactory`, `ImageDecoder`) on the **main** thread (MED-01, MED-03);
- `AssetManager` slices on the main thread (MED-07);
- `MapView`, `NativeMapView`, EGL or `GLThread` creation during tab switches (MED-09);
- `bindApplication` length at cold start (BLD-05).

`-a $pkg` records app trace sections; it works because demoPerf is profileable (and demoDebug is debuggable).

### 5.5 Memory

```powershell
& $adb shell dumpsys meminfo $pkg > "$out\meminfo-after-journey.txt"     # after Explore -> Quiet Nearby -> Offline Maps -> Settings
& $adb shell input keyevent KEYCODE_HOME; Start-Sleep 5
& $adb shell am send-trim-memory $pkg RUNNING_LOW
& $adb shell dumpsys meminfo $pkg > "$out\meminfo-after-trim.txt"
```

Compare "TOTAL PSS", "Native Heap", "Graphics" and "Java Heap".

### 5.6 Network request counts

Request counts do not depend on the build type. Two sources:
- demoDebug: the `RovaHttp` logcat tag logs every request (DEBUG only).
  ```powershell
  & $adb logcat -c
  #   open Quiet Nearby on a freshly started app, wait 10 s
  & $adb logcat -d -s RovaHttp | Select-String -SimpleMatch "--> " | Select-String "/api/v1/" | Tee-Object "$out\qn-requests.txt"
  ```
  Each request logs one `--> METHOD host/path` line (no `http://` prefix) and one `<-- code METHOD host/path` line; count only the `-->` lines. The logger is a network interceptor, so a request retried after `401 token_expired` appears twice; note such pairs separately. The per-path counting command is in BENCHMARKING.md section 4. If it prints an empty table while the file has lines, the pattern did not match: do not record "0 requests".
- demoPerf (no request log): the backend access log, `wsl -d Ubuntu -- tail -n 200 ~/rova-logs/api.log`, filtered by the time window.

## 6. Per-package validation checklist

Run the matching BENCHMARKING scenario before and after, on the same variant and compilation state.

| Work package / item | Check on the phone | Pass criterion |
|---|---|---|
| WP-A (P0-01..04) | Section 3 checks; section 4 journey | Not debuggable; crash buffer empty; maps show labels; `Fully drawn` appears |
| P0-07 async artwork | S5/S6 traces; sign out and back in, and go through the setup theme step | No decode slice on the main thread when entering Explore, Quiet Nearby, Settings, sign-in or the setup theme step; first-visit art appears a frame or more after the screen, with no fade; revisit art draws on the first frame. Judge whether the first appearance on sign-in is acceptable |
| P0-08 Creator cache | Section 5.5 after Creator screens | Graphics memory drops after Home + trim |
| P1-01 tab reveal | 120 Hz screen recording (Developer options → screen recording, or `adb shell screenrecord`) of 10 tab switches | Content visible on the frame after the tap; settles in about 250 ms; still feels like ROVA (user judgement) |
| P1-02 crowd rule | Open a destination and its map, turn on airplane mode, turn off automatic date and time, move the clock forward 65 min, reopen both; afterwards turn automatic date and time back on. (Demo estimated conditions are valid for `as_of` + 60 min, so waiting 3 min expires nothing; review C1. The unit tests with a fixed clock are the main evidence.) | The destination's Crowd Now panel shows no level (the unknown label and an empty meter) and "Out of date" beneath it; the map pin and related cards show no level; photos, description, the map preview and the related cards themselves stay, and nothing moves. On the Crowd Map, pins and the place card show no level. Neither screen shows an "as of" time (none is drawn today). Expiry while the screen stays open is covered by the unit tests, because changing the clock does not advance the app's timers (review P-03) |
| P1-03/04 cache-first and revalidation (AUDIT_REPORT L.5) | Manual area: cold start, wait for content, force-stop, cold start again within 4 min; then once more after 6 min | Within 4 min (inside the 300 s explore envelope): content on the first content frame and no second `/explore` in the backend log. After 6 min: saved content first, then one `/explore`. While the saved copy is shown, "Saved HH:MM" appears without moving the content, and it disappears when the network result arrives. Scroll halfway down, switch tabs and come back after 6 min: one `/explore`, the scroll position is kept, and no "Saved" label flashes over the content. Come back again at once: no request. Explore draws no crowd level, so crowd expiry is checked on Quiet Nearby (next rows; review F9) |
| P1-04 Part B saved copy after a failed refresh | Manual area with content. In WSL stop the demo API process (`kill -STOP <pid>`), keep Wi-Fi on, wait 6 min, switch tabs and come back to Explore; then pull to refresh and wait until the indicator ends; then `kill -CONT <pid>`. Repeat once the next day without a fresh load (or with the device date moved forward 1 day, automatic date and time off) | The content stays and "Saved" with its time remains visible after the failed refresh (it is not cleared). The indicator ends when the request fails or times out. After `kill -CONT` a pull clears "Saved". On a copy from another day, "Saved" shows the date and time. Turn automatic date and time back on afterwards |
| P1-04 Part B / P1-05 background refresh keeps content (review P-02) | Device-location area (no saved area) with content on Explore and on Quiet Nearby. Turn off Location in quick settings, then: on Explore pull to refresh, and switch tabs and come back after 6 min; on Quiet Nearby pull to refresh. Then change the area in the area picker with Location still off. Turn Location back on afterwards | Explore: the content stays, no "choose an area" prompt appears, "Saved" with a time appears, and the indicator ends. Quiet Nearby: the content stays and "Couldn't refresh. Showing earlier results." shows for about 5 s. Choosing a new area still loads that area (an area change is not a background refresh). The scroll position and the selected tab are unchanged throughout |
| P1-02 / P1-02b crowd expiry on Quiet Nearby | Open Quiet Nearby with the hero crowd badge showing a level ("Demo" source). Turn on airplane mode, turn off automatic date and time, move the clock forward 65 min, then leave Quiet Nearby and open it again; afterwards turn automatic date and time back on | The hero badge and nearby tiles show "No data" with no segments lit (with "Expired" as the source line where the level had been drawn); the destination cards and photos stay. No level is shown as current after its `valid_until` |
| P1-02b crowd label | Quiet Nearby hero badge in both themes, demo backend | The source line reads "Demo" (demo data is simulated); "Live" never appears. Observed, Estimated and Expired are covered by unit tests, because the demo backend sends only simulated conditions |
| P1-04 Part A / P1-05 pull to refresh | (a) Explore with content: in WSL, pause the demo API process (`kill -STOP <pid>`), pull to refresh, scroll the list and switch tabs, wait 10 s, then `kill -CONT <pid>`. (b) Airplane mode, pull to refresh. (c) Pull twice quickly. (d) Pull, then change the area while the indicator spins. (e) Explore only, after P1-04 Part B: if the backend returns HTTP 429 with `Retry-After`, toggle airplane mode off and on inside that window, then pull. Repeat (a) to (c) on Quiet Nearby | (a) The indicator stays on until the response arrives and the content updates; the old content stays visible and scrolling and tabs stay responsive. (b) The indicator ends at the failure; the saved content stays, the app's offline banner shows at the top (it appears whenever the device has no connectivity), and after P1-04 Part B "Saved" with its time is shown on Explore. (e) On Explore after a rate-limited or failed automatic refresh, reconnecting (airplane mode off) inside the server's `Retry-After` sends no request; a pull does (unit tests are the main evidence, because the demo backend rarely returns 429). (c) One `/explore` (or one set of Quiet Nearby requests) in the backend log. (d) The indicator ends and the new area loads. In no case does the indicator stay on after the content or error is shown |
| P1-05/06 Quiet Nearby | S7 (a) to (d) request counts; recording on a throttled network | Requests within the roadmap bound; at most 3 detail requests in flight; S7 (b) sends no extra `/explore`; page 1 photos appear before pages 2-3 finish; tiles do not swap places |
| P1-07 Offline Maps snapshots | S4 trace with ≥ 2 installed packages | No map view creation on revisits; thumbnails look the same as before |
| P1-08 GPS lifecycle | Open the offline viewer, open a child screen, wait 2 min, `adb shell dumpsys location \| Select-String rova`; repeat with the app in the background; then return to the viewer | No active request listed for ROVA while the viewer is not resumed; the location dot returns within a few seconds after coming back |
| P1-12 owner media | Scroll My Footprints up and down 3 times (S10) | One `/api/v1/media/{id}` per photo; no skeleton blink |
| P1-13 lazy MapLibre | Section 5.2 + 5.4 | Shorter `bindApplication`; first map opens without a visible hitch |
| P1-14 start gate | Emulator with a stalled network and an expired access token (BENCHMARKING S18) | Splash ends within about 3 s when the profile is cached, and never later than 7 s (3 s refresh wait + two 2 s profile waits); the backend log shows exactly one `/auth/refresh`; if the server rejects the late refresh, the session-expired message appears |

### Refresh rate and battery checks (MED-16)
- Developer options → "Show refresh rate": idle Explore should drop below 120 Hz; scrolling should reach 120 Hz. Repeat with battery saver on.
- Battery saver: `& $adb shell cmd battery unplug` (simulates unplugged so saver can be enabled), enable Battery Saver in quick settings, run S3, then `& $adb shell cmd battery reset`.
- 10-minute map session: `& $adb shell dumpsys batterystats --reset`, use the offline viewer for 10 minutes, `& $adb shell dumpsys batterystats $pkg > "$out\batterystats.txt"` (look at GPS and CPU time).

## 7. Android 13 to 17 testing matrix

ROVA's minimum is Android 13 (API 33) since 2026-12-30 (user decision; [MINSDK33_ADR_AMENDMENT.md](MINSDK33_ADR_AMENDMENT.md)). Android 10, 11 and 12 are no longer supported or tested. Do not create or run an emulator at API 32 or lower.

| Target | API / Android | Role | What to run |
|---|---|---|---|
| realme RMX3782 (budget, about 3.5 GB RAM) | 35 / 15 | performance numbers at 120, 90 and 60 Hz | sections 3 to 6 with `adb -s ZXR8VSA6PVYLOJAY`; label every number "realme RMX3782, Android 15" and never compare it with Nothing Phone numbers |
| Nothing Phone (3a) | 36 / 16 | performance numbers, adaptive 120 Hz | sections 3 to 6 when connected |
| Emulator, Google APIs x86_64 | 33 / 13 | floor check, functional only | section 4 (R8 smoke) |
| Emulator `Medium_Phone_API_36.0` | 36 / 16 | functional fallback | section 4 |
| API 37 ("Android 17") | not installed | compile-time only (compileSdk 37.2) | none until a system image exists |

Emulator frame numbers are not performance evidence.

API 33 floor check:
- Create one AVD from `system-images;android-33;google_apis;x86_64` (`sdkmanager --install`, then `avdmanager create avd`). demoPerf keeps the `x86_64` ABI so it runs there. Install with `adb -s <emulator-serial> install -r $apk`.
- `adb -s <serial> reverse tcp:8000 tcp:8000` for the demo backend.
- Run section 4 (R8 smoke), then: the notification permission prompt in setup (POST_NOTIFICATIONS is a runtime permission on every supported version); status-bar icon colour on Explore, Creator and Sign-in in light and dark theme (UI-S2); every map screen renders (MapLibre renderer, BLD-04); after P1-07, Offline Maps thumbnails are written and shown; font size "Largest" on Quiet Nearby (UI-A4).
- For low-RAM behaviour, give the AVD 2048 MB RAM and run the Creator and crop scenarios with `dumpsys meminfo`. The realme is the real low-memory device.
- Storage: the image is about 8.6 GB logical (sparse on disk) and the AVD data grew to about 3.6 GB in one session. Afterwards delete the AVD (`avdmanager delete avd -n <name>`) and the image (`sdkmanager --uninstall "system-images;android-33;google_apis;x86_64"`). Keep `Medium_Phone_API_36.0`, the android-36 image and cmdline-tools.

## 8. Troubleshooting

- "Not configured" or offline states everywhere: backend not running or `adb reverse` missing (section 2).
- demoPerf crashes at start with "DEMO mode is only allowed in debug builds": the build predates P0-01's `AppConfigModule` change.
- A crash stack trace with short names (`a.b.c`): deobfuscate with `retrace` from the Android SDK command-line tools and the saved `mapping.txt`.
- `perfetto` says permission denied for the output path: use `/data/misc/perfetto-traces/` exactly.

## 9. MapLibre renderer side-by-side (decision D8, roadmap P1-15)

Run this only if you see a map rendering glitch, or want to decide on the OpenGL ES artifact. Nothing in the app was changed for it. Demo builds draw maps only in the offline viewer and the Offline Maps thumbnails.

1. Build A is the final APK (`org.maplibre.gl:android-sdk` 13.8.0).
2. Build B uses `android-sdk-opengl` at the same version. The edit is temporary, and the artifact has not been build-tested in this run. From the repo root:
   ```powershell
   $toml = "android\gradle\libs.versions.toml"
   Copy-Item $toml "$env:TEMP\libs.versions.toml.bak"; $hash = (Get-FileHash $toml).Hash
   $full = (Resolve-Path $toml).Path
   [IO.File]::WriteAllText($full, [IO.File]::ReadAllText($full).Replace('name = "android-sdk", version.ref = "maplibre"', 'name = "android-sdk-opengl", version.ref = "maplibre"'))
   Select-String -Path $toml -Pattern "android-sdk-opengl"   # must match one line; stop if not
   Push-Location android; ./scripts/gw.ps1 :app:assembleDemoPerf --max-workers=2; Pop-Location
   Copy-Item "$env:LOCALAPPDATA\rova-android-build\f018493e\app\outputs\apk\demo\perf\app-demo-perf.apk" "$env:TEMP\rova-maplibre-opengl.apk"
   Copy-Item "$env:TEMP\libs.versions.toml.bak" $toml -Force
   (Get-FileHash $toml).Hash -eq $hash      # must be True
   ```
3. For A, then B, then A, then B (`install -r` each APK):
   - Delete the South Goa package and download it again, so the thumbnail is drawn by the installed renderer. Speed-profile compile as above.
   - Open the package in the offline viewer. Take a screenshot at the initial camera (`& $adb shell screencap -p /sdcard/map.png; & $adb pull /sdcard/map.png map-A.png`).
   - Record 30 s of pan and pinch-zoom (`& $adb shell screenrecord --time-limit 30 /sdcard/map.mp4`), then pull the file.
   - `& $adb shell dumpsys gfxinfo com.rova.app.demo.perf reset`, repeat the same gestures, then save `dumpsys gfxinfo`. The map draws on its own surface, which gfxinfo does not count, so also take the Perfetto trace of section 5.4 and compare the map render thread.
   - `& $adb logcat -d | Select-String "Mbgl|maplibre|vulkan|EGL"` and `& $adb logcat -b crash -d`.
4. Compare labels, layer order, colours, missing tiles and flicker side by side, and report any glitch with the screenshot, recording and log. Switching the dependency for good needs your approval.
5. Finish by reinstalling build A.

## 10. Baseline against final APK

Both have application ID `com.rova.app.demo.perf` and the same signing key, so `install -r` swaps them and keeps data.

| Label | APK (under `.agents\tasks\android-perf-audit\`) | SHA-256 |
|---|---|---|
| `baseline` (release-like, build configuration only, minSdk 26) | `measurements\M0\apk\app-demo-perf-batch1.apk` | `365BA730C9214AEC5C146A4D63BE94F76FAB44A6B508859B265B6B6CA09343AC` |
| `final` (all code optimizations, minSdk 33) | `measurements\after\apk\app-demo-perf-final-r3.apk` | `4CDA1749D66F30C5F1947A3460B84ED4A92C7242D98EA2471B810233893104D5` |

`measurements\after\apk\app-demo-perf-final.apk` is the earlier pre-review build (SHA-256 `A0862E8F...`). Use `final-r3`, which has the review fixes and the Quiet Nearby pull gesture.

```powershell
$run = ".agents\tasks\android-perf-audit"
$apks = @{ baseline = "$run\measurements\M0\apk\app-demo-perf-batch1.apk"; final = "$run\measurements\after\apk\app-demo-perf-final-r3.apk" }
$env:ROVA_ADB_SERIAL = (& $adb devices | Select-String '^(\S+)\s+device$').Matches[0].Groups[1].Value
# Repeat this block for baseline, final, baseline, final (change $label and $n)
$label = "baseline"; $n = 1
& $adb install -r $apks[$label]
# open the app, use all three tabs for 30 s
& $adb shell cmd package compile -f -m speed-profile com.rova.app.demo.perf
& "$run\phase2\measurements\tools\measure.ps1" -Package com.rova.app.demo.perf -Label "$label-$n" -OutDir "$run\measurements\after\nothing-phone\$label-$n"
```

The script force-stops ROVA, taps the tabs and takes over the screen for several minutes. Keep the same conditions for all four runs: charging, animation scales 1.0, battery saver off, Wi-Fi on, same account and theme, thermal status recorded. Report both runs of each build. The difference includes the minSdk 33 packaging change (uncompressed dex), so startup and size differences are partly build configuration.
