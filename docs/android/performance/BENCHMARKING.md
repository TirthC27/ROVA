# Reproducible performance benchmarking (TASK.md section 27 scenarios)

Written against the release-like variant **`demoPerf`** (`com.rova.app.demo.perf`, roadmap P0-01), which exists since 2026-12-30, so steps marked *(needs P0-01)* can run. Macrobenchmark (P2-08) is not implemented. Setup, installation and the generic adb/Perfetto commands are in [NOTHING_PHONE_3A_TESTING_GUIDE.md](NOTHING_PHONE_3A_TESTING_GUIDE.md); this file defines what to run and how to report it.

Device matrix (since 2026-12-30, minSdk 33, Android 13 to 17; [MINSDK33_ADR_AMENDMENT.md](MINSDK33_ADR_AMENDMENT.md)): realme RMX3782, Android 15 / API 35 (budget device, run frame scenarios at 120, 90 and 60 Hz); Nothing Phone (3a), Android 16 / API 36 (when connected); API 33 Google APIs x86_64 emulator (floor, functional only); `Medium_Phone_API_36.0` emulator (functional fallback). Numbers from different devices are never compared with each other. Android 10 to 12 are no longer supported.

## 0. Status and measured results (2026-12-31)

| Label | Build and device | What exists | Raw files (under `.agents/tasks/android-perf-audit/`) |
|---|---|---|---|
| Debug build | `demoDebug, debuggable`, Nothing Phone (3a), Android 16 | cold 1516.5 ms, warm 79.5 ms (medians, n=10) | `phase2/measurements/M0-device/` |
| Release-like baseline | `demoPerf` batch 1, speed-profile, same phone | cold 268 ms, warm 51.5 ms (medians, n=10) | `phase2/measurements/M0-device/` |
| Code optimizations, batch 2 | `demoPerf`, speed-profile, realme RMX3782, Android 15, against batch 1 on the same phone | cold 477 to 484 ms; PSS 245,721 to 141,292 KB (one run set each) | `phase2/measurements/realme/` |
| Final r2 against r3 | emulator API 36 | Quiet Nearby swipe frames, no gain shown | `phase2/measurements/review-r3/` |
| Final APK on a physical device | | **not measured** | |

Do not compare the debug row with any optimization, or numbers across devices. Full tables and conditions: [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) section 3; risks in section 4; rollback in section 6.

## 1. Rules

