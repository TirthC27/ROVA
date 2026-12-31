# Proposed ADR amendments and Android documentation updates

Written 2026-12-31 under decision D11: `docs/ARCHITECTURE_DECISIONS.md` (also edited by the backend agent) and `docs/android/*.md` outside `performance/` are not edited by this work. Each entry names where it should go and why. Before applying one, confirm no one else is editing the destination, and change only the Android text.

## 1. ADR-A013: release-like demo performance build

**Destination:** `docs/ARCHITECTURE_DECISIONS.md`, after "ADR-A013: Strictly separated DEMO and LIVE modes".
**Rationale:** the demo flavour now has a second, non-debuggable variant, which the ADR does not allow for (BLD-01, BLD-03).

> ### ADR-A013 amendment (2026-12-30): release-like demo performance build
> * **Context**: Demo mode existed only as `demoDebug`. Debuggable builds run without R8 and without profile-guided compilation, so they cannot show real responsiveness on a device.
> * **Decision**: The demo flavour has two variants, `demoDebug` (default, development) and `demoPerf`. `demoPerf` uses the `perf` build type: R8 and resource shrinking as in release, not debuggable, profileable by shell, signed with the local debug key, application ID `com.rova.app.demo.perf`, ABIs `arm64-v8a`, `armeabi-v7a` and `x86_64`. It is for local performance testing and is never distributed. `demoStaging`, `demoRelease` and `livePerf` do not exist. `BuildEnvironment.PERF` exists only with `AppMode.DEMO`, and `AppConfigModule` refuses any other combination. Request logging stays DEBUG-only.
> * **Release safety**: `:core:demo` is added to demo configurations only. `scripts/verify-no-demo.ps1` checks the live classpaths, APK dex and R8 mapping, and fails if a demo staging, demo release or live perf variant exists.
> * **Consequence**: Performance numbers name the variant and compilation state and are never compared across variants without saying so.

## 2. ADR-A104: brand gate on LIVE app variants

**Destination:** `docs/ARCHITECTURE_DECISIONS.md`, after "ADR-A104: Release gate for brand placeholders".
**Rationale:** the gate hung on the `:core:brand` release variant, which `demoPerf` consumes, so no release-like demo build was possible.

> ### ADR-A104 amendment (2026-12-30): gate wired to distributable app variants
> * **Wiring**: `:app:preLiveReleaseBuild` and `:app:preLiveStagingBuild` depend on `:core:brand:verifyBrandAssets`. The `:core:brand:preReleaseBuild` hook is removed.
> * **Unchanged**: every LIVE release or staging APK still fails until A-BRAND-01 is resolved, with the same message.

## 3. ADR-A270: cache-first explore reads

**Destination:** `docs/ARCHITECTURE_DECISIONS.md`, after "ADR-A270: Read-through cache".
**Rationale:** explore can now show a saved copy without contacting the server, under the owner's freshness decisions (`phase2/C1_DECISIONS.md`, `phase2/P01_P03_DECISIONS.md`).

> ### ADR-A270 amendment (2026-12-30): cache-first explore reads within server and crowd freshness
> * **Decision**: With `RefreshPolicy.IfStale`, `CachedReads.stream` emits a decodable cached copy first and skips the network only while the copy is valid: the earlier of the envelope validity (server `stale_after`, or `generated_at + max_age_seconds`, or the 15-minute fallback) and the earliest `valid_until` of any embedded crowd condition. With `RefreshPolicy.Always` it emits no cached copy and returns what `read()` returns. A served-offline copy carries the network error (`Sourced.refreshError`). `read()` is unchanged for other callers. Mapping and JSON work run on the Default dispatcher. Explore is the only caller.
> * **Refresh**: revalidation is event-driven (start of Explore, return to it, area change, pull, reconnect), never timed, with no automatic retry after a failure. A background or pull refresh keeps the content on screen when the location fails or the error is not `NotFound`, `Forbidden` or `SessionExpired`. A saved copy is shown with its saved time.
> * **Device location**: the persisted `explore/device` copy (ADR-A271) is used only when the network fails. Cache-first reads for the device location use `DeviceAreaMemo`, an in-memory map of the last 4 feeds keyed by the 3-decimal rounded fix, never persisted.
> * **Invalidation**: sign-out clears the memo, and a result started before the clear is not stored. A successful `PATCH /me/preferences` invalidates `explore/*` and the memo.
> * **Crowd display**: a level is drawn as current only when `valid_until` is present and `now <= valid_until` (`CrowdCondition.currentLevelAt`). No crowd data is labelled "Live".
> * **Known exception**: Quiet Nearby does not show an expired saved feed before the network answers.
> * **Not changed**: `observeDestination` refreshes on every collection; Hidden Gems use `read()`. Live crowd reads are still never cached.

## 4. ADR-A416: cleartext host list

**Destination:** `docs/ARCHITECTURE_DECISIONS.md`, "ADR-A416: Demo-only cleartext network security config".
**Rationale:** documentation drift (BLD-12). The ADR lists four hosts, but `app/build.gradle.kts` (the owner's earlier change, not this work) generates an entry for the configured demo host only.

> ### ADR-A416 amendment (2026-12-30): cleartext for the configured demo host only
> * The generated demo config allows cleartext only to the host of the configured demo backend, and only when that host is local (`127.0.0.1`, `localhost`, `10.0.2.2` or a private-network IPv4 address). Otherwise no cleartext host is listed. It applies to both demo variants. Live variants never receive it.

## 5. Minimum Android version

**Destination:** `docs/ARCHITECTURE_DECISIONS.md`, as a new Android ADR.
**Rationale:** user decision (`phase2/MINSDK33_DECISION.md`). The full text is [MINSDK33_ADR_AMENDMENT.md](MINSDK33_ADR_AMENDMENT.md). Supported range: Android 13 to 17.

## 6. Android documentation updates

| Destination | Update | Rationale |
|---|---|---|
| `docs/android/ENVIRONMENT_SETUP.md` (minSdk row) | minSdk 33 (Android 13) | Says 26 |
| `docs/android/LANE_BRIEF.md` (toolchain line) | minSdk 33 | Says 26 |
| `docs/android/DEMO_MODE.md` | Add the `demoPerf` variant; contract 0.4.0; cleartext to the configured demo host only | New variant; says 0.3.0 |
| `docs/android/API_CONSUMPTION.md` | DEMO base URL is `rova.api.baseUrl.demo`; contract 0.4.0; Quiet Nearby detail lookups bounded to 3 in flight | Says `demo.rova.invalid` and 0.2.0 |
| `docs/android/LOCAL_DATA_AND_CACHING.md` | Cache-first explore rule, device-area memo and its invalidation, crowd display rule, owner photos kept in memory only, offline map previews under `files/offline_maps/.previews/` | New behaviour |
| `docs/android/TEST_REPORT.md` | Add 2026-12-31: 903 unit tests, 0 failures, 8 skipped; brand gate wiring; `demoPerf` build; 36 goldens still failing | New results |
