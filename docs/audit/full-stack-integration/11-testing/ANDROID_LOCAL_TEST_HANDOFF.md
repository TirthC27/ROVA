# Android local and device test handoff (Agent T)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. **Nothing Android has been run on a device or emulator.** This is what a person with an Android SDK and the primary device, **Nothing Phone (3a)**, needs to run. It consolidates TEST-500 to 503, 2509, 3009, 3516, 4013 to 4015 and 4516, `08-performance/DEVICE_TEST_REQUIREMENTS.md`, `07-integration/RUNTIME_TEST_RESULTS.md` §6 and `09-reliability/ERROR_HANDLING_MATRIX.md`.

## 1. Setup

| Item | Value |
|---|---|
| Source | The audited commit. Build from a copy outside the audit worktree |
| JDK / Gradle | 21 / wrapper 9.6.0 |
| SDK | `platforms;android-37.2`, build-tools 36.0.0 (`docs/android/CLOUD_SDK_SETUP.md`). A person must accept the licence |
| SDK levels in source | minSdk **26**, targetSdk 36. A minSdk 33 decision is not in the snapshot (`00-preflight/REPOSITORY_SNAPSHOT.md`) |
| Backend | Local demo backend: `docs/android/DEMO_MODE.md` and `docs/android/DEMO_BACKEND_SETUP.md`, seeded with `python -m app.demo.seed --reset` (`--with-maps` for offline maps). Keep `ROVA_BESTTIME_ENABLED=false`. Never use a production key |
| App variant for journeys | `:app:assembleDemoDebug`; `adb reverse tcp:8000 tcp:8000` (or `rova.api.baseUrl.demo` over Wi-Fi). It has the debug request log |
| App variant for timing | A non-debuggable, release-configured build. Debuggable builds distort startup and frames |
| Live variants | Allow HTTPS only and need Google OAuth client IDs (FINDING-509, 2017). Demo results do not prove live sign-in, billing or push |

## 2. Host-side checks (no device)

Run each line separately from `android/`.

```bash
F="--no-daemon --console=plain --no-configuration-cache --continue -Pandroid.builder.sdkDownload=false -Porg.gradle.java.installations.auto-download=false"
sh ./gradlew $F -Proborazzi.test.verify=true testDebugUnitTest :app:testDemoDebugUnitTest :app:testLiveDebugUnitTest
sh ./gradlew $F lintDebug :app:lintDemoDebug :app:lintLiveDebug verifyExcludedFeatures :core:network:verifyContractPin
sh ./gradlew $F :app:assembleDemoDebug
sh ./gradlew $F :app:assembleLiveDebug
sh ./gradlew $F connectedAndroidTest     # device connected; 13 instrumented tests
```

Record pass, fail and skip counts. `CatalogueRouteCaptureTest` is skipped unless the instrumentation argument `captureCatalogueRoutes=yes` is passed.

## 3. Journey checks on the device (TEST-3516, 3009, 2509)

| Journey | Check |
|---|---|
| S17-01 / 02 | Sign-in, setup, location granted and denied; "Choose area"; pick "South Goa" and note the places (FINDING-3502). Try to return to device location (FINDING-500) |
| S17-03 | Explore shows a hero and three entry cards only (FINDING-510) |
| S17-06 / 10 | Quiet Nearby with the demo fix: compare each alternative's distance with the map (FINDING-3500); look for repeated names (FINDING-3501); alternative photos and credits (FINDING-2500) |
| S17-07 / 08 / 09 | Crowd labels Live, Estimated, Typical, Closed, Unavailable; whether "Simulated" appears (FINDING-525); opening hours |
| S17-11 | Search "load more": no crash and no repeated rows (FINDING-1012) |
| S17-13 | Save, kill the app, reopen; sign in on a second device; a user with more than 100 saves (FINDING-1000) |
| S17-14 | Post and edit a footprint; photo while pending review (FINDING-512) |
| S17-17 | Edit profile, kill, reopen |
| S17-22 | Shorten `ROVA_ACCESS_TOKEN_TTL_SECONDS`, wait, act: silent refresh. Revoke the session server-side: Sign-in with a cleared back stack |
| Empty states | Against an empty catalogue: every tab and Offline Maps (`06-data-readiness/EMPTY_EXPERIENCE_AUDIT.md`) |
| Contract fixtures | Serve `05-contracts/CONTRACT_TEST_FIXTURES/` from a local mock server (see that folder's README) |

## 4. Performance and resource measurements (TEST-4013 to 4015)

Full steps and the statement each one confirms are in `08-performance/DEVICE_TEST_REQUIREMENTS.md`. Record the refresh rate (`adb shell dumpsys display`) with every frame result. Pass thresholds are a product-owner decision; none is set.

| §21 requirement | ID | Summary | Tool |
|---|---|---|---|
| Startup; cold and warm start | START-1 | 10 cold and 10 warm launches to first Explore content, with and without an expired token | `adb shell am start -W`, Perfetto |
| Bottom-nav smoothness; frame timing; dropped frames | NAV-1 | 20 quick tab switches after a first visit; expect no requests | `adb shell dumpsys gfxinfo <package> framestats`, Perfetto |
| Cold and warm navigation | QN-1, NAV-1 | First Quiet Nearby open in a fresh process against later opens | Perfetto, request log |
| Request duplication | NET-1, PAID-1 | Requests per journey, including `fetch=demand` | Debug log, backend log |
| Image loading | IMG-1 to IMG-3 | Bytes, decode time, cache reuse | Network Inspector |
| Memory | MEM-1 | All tabs and 20 destinations; after 30 minutes | `adb shell dumpsys meminfo <package>` |
| Background refresh | BG-1, FRESH-1, FRESH-2 | 70 minutes in background; a crowd row valid for 2 minutes | Request log, screen |
| Slow connectivity | SLOW-1 | Throttled link, dropped request, airplane mode during refresh | Throttling proxy |
| Process recreation | PROC-1 | "Don't keep activities" and `adb shell am kill` | Request log, screen |
| Prefetch sizing | PRE-1 | Scroll speed and time to image on long lists | Screen recording |

## 5. Failure and location modes (TEST-4516)

1. `/auth/refresh` answering 503 and 429 with a cached Explore. Today's code is expected to show "session expired" (FINDING-4502).
2. Drop the response of `POST /footprints`, then retry: expect the defect in FINDING-4505.
3. Drop the response of `POST /me/delete`, then retry (FINDING-4504).
4. Captive-portal response (HTML 200 or 302) with cached Explore (FINDING-4512).
5. Approximate-only grant, location services off, denied, indoor timeout, revocation in Settings, on Explore, Quiet Nearby, Leave Footprint and Post Tip (FINDING-4508, 4509).
6. Airplane mode toggled during a refresh: the session is kept.
7. Export data, then log out: check whether the export file remains (FINDING-4510).
8. Queue a save offline, log out, sign in: check whether it was sent (FINDING-4516).
9. Background location prompts and order on the installed Android version (FINDING-4501).

## 6. Evidence to hand back

For each ID: commit, build variant, device model and Android version, refresh rate, network profile, raw tool output and the matching backend log lines. Remove tokens, coordinates and personal data first. A finding becomes RUNTIME VERIFIED only with this evidence.