1. **Variant and compilation state on every number.** `demoPerf, speed-profile` is the reference for frames, startup, memory and CPU. `demoPerf, first-install` for the "no AOT" case. `demoDebug, debuggable` numbers are allowed only for request counts and Layout Inspector recomposition counts, and are never compared with demoPerf numbers.
2. **Record conditions** (testing guide 5.1) at the start of every session: device, Android build, active and peak refresh rate, thermal status, battery level and charging, battery saver, network, time.
3. **Thermal**: start at thermal status 0. If it reaches 2 or more, stop, cool down, and repeat the scenario.
4. **Repeats**: each frame or startup scenario runs 5 times (startup 10 times). Report the median and the min/max. Keep every raw file.
5. **Refresh rate**: run frame scenarios at the phone's default adaptive setting (up to 120 Hz). Repeat S3 and S10 with the phone's display setting at 60 Hz to check the 16.67 ms budget. The app never forces a rate.
6. **First-time vs cached repeat**: "first-time" means the first run after `adb shell pm clear com.rova.app.demo.perf` (clears **only the perf test install's** data; sign in again afterwards). Never clear `com.rova.app.demo.debug`, which holds the user's data. "Cached repeat" means the next run without clearing.
7. **Same inputs**: same demo account, same demo backend seed (`./android/scripts/demo-backend.ps1 status`; do not reset between before and after), same area selection, same theme.
8. **Gesture repeatability**: use `adb shell input` with fixed coordinates where possible (section 4). Find coordinates once with Developer options → "Pointer location" and write them into the session's `conditions.txt`.
9. **No fabricated numbers.** A missing value is written as `missing` with the reason.

## 2. Frame budgets

| Rate | Budget |
|---|---|
| 60 Hz | 16.67 ms |
| 90 Hz | 11.11 ms |
| 120 Hz | 8.33 ms |

`gfxinfo` reports rendered frames and janky frames against the active rate; rendered FPS is not the refresh rate. Report both the percentiles and "Janky frames (%)".

## 3. Scenarios

Tools: **G** = `dumpsys gfxinfo` (reset → scenario → dump), **P** = Perfetto system trace (20 s), **A** = `am start -W`, **M** = `dumpsys meminfo`, **R** = request count (demoDebug `RovaHttp` log, or the backend log `~/rova-logs/api.log` in WSL for demoPerf), **B** = `dumpsys batterystats`, **L** = Layout Inspector (demoDebug only).

| ID | Scenario (TASK.md §27) | Steps | First-time / cached | Metrics | Tools | Status |
|---|---|---|---|---|---|---|
| S1 | Cold startup; first Home open | Force-stop; `am start-activity -S -W`; wait for Explore content | both | TTID (`TotalTime`), TTFD (`Fully drawn`), `bindApplication` length | A, P, logcat | TTID now on demoDebug only; demoPerf *(needs P0-01)*; TTFD *(needs P0-04)* |
| S2 | Warm and hot startup; repeated Home open | Home key, start again without `-S` (warm); app switcher back (hot) | cached | TotalTime | A | demoPerf *(needs P0-01)* |
| S3 | Bottom navigation switching; rapid repeated switching | (a) 20 switches Explore → Quiet Nearby → Offline Maps → Explore, 1 per second; (b) 20 taps in 4 s alternating two tabs | cached (content loaded) | frame p50/p90/p95/p99, janky %, missed deadlines; tap → first new frame; any delayed or queued response | G, P, screen recording | *(needs P0-01)* |
| S4 | Offline Maps tab with ≥ 2 installed packages | 10 round trips Explore ↔ Offline Maps | cached | janky %, `MapView`/EGL slices per visit, native + graphics memory after 10 trips | G, P, M | *(needs P0-01)*; after P1-07 the snapshot path |
| S5 | Explore first open and repeated open (artwork) | Cold start to Explore; then 5 revisits from another tab | both | main-thread decode slices; longest frame on entry | P, G | *(needs P0-01)* |
| S6 | Quiet Nearby and Settings entry (artwork) | Enter Quiet Nearby (light theme, Mountain and Beach); open Settings | both | main-thread decode slices; graphics memory | P, M | *(needs P0-01)* |
| S7 | Quiet Nearby opening | (a) Fresh process, open Quiet Nearby directly, wait 10 s; (b) fresh process, wait for Explore content, then open Quiet Nearby within 60 s, wait 10 s; (c) pull to refresh; (d) repeat (a) on a second process | both | API requests by path (`explore`, `quiet-nearby`, `destinations/{id}`, `crowd-alerts`, `wishlist`), concurrent `explore` requests in (a), time to first content, time to page 1 photos, frames during fill-in | R, G, P | R available now on demoDebug; G/P *(needs P0-01)*; after P1-05, (b) expects 0 extra `explore` |
| S8 | Destination detail opening | From Explore open the same destination 5 times (back between) | both | longest frame on entry, map preview creation slices | G, P | *(needs P0-01)* |
| S9 | Destination hero image bytes | Clear the perf install's data; open 5 named destinations | first-time | bytes downloaded (`adb shell dumpsys netstats detail` for the app UID before/after), hero load time | netstats, P | available now (bytes) |
| S10 | Destination list and image-heavy scrolling | Wishlist with ≥ 10 items: 5 flings down and up; My Footprints: scroll down and up 3 times | both | frame percentiles, janky %; `/api/v1/media/*` request count | G, R | *(needs P0-01)* for G |
| S11 | Returning to visited screens; background refresh | Visit all tabs, then revisit each; pull to refresh on Explore and Quiet Nearby | cached | requests per revisit (expected 0), skeleton shown or not, scroll position kept | R, screen recording | available now on demoDebug |
| S12 | App foreground return | Home and back 3 times within 1 minute | cached | `/entitlements` request count | R | available now |
| S13 | Destination → Crowd Insights → map | Open a destination, its crowd sheet, then its map | cached | `GET /destinations/{id}` count (expected 2 today: the destination screen and the crowd sheet each refresh, the map reuses the cached copy through `observeDestination(id).first()`; P1 does not change this; P2-16 targets 1) | R | available now |
| S14 | Map initialization; pan and zoom | Open the offline viewer (first time in process), then 10 s of pans and 2 pinch zooms; same on Map Discovery | both | time to first map frame; frame percentiles during gestures; `MapLibreMapHost.apply` main-thread time with location on | P, G | *(needs P0-01)*; renderer A/B *(P1-15)* |
| S15 | Search input | Type a 10-character query at normal speed | cached | frames during typing, requests (debounced, expected 1 per pause) | G, R | *(needs P0-01)* for G |
| S16 | Search result scrolling | Query with many results; 5 flings | cached | frame percentiles, janky % | G | *(needs P0-01)* |
| S17 | Bottom sheet open/dismiss | Sticker picker (Leave Footprint) open/close × 5; Crowd Insights open/close × 5 | cached | longest frame on open; janky % | G, P | *(needs P0-01)* |
| S18 | Slow network | API 33 emulator with `-netdelay gprs -netspeed edge` (or Android Studio emulator network profile), demoPerf x86_64; cold start with an expired token; open Explore and Quiet Nearby | both | splash duration, time to content, whether saved content is shown, number of `/auth/refresh` requests in the backend log (expected 1) | A, screen recording, backend log | *(needs P0-01)*; start-gate bound *(P1-14)*: about 3 s with a cached profile, 7 s worst case |
| S19 | Temporary network failure | Open Explore, then stop the backend (`demo-backend.ps1 stop`), pull to refresh, restart the backend, pull again | cached | content kept, error shown locally, recovery | screen recording | available now |
| S20 | Offline access | Airplane mode (keep `adb` over USB), cold start, visit tabs, an offline map package, a cached destination | cached | content shown and labelled as saved; crowd levels not shown as current after expiry | screen recording | available now |
| S21 | Memory pressure | Visit Explore, Quiet Nearby, Offline Maps, Creator, Settings; Home; `am send-trim-memory <pkg> RUNNING_LOW`, wait 10 s, `am send-trim-memory <pkg> HIDDEN` (the shell option for `TRIM_MEMORY_UI_HIDDEN`; confirm on the device, review C10), wait 10 s, return to the app | cached | PSS, Native, Graphics before/after trim; re-entry frames | M, G | available now; Creator trim *(P0-08)* |
| S22 | Extended usage | 30 minutes looping S3, S7, S10, S14 (5 min each, repeated) on battery | cached | thermal status over time; p90 frame time in the first vs last loop; PSS growth; GPS and CPU time | G, M, B, `dumpsys thermalservice` every 5 min | *(needs P0-01)* |

Run every scenario once with a functional check: the screen shows the same content as before the change and nothing is broken (no functional regression).

## 4. Command templates

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$pkg = "com.rova.app.demo.perf"
$out = ".agents\tasks\android-perf-audit\measurements\<label>"

# G: frames for one run of a scenario
& $adb shell dumpsys gfxinfo $pkg reset
#   ... run the scenario ...
& $adb shell dumpsys gfxinfo $pkg > "$out\gfxinfo-S3-run1.txt"

# S3 (b) rapid tab taps with fixed coordinates (fill in from Pointer location)
$tabA = "270 2300"; $tabB = "540 2300"
& $adb shell dumpsys gfxinfo $pkg reset
1..10 | % { & $adb shell input tap $tabA.Split(' '); Start-Sleep -Milliseconds 200; & $adb shell input tap $tabB.Split(' '); Start-Sleep -Milliseconds 200 }
& $adb shell dumpsys gfxinfo $pkg > "$out\gfxinfo-S3b-run1.txt"

# S10 flings
1..5 | % { & $adb shell input swipe 540 1900 540 500 120; Start-Sleep -Milliseconds 700; & $adb shell input swipe 540 500 540 1900 120; Start-Sleep -Milliseconds 700 }

# P: Perfetto with app sections (demoPerf is profileable, demoDebug is debuggable)
& $adb shell perfetto -o /data/misc/perfetto-traces/S5.pftrace -t 20s -a $pkg sched freq idle am wm gfx view input dalvik res memory binder_driver
& $adb pull /data/misc/perfetto-traces/S5.pftrace "$out\S5.pftrace"

# R on demoDebug (request log is DEBUG-only)
& $adb logcat -c
#   ... scenario ...
& $adb logcat -d -s RovaHttp | Select-String -SimpleMatch "--> " | Select-String "/api/v1/" > "$out\requests-S7.txt"
#   count per path ("--> METHOD url" is logged once per request; "<-- code METHOD url" is the response line)
#   the logger writes "--> METHOD host/path?query" with no scheme (RedactingHttpLogger.redact)
Get-Content "$out\requests-S7.txt" | % { if ($_ -match '--> (GET|POST|PUT|PATCH|DELETE) [^/\s]+(/\S*)') { "$($matches[1]) " + (($matches[2] -replace '\?.*','') -replace '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}','{id}') } } | Group-Object | Sort-Object Count -Descending | Format-Table Count, Name
#   sanity check: the table must not be empty when requests-S7.txt has lines; an empty table means the pattern did not match, not "0 requests"

# R on demoPerf: backend access log for the same time window
wsl -d Ubuntu -- tail -n 300 ~/rova-logs/api.log > "$out\backend-S7.log"

# Network bytes for the app UID
$uid = (& $adb shell dumpsys package $pkg | Select-String "userId=(\d+)").Matches[0].Groups[1].Value
& $adb shell dumpsys netstats detail | Select-String "uid=$uid" -Context 0,4 > "$out\netstats-before.txt"
```

The `RovaHttp` format comes from `android/core/network/src/main/kotlin/com/rova/core/network/http/RedactingHttpLogger.kt`: one `--> METHOD host/path?query [headers]` line per request attempt (no scheme; non-allowlisted query values print as `<redacted>`) and one `<-- code METHOD host/path (N ms)` line per response. The logger is installed as a **network interceptor** in DEBUG builds (`RovaHttpClients.kt:53`), so it sees every attempt: the authenticator's retry after a `401 token_expired` appears as a second `-->` line for the same path. Report those separately (look for a `<-- 401` line right before the repeat). Image requests through Coil use the same client and are logged too; the `/api/v1/` filter keeps only API calls (backend-served media under `/api/v1/media/` stays in, which S10 needs). The code comments at `RovaHttpClients.kt:23-24` ("It does not see DEMO traffic, which is answered before the network") and `BaseOkHttpClient.kt:9` predate ADR-A415, when DEMO answered requests in-process. Today DEMO talks to the real demo backend over HTTP, and no module contributes an interceptor to `@EnvironmentInterceptors` (only the `@Multibinds` declaration, `EnvironmentInterceptors.kt:27-30`), so the logger sees DEMO requests and this count method is valid (review C8).

## 5. Reading a Perfetto trace for this audit

In https://ui.perfetto.dev, pin the ROVA main thread and `RenderThread`:
- Frames: `Choreographer#doFrame` slices; anything above the budget for the active rate is a missed frame.
- Main-thread decodes (MED-01, MED-03): search `decodeBitmap|BitmapFactory|ImageDecoder` and check the thread.
- Asset lookups (MED-07): search `AssetManager`.
- Maps (MED-09, MED-10, BLD-05): search `MapView|NativeMapView|eglCreate|MapLibre`.
- Startup: `bindApplication`, `activityStart`, first `Choreographer#doFrame`.
- Data layer (NET-05): after P1-03, no JSON encode or mapping on the main thread. If needed, add temporary `androidx.tracing` sections in a local measurement build only and remove them afterwards.

## 6. Result format

Append one row per run to `.agents\tasks\android-perf-audit\measurements\results.csv`:

```
date,label,variant,compilation,device,android,refresh_mode,thermal_start,thermal_end,network,scenario,run,metric,value,unit,raw_file,notes
2027-01-05,M0,demoPerf,speed-profile,Nothing Phone (3a),16,adaptive-120,0,0,wifi-adb-reverse,S3a,1,janky_pct,missing,%,gfxinfo-S3-run1.txt,example row
```

The before/after table in [AUDIT_REPORT.md](AUDIT_REPORT.md) section H is filled only from this file.

## 7. Automated benchmarks *(needs P2-08)*

After the `:benchmark` module exists (approval required), the same scenarios become Macrobenchmark tests against `demoPerf`:
- `StartupBenchmark`: `StartupTimingMetric`, `StartupMode.COLD` and `WARM`, `CompilationMode.None()` vs `Partial()`, 10 iterations (S1, S2).
- `TabSwitchBenchmark`: `FrameTimingMetric` for S3 and S4.
- `QuietNearbyBenchmark`: `FrameTimingMetric` + `TraceSectionMetric` for S7.
- `ScrollBenchmark`: S10 and S16.
- A Baseline Profile is kept only if `Partial()` shows a measured gain over `None()` in startup or frame metrics; otherwise it is not added.
Macrobenchmark runs on API 23+ and Baseline Profile generation needs API 33+, so both work on every supported device (minSdk 33): the realme (API 35), the Nothing Phone (3a) (API 36) and an API 33 emulator.
