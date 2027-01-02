# Device test requirements (Agent H)

No Android device, emulator or SDK was available in this audit (TEST-4013, TEST-4014, TEST-4015 BLOCKED). Nothing in this audit is a device measurement. This file says what must be measured on the primary device, **Nothing Phone (3a)**, before any performance claim is made, and which audit statement each measurement confirms or refutes. Agent T consolidates it into `11-testing/ANDROID_LOCAL_TEST_HANDOFF.md`.

## 1. Setup

- **Build**: `:app:assembleLiveDebug` for request logging (the DEBUG redacting logger is a network interceptor and logs every attempt, `core/network/.../http/RovaHttpClients.kt:51-55`), plus a non-debuggable, release-configured build for frame and startup timing (debuggable builds distort both). Build outside the worktree.
- **Backend**: a local backend with synthetic data (`docs/android/DEMO_BACKEND_SETUP.md`), BestTime **disabled** (`ROVA_BESTTIME_ENABLED=false`; demand requests then return `provider_disabled` and cost nothing). Never point a test build at a production key.
- **Data sets**: (a) empty catalogue, (b) a launch-area catalogue with photos once Workflow 2 has produced one, (c) at least 3 users saving the same places so Nearby Favourites and the Quiet Nearby hero exist (needs 3 distinct savers, FINDING-511).
- **Tools**: `adb shell am start -W` (startup), `adb shell dumpsys gfxinfo <package> framestats` and Perfetto traces (frames), `adb shell dumpsys meminfo <package>` and the Android Studio memory profiler (memory), the debug network log or Android Studio Network Inspector (requests and bytes), backend access logs (server-side request counts). There is no macrobenchmark module or baseline profile in the snapshot (PERFORMANCE_REGRESSION_RISKS.md R12); either add one in Workflow 3 or run these steps by hand.
- **Network conditions**: normal Wi-Fi; a throttled profile (router traffic shaping or a throttling proxy) with high latency and low bandwidth; airplane mode; a connection that drops mid-request.
- Record the display refresh rate in use (`adb shell dumpsys display`) with every frame measurement; the frame budget depends on it.

Pass thresholds are product decisions and are not set here. As a reference, Google Play's Android vitals count frames over 16 ms as slow and over 700 ms as frozen.

## 2. Measurements

| ID | What | Steps | Record | Confirms or refutes |
|---|---|---|---|---|
| START-1 | Cold and warm start to first Explore content | Force-stop, then launch 10 times cold and 10 times warm; signed in; with and without an expired access token; normal and throttled network | `TotalTime`, time to splash dismissal, time to Explore content; requests before first content | Splash gate bound (up to about 4 s plus a token refresh, R13); request order in NETWORK_REQUEST_MATRIX.md (cold start row) |
| NAV-1 | Bottom-tab smoothness | Switch Explore → Quiet Nearby → Offline Maps → Explore 20 times quickly, after a first visit to each | slow and frozen frames, jank per switch; requests per switch (expected 0) | Tab state retention sends no requests (static) |
| QN-1 | First Quiet Nearby open | Fresh process; data set (c); normal and throttled network; with BestTime disabled, and separately against a backend whose fake provider adds a delay (backend test harness only, never a real key) | time from tap to hero visible; time to alternatives; whether "alternatives unavailable" appears | FINDING-4000 (render waits for demand; 30 s read timeout) |
| NET-1 | Requests per journey | Run each journey in NETWORK_REQUEST_MATRIX.md §2 once; count requests in the debug log and the backend log | request list per journey, duplicates, bytes | Static counts in the matrix; FINDING-522 (duplicate `/explore`), FINDING-523 (Quiet Nearby up to about 13 requests), FINDING-535, FINDING-536 |
| IMG-1 | Image bytes and decode | Data set (b); open Explore (Plus hero), Quiet Nearby, a destination hero, Hidden Gems | bytes per image (thumbnail and original), decode time, memory after 50 images | FINDING-527 (hero originals), R1 |
| IMG-2 | Image cache reuse | Revisit the same screens after 1 min and after a process restart | network bytes on revisit | Coil default caches are effective (A5 in CACHE_COHERENCE_AUDIT.md) |
| IMG-3 | Asset lookup on first composition | Private-variant build that bundles `assets/nearby`; trace the first scroll of photo cards | main-thread time in `AssetManager.list` | R11 (hypothesis) |
| MEM-1 | Memory | After visiting every tab and 20 destinations; after 30 min of use | PSS, Java heap, graphics; growth over time | Retained tab ViewModels and image caches stay bounded |
| BG-1 | Background and foreground | Leave Quiet Nearby open, background the app for 70 min, return | requests on return (expected: entitlements only); crowd labels shown | FINDING-514, FINDING-521 |
| FRESH-1 | Crowd expiry on screen | Data set with a crowd row valid for 2 min; keep the screen open 5 min; then navigate away and back | when the level disappears | FINDING-514; DATA_FRESHNESS_AUDIT.md §3 |
| FRESH-2 | Response reuse vs item expiry (after any FINDING-522 fix) | Reuse a stored Explore response within 300 s that holds a crowd item valid for 60 s | the item must show as unavailable after 60 s | R7 |
| PROC-1 | Process recreation | Developer option "Don't keep activities" and `adb shell am kill` while in the background; return to Quiet Nearby and a destination | requests on return; whether `fetch=demand` is sent again | FINDING-524 |
| SLOW-1 | Slow and failing connectivity | Throttled profile; a request dropped mid-flight; airplane mode during refresh | which state is shown; whether valid content stays; retries | `CachedReads` offline behaviour; no automatic retry loops |
| PRE-1 | Prefetch sizing | Scroll Local Awareness, Community Footprints and (when it exists) the Explore card list; record scroll speed and time-to-visible for new cards | items visible per second; time to image visible | Batch size in PREFETCH_AUDIT.md §3 |
| PAID-1 | Demand requests from the app | With BestTime disabled on the backend, run every journey and count `fetch=demand` in the backend log | demand requests per journey | Static list in PAID_API_CONSUMPTION_AUDIT.md §3 |

## 3. Evidence to hand back

For each ID: build variant and commit, device and Android version, refresh rate, network profile, raw tool output (gfxinfo, trace, meminfo, request log with tokens and coordinates removed), and the backend log excerpt. Results become RUNTIME VERIFIED evidence for the findings listed in the last column; without them those findings stay STATICALLY VERIFIED.
