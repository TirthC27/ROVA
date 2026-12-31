# ROVA Android performance audit report

Date: 2026-12-29. Branch `android/initial`, HEAD `18f170a888c4627eb2f9b72a3b715b2c4f635f4f`, plus the user's uncommitted working tree (155 dirty or untracked files under `android/`, snapshot in `.agents/tasks/android-perf-audit/snapshot/`, still `UNCHANGED 155` when this report was written).

> **Implementation status (2026-12-31):** see [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for what is implemented, measured, open and how to roll back. The sections below, including H and "Remaining limitations", record the audit before implementation.

Status: **revision 5 (phase 2).** Revision 5 is the final targeted pass on the plan review findings P-01 to P-10 (`phase2/plan-review/plan-review.rev4.md`), using the user's rules in `phase2/P01_P03_DECISIONS.md`; section L.7 records it, and `phase2/FINDING_REGISTER.md` lists every finding so far. The backend handoff is still absent, so the freshness source is unchanged. Revision 4 answers the plan review (`phase2/plan-review/plan-review.md`, findings F1 to F11); section L.6 records it. The backend handoff `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md` was checked again for revision 4 and is still absent, so the freshness source is still the user's decisions in L.5. Revision 3 answers the second review (`review/audit-review.md`, findings C1 to C10) and the user's phase 2 instructions (`TASK_PHASE2.md`); section L records it. C2 and the LOW findings are resolved. C1's figures are corrected and the freshness concepts are separated. The backend handoff the user named is not in this checkout, so the user answered the questions in section L.2 (`phase2/C1_DECISIONS.md`, binding). Section L.5 records the decisions and the resulting design. C1 is resolved, and no item is on hold any more. Revision 2 answered the independent review (Opus and Sonnet, verdict CHANGES_REQUESTED, findings F-01 to F-24); section K lists how each finding was resolved. No existing file under `android/`, `backend/` or `contracts/` was modified, and no shared document was edited. A stray untracked file, `android/AUDIT_REPORT.md` (6 bytes, content `1.11.0`, created 2026-12-29 15:39:56, not in the snapshot), was verified as a workflow artifact and deleted by the orchestrator before phase 2 with the user's permission (`TASK_PHASE2.md` section 3). The phase 2 preflight (`phase2/preflight.md`) shows all 155 pre-existing android files `UNCHANGED` and no other `android/` row.

Sources:
- Baseline: [`baseline/BASELINE.md`](../../../.agents/tasks/android-perf-audit/baseline/BASELINE.md) (build-time and static measurements only).
- Area reports: [`audit/build.md`](../../../.agents/tasks/android-perf-audit/audit/build.md) (BLD-), [`audit/ui.md`](../../../.agents/tasks/android-perf-audit/audit/ui.md) (UI-), [`audit/media.md`](../../../.agents/tasks/android-perf-audit/audit/media.md) (MED-), [`audit/data.md`](../../../.agents/tasks/android-perf-audit/audit/data.md) (NET-). They hold the long-form evidence. This report consolidates them, re-checks the claims the plan depends on against the code, and resolves the contradictions between them (section C.0).
- Companion documents: [ROADMAP.md](ROADMAP.md), [BACKEND_HANDOFF.md](BACKEND_HANDOFF.md), [NOTHING_PHONE_3A_TESTING_GUIDE.md](NOTHING_PHONE_3A_TESTING_GUIDE.md), [BENCHMARKING.md](BENCHMARKING.md).

Paths below are relative to `android/` unless they start with `docs/`, `backend/` or `contracts/`.

Evidence words used throughout:
- **Verified**: read in the code or computed from files on disk.
- **Suspected**: likely from the code, but the runtime cost was not measured.
- **Missing**: no measurement exists. No number in this report was estimated and presented as measured.

---

## A. Executive summary

**Architecture.** ROVA is a 38-module Gradle project (`:app`, 17 `:core:*`, 20 `:feature:*`) on Kotlin 2.4.21, AGP 9.5.3, Compose BOM 2026.12.00 (Compose 1.13.1, Material3 1.5.0), Navigation Compose 2.10.2 with type-safe routes, Hilt 2.61, Room 2.8.5, OkHttp 5.5.1 / Retrofit 3.0.0, Coil 3.7.0 and MapLibre 13.8.0. minSdk 26, targetSdk 36, compileSdk 37.2. The pattern is MVVM with one `StateFlow<UiState>` per ViewModel, repositories in `:core:data` and a Room JSON document cache (`CachedReads`, ADR-A270). The architecture is sound for this app. Nothing found justifies a rewrite or a new architectural layer.

**What makes the app feel slow today, in the order the evidence supports:**

1. **Only a debuggable build exists for demo testing** (Known Finding 1, verified). `demoDebug` is debuggable, unshrunk (26 dex files, 86.6 MB raw) and gets no profile-guided compilation. R8 shrinks the same code to 6.4 MB raw in one dex file. Every impression the user has formed on the Nothing Phone (3a) comes from the slowest possible build. A release-like `demoPerf` build is the first deliverable. Two code gates and a lint error block it today (BLD-03, BLD-15).
2. **Full-size photographic PNGs are decoded on the main thread during composition** (Known Finding 3, verified code path). `RovaArtwork` uses `painterResource`. The 13 large PNGs each decode to 6.0 MiB (about 1.57 MP each, `drawable-nodpi`). Explore decodes two of them on every visit for every non-Plus user. Quiet Nearby decodes one, plus up to two 6 MiB postcard atlases on its fallback path. The fix uses Coil, which the app already ships.
3. **Bottom-navigation cost now comes from rebuilding the tab, not from the fade.** The reported 700 ms fade (Known Finding 2) existed at HEAD (`NavHost` at `RovaAppShell.kt:153` with library-default transitions) and is **already removed in the user's uncommitted working tree**: all six transitions are `None`, `RovaAppShell.kt:169-176` (verified). What remains on a tab switch: a full recomposition of the tab root (ViewModels and scroll positions are kept, verified), the main-thread decodes above, two live MapLibre `MapView`s rebuilt on every Offline Maps visit, and a 380 ms content reveal (`TabReveal.kt:21`) that replays on every switch.
4. **Saved content waits for the network** (Known Finding 4, verified). `CachedReads.read` (`CachedReads.kt:55-72`) always calls the network first and reads Room only in `onFailure`. Explore and Quiet Nearby show skeletons for one round trip on every cold start, and for up to the 15 s connect timeout on a network that stalls.
5. **Quiet Nearby sends up to 35 API requests on first open** (Known Finding 5, verified by code count, not measured on device). The contract's `QuietAlternative` has `primary_photo_url` without attribution (`contracts/openapi.yaml:9408-9412`), so the client fetches the full destination detail of every alternative to get a credited photo (`QuietNearbyViewModel.kt:237-255`), with no de-duplication across the three carousel pages and no concurrency bound.

**Compatibility update (2026-12-30).** By user decision, minSdk is now 33 and the supported range is Android 13 to 17 (`phase2/MINSDK33_DECISION.md`; [MINSDK33_ADR_AMENDMENT.md](MINSDK33_ADR_AMENDMENT.md)). Android 10, 11 and 12 are no longer supported. Every "Android 10/11" or "API 29/30" note in this report and in the roadmap is historical and is no longer an acceptance criterion. The testing matrix is realme RMX3782 (API 35, budget), Nothing Phone (3a) (API 36), an API 33 emulator (floor, functional only) and the API 36 emulator. The paragraph below is the original audit text.

**Compatibility risks (original audit, minSdk 26).** minSdk 26 covers Android 10 and 11, and no dependency raises it (the demoDebug manifest merge at minSdk 26 succeeds). The main risk is MapLibre 13.8.0's default artifact: its manifest requires Vulkan 1.0.3 (`android.hardware.vulkan.version`, verified in the merged manifest), and Android 10/11 budget GPUs often have weak Vulkan drivers or none. No real-time blur or `RenderEffect` exists, so the visual language renders the same on API 29/30. `backup_rules.xml`, which only Android 11 and lower read, has five lint-fatal errors.

**Strategy.**
- P0: build `demoPerf` (release-like, debug-signed, demo-only), measure on it, and remove main-thread artwork decoding. Bound the Creator stage cache (112 MB fixed cap).
- P1: cache-first Explore presentation within server and crowd freshness, the Quiet Nearby request fix (client side now, backend field later), shorter tab reveal, static Offline Maps thumbnails, lazy MapLibre init, a bounded start gate, and the measurement hooks.
- P2/P3: refinements, a Baseline Profile only after a measured benefit, asset recompression, motion polish.
- **No new runtime library is proposed for P0 or P1.** Coil, MapLibre `MapSnapshotter`, coroutines `Semaphore` and Room are already in the app. P2 proposes one Gradle plugin (`androidx.baselineprofile`) and one test module, behind a measurement.
- Items that change what the user sees, the build's release-safety wiring, a dependency, or product behavior are marked for approval in the roadmap.

**Measurements.** Every number in this report is build-time or static. **No runtime measurement exists** (startup, frames, memory, network counts). The phone was in personal use, the demo backend was unreachable, and then the phone disconnected (baseline section 7). The testing guide gives the exact procedure. Before-and-after comparisons (section H) wait for implementation.

**Independent review.** Revision 1 was reviewed by Claude Opus and, as the independent second reviewer, Claude Sonnet 5.6 (TASK.md Part 2 section 3). Their consolidated findings are in [INDEPENDENT_REVIEW.md](INDEPENDENT_REVIEW.md) and `.agents/tasks/android-perf-audit/review/audit-review.md`. The three HIGH findings were a rollback procedure that could delete a source file, a start-gate timeout that could not bound a non-cancellable refresh, and a cache-first detail read that could hide crowd levels for minutes. All three changed the plan (section K). Agreement between models is not evidence. Every expected improvement in the roadmap is a hypothesis with a named measurement.

---

## B. Current architecture

### B.1 Modules and navigation

```mermaid
flowchart TB
  subgraph app[":app"]
    MA["MainActivity<br/>(splash keep-on-screen until startRoute)"] --> Shell["RovaAppShell<br/>Scaffold + RovaNavigationBar"]
    Shell --> TR["TabReveal (380 ms)"] --> NH["NavHost (all transitions None)"]
  end
  NH --> Ex[":feature:explore<br/>ExploreRoute (tab, anchor)"]
  NH --> QN[":feature:quietnearby<br/>QuietNearbyRoute (tab)"]
  NH --> OM[":feature:offlinemaps<br/>OfflineMapsRoute (tab)"]
  NH --> Push["pushed routes: destination, search, wishlist,<br/>creator, settings, profile, plus, ..."]
  Ex & QN & OM & Push --> UI[":core:ui / :core:designsystem"]
  Ex & QN & OM & Push --> Data[":core:data"]
  OM & Push --> Maps[":core:maps (MapLibre, TextureView)"]
  Data --> Net[":core:network (Retrofit/OkHttp)"]
  Data --> DB[":core:database (Room cache)"]
```

- Navigation Compose 2.10.2, type-safe `@Serializable` routes (`core/navigation`). Three tab roots: Explore, Quiet Nearby, Offline Maps (`RovaAppShell.kt`, `TopLevelTab`).
- Tab switch: `navigateToTopLevel` (`RovaAppShell.kt:262-267`) uses `popUpTo<ExploreRoute> { saveState = true }`, `launchSingleTop`, `restoreState`. Saved entries keep their `ViewModelStore` and saveable state. **Tab ViewModels are not recreated, no tab refetches because it was reopened, and scroll positions are restored** (verified: both tab VMs load in `init` only; `rememberScrollState`, `rememberPagerState` and `rememberLazyListState` are saveable).
- The NavHost composes only the current entry. Leaving a tab disposes its composition, so returning recomposes it from scratch, including every `remember`ed `painterResource` decode and every `AndroidView` map.
- Transitions: none (working tree). The content reveal `TabReveal` wraps the NavHost and plays a 380 ms staggered rise each time `tabSelection` increments, which only happens on tab taps (`RovaAppShell.kt:151-152`).
- Bottom bar: `WaveNavigationBar`, a spring animation read only in the draw phase (verified, well built, keep).

### B.2 State management

- One `MutableStateFlow` of a screen-level `data class` per ViewModel (for example `QuietNearbyUiState`), collected with `collectAsStateWithLifecycle`. Loading, content, offline and error use the shared `UiState` from `:core:ui`.
- Content is kept during reloads (`ExploreViewModel.loadingUnlessContent`, Quiet Nearby `load()` guard at `QuietNearbyViewModel.kt:169-171`). Skeletons appear only on the first load. Pull to refresh is non-blocking.
- Compose compiler (baseline section 5): strong skipping on. 389 named composables, 325 restartable and all 325 skippable, 59 unstable parameters, 104 classes inferred unstable. Strong skipping compares unstable parameters by identity, so what matters is whether ViewModels re-create model objects needlessly. Quiet Nearby does (UI-S1).

### B.3 Data flow, networking and caching

```mermaid
flowchart LR
  VM["ViewModel (viewModelScope = Main.immediate)"] --> Repo["Network*Repository"]
  Repo --> CR["CachedReads.read()"]
  CR -->|"1. always first"| Net["safeApiCall -> Retrofit -> @ApiHttpClient"]
  Net -->|"success"| Put["DTO->domain map + JSON encode (on Main) -> Room upsert"]
  Net -->|"Offline / 5xx / 429"| Cache["Room get -> JSON decode (on Main) -> served offline"]
  Coil["Coil ImageLoader"] --> Base["@BaseOkHttpClient (shared pool, 5 calls per host)"]
  Net --> Base
  MapLibre --> MapsHttp["@MapsHttpClient (separate client)"]
```

- One base OkHttp client (connect 15 s, read 30 s, call 60 s, `retryOnConnectionFailure`), shared by the API client and Coil, so images and API calls share the default dispatcher limit of 5 concurrent calls per host. No `okhttp3.Cache` (correct: responses are personalised and bearer-authenticated).
- `CachedReads` stores DTO JSON in Room `cached_documents` with server freshness (`stale_after` is 300 s for explore and discovery lists in the backend). Live crowd data, heatmaps, predictions and Quiet Nearby are never cached. Device-location results use the fixed key `explore/device` with no coordinates (ADR-A271).
- Retrofit decodes bodies on OkHttp threads. DTO-to-domain mapping, JSON encoding for the cache and cache decoding run on the caller, which is `Dispatchers.Main.immediate` (NET-05, verified: no dispatcher is injected into `CachedReads`).
- WorkManager only for queued user-data sync and offline map downloads. No polling loops.

### B.4 Rendering and image pipeline

```mermaid
flowchart LR
  subgraph today["Today"]
    R["RovaArtwork / PostArtwork / StickerArt / Postcard"] --> PR["painterResource / imageResource<br/>sync decode in composition (main thread),<br/>full pixels (drawable-nodpi)"]
    P["Remote photos"] --> AI["Coil AsyncImage<br/>off-main decode, downsampled,<br/>memory + disk cache, HARDWARE bitmaps"]
    FM["Owner-only footprint photos"] --> BYTES["LaunchedEffect GET -> ByteArray -> Coil<br/>(no cache, refetched per composition)"]
  end
```

- Remote photos are already right: Coil 3.7.0 singleton (`RovaApplication.kt:39-43`), default memory cache (20% of the memory class, 15% on low-RAM devices), disk cache (2% of free space, 10 to 250 MB), 200 ms crossfade skipped on memory hits, hardware bitmaps on API 26+.
- Bundled artwork is not: 147 packaged raster files, 49.1 MB on disk, 140.8 MB if all were decoded (baseline section 4).
- Maps: MapLibre `MapView` in `TextureView` mode inside `AndroidView` (`MapLibreMapHost.kt:60`), one native view per `RovaMap`. MapLibre is initialized on the main thread in `Application.onCreate` (`RovaApplication.kt:36`).
- Graphics: no blur or `RenderEffect`. "Glass" surfaces are translucent fills. Several tab roots stack 3 to 5 full-screen fills (UI-G1, suspected minor). Generic path clips (organic shapes) cost more before API 33 (UI-G2, suspected, measure first).
- Refresh rate: the app sets no frame-rate preference (verified). The system's adaptive policy applies, which is correct.

---

## C. Detailed findings

### C.0 Reconciliation of the area reports

The area reports were written in parallel. Where they disagree, this report uses the reading below, checked against the code or the baseline.

| Topic | Disagreement | Resolution and evidence |
|---|---|---|
| Has R8 ever run? | build.md (BLD-02): never, blocked by the brand gate. | **R8 has run.** The baseline built `liveRelease` with the brand gate skipped. `minifyLiveReleaseWithR8` succeeded with no missing-class errors, and the build then failed at `lintVitalLiveRelease` on `backup_rules.xml` (baseline section 2). Runtime correctness under R8 is still untested. The lint error is a new finding (BLD-15). |
| Baseline profile in the APK | build.md: no `baseline.prof`. | True for debug. The release APK carries `assets/dexopt/baseline.prof` (10,345 B) merged from AndroidX library profiles (baseline section 1). An app-owned profile does not exist. |
| Decoded size of the large PNGs | ui.md says ~6.3 MB, baseline and media say 6.00 MiB. | Same bytes. For example `gems_valley.png` is 1526 × 1030 × 4 = 6,287,120 B, which is 6.29 MB or 6.00 MiB. This report uses MiB. |
| When Explore shows `gems_valley.png` | media.md: only while `featured == null` (loading or no gem). ui.md: always for free users. | **ui.md is right.** `ExploreScreen.kt:194` sets `featured = state.featured?.takeIf { state.heroAccess == HeroAccess.GRANTED }`, so for every non-Plus user `featured` is null and the hero always draws `gems_valley` (`:212`). |
| Priority of `AssetManager.list("nearby")` | UI-I1: Medium, P1. MED-07: Low, P2. | **P1, severity Low.** The cost per call is small but it runs on the main thread in composition for each list item and each tile, and the fix is a few lines in two files. |
| Removing eager MapLibre init | BLD-05: P1, risk Low. MED-14: P2, risk Medium (MapLibre statics might be used before a map exists). | **P1, risk Low.** Only three files import `org.maplibre` in `src/main`: `MapLibreSetup.kt`, `MapControls.kt` and `MapLibreMapHost.kt`, and the host calls `setup.ensureInitialized()` before creating a `MapView` (`MapLibreMapHost.kt:53`). `OfflineRegionManager.recover()` (`MapsModule.kt:107`) does not touch MapLibre. A future `MapSnapshotter` user must call `ensureInitialized()` first (roadmap P1-07). |
| Release-like demo mechanism | BLD-03: new `BuildEnvironment.PERF`. NET-16: a `BuildConfig` flag `ALLOW_DEMO_CLEARTEXT_HOST`. | **`BuildEnvironment.PERF`.** No `when` over `BuildEnvironment` exists, so adding a value breaks nothing (verified: the enum is referenced only in `AppConfigModule.kt:31-32`, `ApiBaseUrl.kt:32`, `RovaHttpClients.kt:52` and tests). One enum keeps the three environment rules (demo allowed, cleartext allowed, request logging) in the places that already decide them, and the cleartext host stays limited by the generated demo network security config (ADR-A416). |
| Splash timeout location | BLD-06: `withTimeoutOrNull` in `AppShellViewModel.decideStart`. NET-08: in `DefaultSessionRepository.restore`, timeout mapped to `RefreshOutcome.Transient`. | **In `restore()`, but neither reading works as written** (review F-02). `refresh()` runs in `withContext(NonCancellable)` (`DefaultSessionRepository.kt:226`), so a timeout around it waits for the network anyway, and cancelling the rotation would lose a used refresh token. The plan starts the rotation in an application-scoped `async` and waits for it with a 3 s bound; on timeout the stored session is published and the rotation finishes in the background (ROADMAP P1-14). |
| Cache-first destination details (NET-17) | data.md: `observeDestination` should refresh only when stale. | **Deferred to P2-16** (review F-03). Details have no server freshness, so "stale" would mean the 15-minute client fallback, a client value with no server basis (corrected in revision 3, review C1: the embedded crowd's own validity is `as_of` + 60 minutes by default, not 120 s; section L.1). `observeDestination` keeps refreshing on every collection until backend H-5 adds detail freshness. |
| Single-flight for `/explore` (NET-03) | data.md: a `Map<CacheKey, Deferred>` in `CachedReads`. | **Not in P1** (review F-04, F-05). Sequential reuse is covered by the fresh cache and the device-area memo. A shared in-flight map needs an owning scope, waiter counting, removal and account isolation, which no measurement justifies yet (ROADMAP P2-17, only if S7 shows concurrent duplicates). |
| Alternatives re-sorted after photos arrive | UI-L1: fix it (layout shift). NET-13: product decision (the client sort overrides the server's verified-first ranking). | **Product decision, recommended fix: drop the client re-sort** (`QuietNearbyViewModel.kt:253`). It removes the layout shift and restores the server ranking. It changes visible ordering, so it needs approval. |
| Screenshot goldens and async artwork | MED-01: Roborazzi goldens will change or go blank. | **No golden is expected to change.** The designsystem goldens render the debug component catalog, which never calls `RovaArtwork` (grep of `core/designsystem/src/debug`), and its `RovaStateView` sample uses `StateViewKind.OFFLINE`, which draws an icon, not artwork (`StateViews.kt:63-68`, `RovaComponentCatalog.kt:459-460`). The brand goldens do not use artwork. Confirmed by `verifyRoborazziDebug` after the change. |
| APK size | build.md: 129.9 MB (older APK). | The baseline's current-tree demoDebug APK is 129.6 MB (135,854,523 B). |

### C.1 Finding index

Duplicates across area reports are merged under one ID, with the other ID in brackets. Long-form evidence is in the area report named by the prefix.

| ID | Sev | Pri | Status | Title |
|---|---|---|---|---|
| BLD-01 | High | P0 | Verified | Only demo build is debuggable, unshrunk, unprofiled (Known Finding 1) |
| BLD-02 | High | P0 | Verified (compile), runtime untested | R8 keep rules never validated at runtime |
| BLD-03 [NET-16] | High | P0 | Verified | Three gates block a release-like demo build |
| BLD-15 (new) | High | P0 | Verified (baseline lint) | `backup_rules.xml` has 5 lint-fatal errors; blocks every non-debuggable build |
| MED-01 [UI-N2] | High | P0 | Verified path, cost suspected | Main-thread full-size artwork decode in composition (Known Finding 3), including setup theme and sign-in |
| MED-08 | Med-High | P0 | Verified code, occupancy suspected | Creator stage cache fixed at 112 MB, never trimmed |
| UI-N1 | Info | done | Verified | 700 ms fade already removed in working tree (Known Finding 2) |
| NET-02 | High | P1 | Verified | Network-first cache; saved content only after failure (Known Finding 4) |
| NET-06 | High | P1 | Verified | Expired crowd can be drawn as a current level (prerequisite of NET-02) |
| NET-01 | High | P1 | Verified count, not measured | Quiet Nearby fans out up to 35 requests (Known Finding 5) |
| MED-09 [UI-N3] | High (suspected cost) | P1 | Verified code | Offline Maps tab rebuilds up to 2 live `MapView`s per visit |
| UI-N4 (+UI-N5) | Medium | P1 | Verified | Tab reveal replays 380 ms on every switch; orders ≥ 5 never settle |
| UI-S1 | Medium | P1 | Verified | Quiet Nearby passes the whole state to every page; N+1 emission burst |
| UI-L1 [NET-13] | Medium | P1 (approval) | Verified | Alternatives re-sort after photos arrive |
| NET-03 | Medium | P1 | Verified | `/explore` fetched twice within its freshness window |
| NET-04 | Medium | P1 | Verified config | Fan-out fills the 5-per-host dispatcher and delays user taps |
| NET-05 | Medium | P1 | Verified on Main | JSON mapping/encoding on the main thread |
| NET-07 | Medium | P1 | Verified | Device-location cache key ignores the location |
| NET-17 | Low | P2 (after backend H-5) | Verified | `observeDestination` always refreshes; destination → crowd sheet → map sends 2 detail requests |
| BLD-05 [MED-14] | Medium | P1 | Verified code | MapLibre initialized on the main thread at cold start |
| BLD-06 [NET-08] | Medium | P1 (approval) | Verified path | Splash can wait for a token refresh with no own timeout |
| BLD-07 | Medium | P1/P2 | Verified | No TTFD signal, no benchmark or baseline profile module |
| BLD-04 | High (compat) | P1 (approval) | Verified manifest | MapLibre default artifact requires Vulkan 1.0.3 |
| BLD-08 | Medium | P0 (in demoPerf) | Verified | Four ABIs of MapLibre native code in every APK |
| MED-03 | Medium | P1 | Verified | Postcard fallback decodes a 6 MiB atlas on Main to draw one cell |
| MED-05 | Medium | P1 | Verified | Destination hero downloads the original photo |
| MED-06 | Medium | P1 | Verified | Owner-only footprint photos re-downloaded per composition |
| MED-07 [UI-I1] | Low | P1 | Verified | `AssetManager.list` on Main per image in composition |
| MED-12 | Medium | P1 | Verified | Offline viewer GPS stream not tied to the screen lifecycle |
| UI-A1 | Medium | P1 | Verified | Quiet Nearby hero touch targets below 48 dp |
| BLD-16 (new) | Low | P1 | Verified (baseline) | 3 modules fail Gradle 9 `failOnNoDiscoveredTests` |
| MED-02 | Medium | P2 (approval) | Verified sizes | Artwork far larger than display size, 24-bit PNG |
| MED-04 | Low-Med | P2 | Verified | Stickers and onboarding art decode synchronously |
| MED-10 | Medium | P2 | Verified | Destination detail builds a live map for a static preview |
| MED-11 | Low-Med | P2 | Verified | Every layer update re-sends all GeoJSON sources |
| MED-18 | Medium | P2 (approval) | Verified | Footprint crop peaks near 80 MB |
| UI-S2 | Low | P2 | Verified | Shell `SideEffect` resets system bars on every recomposition |
| UI-G1 | Low | P2 | Suspected | 3 to 5 stacked full-screen fills on tab roots |
| UI-G2 | Low | P2 | Suspected | Generic path clips cost more before API 33 |
| UI-G3 | Low | P2 | Verified | Canvas decorations allocate Paths per draw |
| UI-M1 | Low | P2 (approval) | Verified | No push/pop transitions; `pageTransitionMillis` unused |
| UI-M2 | Low | P2 | Verified | Creator reveal recomposes every frame for 420 ms |
| UI-A2 | Medium | P2 (product) | Verified | App overrides system Display size |
| UI-A3, UI-A4 | Low | P2 | Verified / Suspected | Hard-coded strings; fixed-height rows clip at large font |
| NET-09, NET-10, NET-12, NET-14, NET-15, NET-18 | Low | P2 | Verified (NET-10 suspected) | Small request and hygiene items |
| BLD-11 | Low | P2 | Verified | No opt-in Compose compiler reports |
| UI-S3, UI-M3, UI-A5, UI-L2 | Low | P3 | Verified | Header VM per tab, sheet motion, search pill feedback, inline banners |
| MED-13, MED-15, MED-17 | Low | P3 | Verified | Map trim on background (keep), Creator ambience wakes per vsync, bearing read in composition |
| NET-11 | Medium | P3 | Verified | No conditional requests (backend-dependent) |
| BLD-09 | Low | P3 | Verified | androidx.startup initializers on Main (measure first) |
| BLD-10, BLD-12, BLD-13, BLD-14 | Low / info | - | Verified | Debug logging noise, doc drift, user's own build edits |

### C.2 P0 and P1 findings in full

Each entry: files and lines, evidence, cause, UX impact, resource impact, solution, alternatives, effort, regression risk, validation. Effort: XS < 2 h, S ≤ 0.5 day, M 1-2 days, L > 2 days.

#### BLD-01: The only demo build is debuggable, unshrunk and unprofiled (Known Finding 1)
- **Files**: `app/build.gradle.kts:149-175` (build types), `:183-187` (`beforeVariants` disables every demo variant except debug).
- **Evidence (verified)**: merged demoDebug manifest line 62 `android:debuggable="true"`. demoDebug APK 129.6 MB, 26 dex files, 86.6 MB raw dex. The R8 release build of the same code has 1 dex file, 6.4 MB raw (93% smaller). The installed app's dexopt state is `run-from-apk`. Debuggable apps run interpreted/JIT and ART ignores profiles for them.
- **Cause**: ADR-A013 allows demo only as a debug build, and nothing release-like was added for testing.
- **UX impact (suspected)**: slower cold start and more CPU per frame on every test the user has run. Measured debug numbers cannot be compared with release numbers.
- **Impact**: CPU (JIT, debug checks, no R8 inlining), dex mapping memory. No network effect.
- **Solution**: a `perf` build type and a `demoPerf` variant (ROADMAP WP-A): `initWith(release)` (R8 and resource shrinking), not debuggable, `isProfileable = true` on the build type (AGP adds `<profileable android:shell="true">`; no extra manifest), signed with the local debug key, `applicationIdSuffix ".perf"` (installs as `com.rova.app.demo.perf` next to `com.rova.app.demo.debug`), release library variants. `demoDebug` stays the default and unchanged.
- **Alternatives**: `liveRelease` (no demo bindings, brand-gated; rejected); make demoDebug non-debuggable (breaks debugging; rejected); a profileable debug build (still unoptimized; rejected).
- **Effort**: M. **Risk**: Medium, all from R8 at runtime (BLD-02). demoDebug unaffected.
- **Validation**: `./scripts/gw.ps1 :app:assembleDemoPerf` succeeds; `aapt2 dump xmltree` or the merged manifest shows no `debuggable` and shows `profileable`; APK holds `assets/dexopt/baseline.prof`; the R8 smoke journey (testing guide section 4) passes with an empty `logcat -b crash`.
- **Android 10/11**: `profileable shell` needs API 29, so Android 10 and 11 can be profiled without root.

#### BLD-02: R8 keep rules are untested at runtime
- **Files**: `app/proguard-rules.pro` (8 lines, kotlinx.serialization only). No module has `consumer-rules.pro`.
- **Evidence**: compile-time R8 succeeded on `liveRelease` (baseline). Reflection surfaces reviewed in build.md BLD-02: serializable routes, Retrofit proxies, Room `_Impl`, WorkManager workers, Hilt entry points, MapLibre JNI, Tink. All have library rules except a possible Tink `-dontwarn` and the Credential Manager rule (LIVE only).
- **UX impact**: a missing rule would crash or silently fail a screen in `demoPerf` only.
- **Solution**: validate with the smoke journey on `demoPerf`. Add the narrowest rule in the module that needs it (the convention in `proguard-rules.pro:1`). Keep each `mapping.txt` locally to deobfuscate crashes.
- **Effort**: S-M. **Risk**: Medium in demoPerf only. **Validation**: smoke journey on the Nothing Phone (3a) and on an Android 11 emulator (section J).

#### BLD-03 [NET-16]: Three gates block a release-like demo build
- **Evidence (verified)**:
  1. `AppConfigModule.kt:32` `check(mode == AppMode.LIVE || environment == BuildEnvironment.DEBUG)` throws for DEMO outside DEBUG, inside a Hilt `@Singleton` provider, so the app crashes on first injection.
  2. `ApiBaseUrl.kt:32` returns null for `http` outside DEBUG, so the default demo backend `http://127.0.0.1:8000` would be "not configured".
  3. The brand gate on `:core:brand:preReleaseBuild` (`core/brand/build.gradle.kts:47`) fails any variant that consumes release library variants.
  4. The offline-map glyph assets are added only to `:core:maps` debug assets (`core/maps/build.gradle.kts:15-16`), so a release-library build would draw offline maps without labels.
- **Solution**: `BuildEnvironment.PERF` (DEMO only); cleartext allowed for DEBUG and PERF; brand gate rewired to `:app:preLiveReleaseBuild` and `:app:preLiveStagingBuild`, so every LIVE distributable build stays blocked; glyph assets added to the `perf` source set. `RedactingHttpLogger` stays DEBUG-only (`RovaHttpClients.kt:52`), so demoPerf has no request logging.
- **Approval**: yes. It changes the release-safety wiring of ADR-A013 and ADR-A104 (amendment text in ROADMAP section 6).
- **Effort**: S. **Risk**: Low-Medium (security posture). Cleartext stays limited to the one configured demo host by the generated network security config.
- **Validation**: `BaseUrlAndPaginationTest` gains PERF cases; a new `AppConfigModule` rule test; `./scripts/gw.ps1 :app:assembleLiveRelease` still fails with the A-BRAND-01 message; `scripts/verify-no-demo.ps1` passes and fails if a `livePerf` variant exists.

#### BLD-15 (new): `backup_rules.xml` has five lint-fatal errors
- **Files**: `app/src/main/res/xml/backup_rules.xml:6-9`.
- **Evidence (verified, baseline lint log `raw/rova-gradle-20261229-144951-075.log`)**: `lintVitalLiveRelease` fails with FullBackupContent errors. The file includes only `sharedpref`, so the `exclude` entries for `database`, `file/...` are "not in an included path", and `no_backup` is not a valid domain. Every non-debuggable variant runs lint-vital, so `demoPerf` would fail the same way.
- **Cause**: excludes written for domains that the single `include` already leaves out.
- **Impact**: blocks every release-like build. It also matters for Android 10 and 11, the only versions that read `full-backup-content` (API 31+ reads `data_extraction_rules`).
- **Solution**: keep `<include domain="sharedpref" path="." />` and `<exclude domain="sharedpref" path="rova_secure_tokens.xml" />`, and delete lines 6 to 9. When any `include` exists, only included paths are backed up, so databases, files, DataStore and offline maps are already excluded, and `no_backup` is never backed up. Backup behavior is unchanged.
- **Effort**: XS. **Risk**: Low. **Validation**: `./scripts/gw.ps1 :app:lintVitalDemoPerf` passes (once WP-A exists); on an Android 11 emulator, `adb shell bmgr backupnow com.rova.app.demo.perf` followed by inspecting the backup set is optional.

#### MED-01 [UI-N2]: Full-size artwork decoded on the main thread during composition (Known Finding 3)
- **Files**: `core/designsystem/.../component/Artwork.kt:33-35` (`RovaArtwork` = `Image(painterResource(art))`). Callers (verified, 11 sites): `ExploreScreen.kt:212,309`, `QuietNearbyScreen.kt:549`, `SettingsScreen.kt:100,108`, `ProfileScreen.kt:220`, `PlusDialogs.kt:272`, `CreatorScreens.kt:209`, `WishlistScreen.kt:152`, `StateViews.kt:64`, `Artwork.kt:49` (`CoastalHeader`). Direct `painterResource` calls with the same cost (review F-11): `feature/setup/.../SetupThemeScreen.kt:95-101` (`scene_beach`, `scene_mountain`, 6.0 MiB decoded each) and `feature/auth/.../SignInScreen.kt:95-98` (`signin_sunset`, 853 × 1844, 6.0 MiB). Smaller synchronous decodes: `PostLandscape.kt:40, 50, 67` (`PostArtwork`, `IntegratedScene`, `PostcardPaper`, the 0.4 to 1.5 MB `approved_*` assets) and `QuietNearbyScreen.kt:337` (`alpine_trail`, 66 KB WebP).
- **Evidence (verified)**: Compose UI 1.13.1 `painterResource` decodes a raster drawable inside `remember` on the composing (main) thread at full size. The 13 large PNGs are each 6.0 MiB decoded (`pine_ridge.png` 2158 × 729, 1.70 MB file; `gems_valley.png` 1526 × 1030, 2.85 MB; three are larger than the brief stated: `rova_postcards.png` 3.64 MB, `rova_river.png` 3.35 MB, `plus_coast.png` 3.07 MB). None has alpha. The `remember` dies with the destination, so revisits decode again unless the platform's weak drawable cache survived a GC.
- **Cause**: synchronous resource API, full-resolution sources, no size-aware decoding.
- **UX impact (suspected)**: a long frame on every Explore visit (two decodes, 12 MiB) and Quiet Nearby visit, in the same frame where the bottom bar should react. Settings decodes 12 MiB for two cards about 420 × 150 px.
- **Impact**: main-thread CPU (PNG inflate), RenderThread texture upload, about 6 MiB bitmap plus about 6 MiB texture per image, GC pressure on 2 to 3 GB devices.
- **Solution**: `RovaArtwork` loads through the existing Coil singleton with an `ImageRequest` that sets `crossfade(false)` (the global loader crossfades for 200 ms, `RovaApplication.kt:42`, which a local decode does not need). Coil decodes off the main thread, downsamples to the measured size, caches the result in its bounded, trimmed memory cache and uses hardware bitmaps. Callers keep their signatures; an additive `contentScale` parameter serves sign-in (`FillBounds`). All 11 callers pass a bounded size, so the empty slot before the first decode does not change layout; it shows the surface behind it for the decode time, and memory-cache hits draw on the first frame. The setup-theme and sign-in images move to `RovaArtwork`. Add `implementation(libs.coil.compose)` to `core/designsystem/build.gradle.kts` (verified absent today; the artifact is already in the app). `alpine_trail` stays synchronous. `PostArtwork`, `IntegratedScene` and `PostcardPaper` need the painter's intrinsic size for aspect ratio and tiling, so they are a measure-first P2 item (ROADMAP P2-15).
- **Alternatives**: `BitmapFactory` + `inSampleSize` + own `LruCache` (duplicates Coil); only recompress assets (keeps the main-thread decode); preload at startup (moves cost to startup, pins memory).
- **Effort**: S. **Risk**: Low-Medium (brief empty art slot on the very first show; `fit = true` callers must map to `ContentScale.Fit`).
- **Validation**: Perfetto trace of Explore → Quiet Nearby → Explore on demoPerf: before, `decodeBitmap`/`BitmapFactory` slices under `Choreographer#doFrame` on the main thread; after, only on Coil worker threads, and only on the first visit. `dumpsys gfxinfo` percentiles for 20 tab switches. `dumpsys meminfo` Graphics after Explore → Quiet Nearby → Settings.
- **Android 10/11**: Coil 3 supports API 21+; hardware bitmaps exist from API 26.

#### MED-08: Creator stage cache holds up to 112 MB for the process lifetime
- **Files**: `feature/creator/.../art/Stage.kt:60` (`LruCache<String, StageArt>(112 * 1024 * 1024)`, top-level `val`).
- **Evidence (verified)**: no `ComponentCallbacks2`, `trimToSize` or `evictAll` in the module. Hardware bitmaps count toward the process's graphics memory. The pieces are also on disk as WebP (`Stage.kt:136-150`).
- **UX impact**: more background kills on 2 to 3 GB devices after a Creator visit.
- **Solution**: cap = min(112 MB, memoryClass × 1/4 MB), halved when `ActivityManager.isLowRamDevice`. Register an application `ComponentCallbacks2` that trims to half at `TRIM_MEMORY_RUNNING_LOW` and evicts all at `TRIM_MEMORY_UI_HIDDEN` or above. On the Nothing Phone (3a), `dalvik.vm.heapgrowthlimit=256m` gives a 64 MB cap.
- **Effort**: S. **Risk**: Low (a re-read from disk on re-entry). **Validation**: `dumpsys meminfo` Graphics after visiting all Creator screens and backgrounding, before and after; `adb shell am send-trim-memory com.rova.app.demo.perf RUNNING_LOW`.
- **Android 10/11**: `TRIM_MEMORY_RUNNING_*` levels are delivered on API 29/30.

#### UI-N1: Known Finding 2 is already resolved in the working tree
- HEAD `RovaAppShell.kt:153` `NavHost(` had no transition arguments, so Navigation Compose's default 700 ms fades applied to every destination change (verified with `git show HEAD:`). The working tree passes `None` for all six transitions (`RovaAppShell.kt:169-176`). This is the user's uncommitted change. No action, except that pushed screens now have no transition at all (UI-M1, P2).

#### NET-02: Saved content only appears after a network failure (Known Finding 4)
- **Files**: `core/data/.../cache/CachedReads.kt:55-72` (`read`), `:127-143` (`onFailure`). Callers: `DiscoveryRepositories.kt:53` (explore) and others. ViewModels `ExploreViewModel.load`, `QuietNearbyViewModel.load` (`:166-224`).
- **Evidence (verified)**: `read()` calls `safeApiCall` first; Room is read only for `Offline`, `RateLimited` and 5xx.
- **UX impact**: skeletons for one round trip on every cold start and process restore, even with a copy still inside the server's 300 s `stale_after`. On a stalling network the skeleton lasts until the connect timeout (15 s).
- **Solution**: a new finite `CachedReads.stream(...)` next to `read()` (unchanged for other callers), used by `ExploreRepository.observeExplore` for Explore and Quiet Nearby. It emits a decodable cached copy first, then skips the network while `now` is before the copy's effective validity: the earlier of the envelope validity and the earliest embedded crowd `valid_until` (review F-03). Explore's envelope is 300 s. Embedded estimated conditions are valid for `as_of` + 60 minutes by default and observed ones for their source's 5 to 240 minutes, so the envelope normally sets the limit (corrected in revision 3, review C1; section L.1). `RefreshPolicy.Always` (pull to refresh, reconnect, retry) emits no cached copy and returns exactly what `read()` returns. After a cached emission under `IfStale`, the network result, the served-offline copy or the failure is always emitted (review C2; section L.3). The request-skipping and revalidation rule follows the user's decisions in section L.5. Prerequisites: NET-06 (expired crowd never drawn as current) and NET-07 (device-location memo, cleared on sign-out and on a preferences sync). Destination details and Hidden Gems keep their current reads (section C.0, review F-03 and F-07).
- **Limit to state plainly**: for the device location (the default area), the persisted copy stays failure-only, so cache-first from disk applies to manual areas, and in-process revisits use the memo. Showing the persisted device-area copy labelled "Saved results for <place>" on cold start is offered as an approval option in the roadmap (P1-10), because it can show the previous town's places for a moment. The request-skipping window is at most the 300 s explore envelope, shorter only when an embedded observed condition expires first; the main gain is that saved content appears first on every cold start.
- **Alternatives**: per-repository duplication (8+ places); Store5 (new dependency for about 80 lines); OkHttp HTTP cache (unsafe for personalised bearer responses).
- **Effort**: M + M. **Risk**: Medium (saved content shown first, mitigated by NET-06, the crowd-validity rule and the invalidations). **Approval**: yes (A/P: new data-layer API, ADR-A270 amendment, a cold start can show stored content without contacting the server; review F-08).
- **Validation**: `core/data` unit tests with the existing `DataTestHarness` and MockWebServer: fresh copy gives 0 requests; expired envelope gives cached then network; fresh envelope with an expired embedded crowd gives cached then a request; failure after cache gives served-offline. On device: two manual-area cold starts within 1 minute; the second shows content on first composition and the backend log shows no `/explore` request. A third cold start after 5 minutes shows the saved content first and then sends one request.

#### NET-06: Expired crowd data can be drawn as a current level
- **Files**: `MapDiscoveryScreen.kt` (`MapDiscoveryViewModel.load` :113, `refreshCrowds` :132), `DestinationScreen.kt:220-225, 326-335`, `DestinationViewModel.kt:41-50` (`crowdDisplay`), `core/model/.../Crowd.kt:45-46` (`isUsable` ignores `valid_until`).
- **Evidence (verified)**: Quiet Nearby (`CrowdViews.kt:48,79`) and Wishlist (`WishlistScreen.kt:248`) suppress stale levels; destination, related cards and map pins do not. Cached details are kept 7 days (`FreshnessPolicy.Default.maxRetention`), while their embedded crowd is valid for `as_of` + 60 minutes by default (estimated) or the source's 5 to 240 minutes (observed); section L.1.
- **Solution**: one rule `CrowdCondition.currentLevelAt(now): CrowdLevel?` in `core/model`, used for every level, colour, meter and pin on the destination and map screens. It returns the level only when the condition is usable, `validUntil` is present and `now <= validUntil`. A null `validUntil` is never current (review F-06): `isStaleAt(null)` is false today (`Crowd.kt:48`), and the contract allows a null `valid_until` (`contracts/openapi.yaml:6433-6438`). The backend already returns `unavailable` for a condition with a null or past `valid_until` (`backend/app/domains/crowds/engine.py:316`), so the rule changes nothing for today's server responses. Stale values keep their "as of HH:MM" text where there is room; pins and cards fall back to the existing unknown style.
- **Approval**: yes (product behavior: stale levels disappear from pins and cards). It enforces TASK.md section 16 ("never display expired crowd information as verified live").
- **Effort**: S-M. **Risk**: Low. **Validation**: unit tests around `validUntil`; manual: open a destination, turn on airplane mode, turn off automatic date and time, move the clock past the condition's `valid_until` (65 minutes for a demo estimated condition), reopen. Waiting 3 minutes does not expire a demo condition (review C1).

#### NET-01: Quiet Nearby sends up to 35 API requests on first open (Known Finding 5)
- **Files**: `QuietNearbyViewModel.kt:166-224` (`load`), `:237-255` (`withPhotos`), `CrowdMappers.kt:147-176`.
- **Evidence (verified count)**: explore 1 + quiet-nearby for the hero 1 + up to 10 detail lookups + 2 more carousel pages × (1 + up to 10) + crowd-alerts 1 = **35** (36 with a wishlist sync). The two extra pages run concurrently, so IDs shared by pages 2 and 3 are fetched twice. `withPhotos` has no bound and no de-duplication. Each lookup downloads a full `DestinationDetail` to obtain one `Photo` with attribution. The backend already holds that photo when it builds the alternative and drops the attribution (`backend/app/domains/crowds/quiet.py:113-115`, read only). Revisits within 7 days hit Room for the details. **Not measured on device.**
- **UX impact**: alternative cards fill in waves; up to 30 queued detail calls delay a user tap on the same host (NET-04); the list re-sorts (UI-L1).
- **Solution, phase 1 (Android only, no visible change)**: read the feed through `observeExplore(area, IfStale)` so a valid cached feed sends no `/explore` (NET-03, review F-09); resolve credits from the explore feed, then from `DestinationRepository.cachedPhoto(id)` (no network; `DestinationSnapshots.find` reads the `destination/<id>` copy, then loaded summaries), then the network; de-duplicate across the three pages with one `Map<EntityId, Deferred<Photo?>>` created per `load()` run inside the load coroutine, so it cancels with `loadJob`; bound network lookups with one `Semaphore(3)` per run; publish page 1 as soon as its photos resolve, then pages 2 and 3 together (review F-12). Expected (to be measured): 0-1 `/explore` + 3 `quiet-nearby` + 1 `crowd-alerts` + the number of distinct uncredited alternatives not already known, with at most 3 detail lookups in flight. **Phase 2 (after backend H-1)**: use `QuietAlternative.primary_photo` and skip lookups; ≤ 5 requests.
- **Alternatives**: defer pages 2-3 until swiped (visible loading on swipe; needs approval); batch endpoint (bigger contract change); show uncredited URLs (violates CC-20 and licences; rejected); raise `maxRequestsPerHost` (moves load to the backend; rejected).
- **Effort**: M (phase 1), S (phase 2). **Risk**: Low-Medium (photo must stay credited only; the per-run lookup map cancels with `loadJob`).
- **Note on the ~33 figure**: the brief's ~33 is consistent with the static upper bound of 35 once the alternative sets of the three pages overlap, but that is an inference, not a counted match. Only S7 on a device can confirm a number.
- **Validation**: request counts per path from the backend access log or the demoDebug `RovaHttp` log (method in BENCHMARKING.md); unit test with a counting fake repository asserting one lookup per distinct ID across 3 pages.

#### MED-09 [UI-N3]: Offline Maps tab rebuilds up to two live maps on every visit
- **Files**: `OfflineMapsScreens.kt:261` (`preview = pkg in packages.take(2)`), `:296` (`RovaMap` in a 126 × 134 dp thumbnail behind a `clickable` box), `RovaMap.kt:294-309` (`onRelease` → `onDestroy`), `MapLibreMapHost.kt:60` (`textureMode(true)`).
- **Evidence (verified)**: each thumbnail is a full `MapView` with its own GL surface, style load and PMTiles reads. Leaving the tab or scrolling the card away destroys it.
- **UX impact (suspected)**: blank thumbnails and frame drops on every return to the tab.
- **Solution**: render each package's thumbnail once with MapLibre `MapSnapshotter` (same SDK) at thumbnail pixel size, store it as WebP under `filesDir/offline-previews/{regionId}-{packageVersion}-{theme}.webp` (older files for the region deleted on write; review C9), show it with Coil, delete it with the package, keep the live map as the fallback when no snapshot exists, and keep the attribution text next to the image (ODbL/OSM, already rendered as `pkg.attribution`). Threading (review F-13): `MapLibreSetup.ensureInitialized()` asserts the main looper, and the `MapSnapshotter` constructor and `start()` check the thread, so both run on Main; the render is asynchronous, and only the WebP compression and file write run on `Dispatchers.IO` (`WEBP_LOSSY` on API 30+, `WEBP` on API 29). The live thumbnail disables the MapLibre logo and attribution (`MapLibreMapHost.kt:61-62`), so the snapshot overlay is disabled too. On a snapshot error the live map stays and the snapshot is not retried in that process. Verify the `MapSnapshotter` API against the 13.8.0 AAR with `javap` before coding.
- **Alternatives**: keep the tab composed (holds two GL contexts; rejected for 2 to 3 GB devices); a flat illustration (visual change).
- **Effort**: M. **Risk**: Medium (snapshot must match the live style in both themes). **Validation**: Perfetto trace of 10 Explore ↔ Offline Maps round trips (count `MapView`/EGL slices); `dumpsys meminfo` native and graphics.

#### UI-N4 (+UI-N5): Tab reveal replays 380 ms on every switch
- **Files**: `core/ui/.../TabReveal.kt:21` (`tween(380, LinearEasing)`), `:31` (`t = (time*380 - order*42)/205`).
- **Evidence (verified)**: order 0 settles at 205 ms, order 4 at 373 ms; it starts at alpha 0 so the first frame after a tap is nearly empty; it replays on revisits of loaded tabs. Progress is read only in `graphicsLayer`, so the cost is negligible; the issue is perceived latency. For `order ≥ 5`, `t` never reaches 1 (latent bug; highest order in use is 4).
- **Solution**: timeline 240 ms, stagger 24 ms, per-element 150 ms, start alpha 0.4, same 7 dp rise; derive the timeline from `maxOrder × stagger + duration` and clamp. Last element settles by about 246 ms (computed).
- **Approval**: yes (motion change). The option of a full reveal on first visit only is offered in the roadmap.
- **Effort**: S. **Risk**: Low. **Validation**: unit test of the timing function for orders 0 to 8; 120 Hz screen recording; user sign-off on feel.

#### UI-S1: Quiet Nearby recomposes the whole screen on every emission
- **Files**: `QuietNearbyViewModel.kt:210-223, 257-265`; `QuietNearbyScreen.kt` (`QuietNearbyContentList`, `DestinationFrame` take the whole state).
- **Evidence (verified)**: after the first content emission, `publishPage` runs once per page (N+1 emissions within the reveal), each creating new content objects; a bookmark toggle re-runs every pager page.
- **Solution**: pass `DestinationFrame` only `saved`, `savePending` and callbacks; split the alternatives section so it reads its page in its own composable; publish page 1 when its photos resolve and pages 2 and 3 in one later update (3 emissions instead of 4, without delaying the visible page; review F-12).
- **Effort**: M. **Risk**: Low-Medium. **Validation**: Layout Inspector recomposition counts (demoDebug, labelled) while opening and toggling a bookmark; existing `QuietNearbyViewModelTest`.

#### UI-L1 [NET-13]: Alternatives re-sort after their photos arrive
- `QuietNearbyViewModel.kt:253` `.sortedByDescending { it.photo != null }` runs on enrichment, after the first render. It moves tiles under the user's eyes, can reset `PhotoWindows` scroll, and places an unverified alternative with a photo above a verified-quieter one without (server sorts verified first, `backend/app/domains/crowds/quiet.py:118-120`). **Recommended**: drop the client re-sort. **Approval**: yes (visible ordering).

#### NET-03, NET-04, NET-05, NET-07, NET-17 (data layer)
- **NET-03**: Explore and Quiet Nearby both call `NetworkExploreRepository.explore` for the same area seconds apart (`ExploreViewModel.kt:119`, `QuietNearbyViewModel.kt:180`). Fix: both read through `observeExplore(area, IfStale)` (P1-04 for Explore, P1-05 for Quiet Nearby), so the second read uses the fresh cache or the device-area memo. A concurrent overlap of one round trip remains; a single-flight map is P2-17, only if measured. S.
- **NET-04**: base client keeps OkHttp's default 5 calls per host; Coil shares it (`RovaApplication.kt:41`). Fix the producer (NET-01 `Semaphore(3)`: at most 3 concurrent detail lookups) and keep OkHttp defaults. In DEMO, photo URLs are on the backend host too, so the remaining slots are shared with image loads; no number of free slots is promised. S.
- **NET-05**: DTO mapping and JSON encoding run on `Main.immediate` (`CachedReads.kt:66, 109, 93`). Fix: inject the existing `@Dispatcher(Default)` into `CachedReads`, wrap `transform` and `encodeToString` in `withContext`, `flowOn` for `observe` and `stream`. S. Validation: Perfetto main-thread slices during a cold Quiet Nearby open.
- **NET-07**: `CacheKeys.kt:41-45` maps every device-location area to `device`. Fix: `DeviceAreaMemo`, a process-memory memo of the last 4 feeds keyed by the rounded fix (`AreaQuery`, 3-decimal grid), never persisted, cleared by `DataCleanup.onSignedOut` and by a successful preferences sync, with a generation check so a response that started before sign-out is not stored (review F-05). S.
- **NET-17**: `observeDestination` always refreshes after the cached emission (`DiscoveryRepositories.kt:129`). Destination → crowd sheet → map sends 2 detail calls, not 3: the map uses `observeDestination(id).first()` (`MapDiscoveryScreen.kt:92`), which returns the cached copy and cancels before the refresh (review F-23). **Deferred to P2-16** (review F-03): details carry no server freshness, so a cache-first detail would trust the 15-minute client fallback (corrected for C1: the crowd's own validity is 60 minutes by default, not 120 s). Revisit after backend H-5, with `contentValidUntil = crowd.valid_until`.

#### BLD-05 [MED-14]: MapLibre initialized on the main thread at cold start
- `RovaApplication.kt:27-28, 36` injects `MapLibreSetup` and calls `ensureInitialized()` (`MapLibre.getInstance`, `HttpRequestUtil.setOkHttpClient`, and it builds the `@MapsHttpClient` eagerly). The first screen has no map. `MapLibreMapHost.kt:53` already initializes lazily. Fix: remove the field and the call. XS, risk Low (see C.0). Validation: Perfetto `bindApplication` slice and `am start -W` on demoPerf; open every map screen.

#### BLD-06 [NET-08]: Splash can wait for a token refresh
- `MainActivity.kt:32` keeps the splash until `startRoute`; `AppShellViewModel.decideStart` (`:88-98`) calls `session.restore()`, which runs `POST /auth/refresh` when the stored access token is expired with only OkHttp's timeouts (connect 15 s, call 60 s); then two sequential profile waits of up to 2 s each (`:96-98`).
- The refresh runs in `withContext(NonCancellable)` (`DefaultSessionRepository.kt:226`) on purpose: once `/auth/refresh` is sent, the old refresh token is used up, and presenting it again revokes the session (`refresh_token_reused`). A plain `withTimeoutOrNull` around it would still wait for the network (review F-02).
- Fix: start the rotation with `async` in the `@ApplicationScope` scope and wait for it with `withTimeoutOrNull(3_000) { job.await() }`. On timeout, publish SignedIn with the stored account and let the rotation finish; a late `Rotated` is stored, a late `Rejected` ends the session as today, and API calls wait on the session mutex and reuse the new token, so there is one `/auth/refresh`. `AppShellViewModel.watchSessionExpiry` starts from the state the start decision used, so a rejection during the profile wait still shows the session-expired message. Worst-case splash: 3 + 2 + 2 = 7 s (computed), about 3 s with a cached profile. **Approval**: yes (P). A server-rejected refresh that arrives after 3 s shows Explore briefly before the session-expired message. S, risk Medium, covered by new `DefaultSessionRepositoryTest` cases.

#### BLD-07: No time-to-full-display signal and no benchmark module
- No `ReportDrawn*` or `reportFullyDrawn` exists (verified grep). `benchmark-macro-junit4` 1.5.0, `uiautomator` 2.4.1 and the `com.android.test` plugin are catalogued but unused. P0: `ReportDrawnWhen { state.feed !is UiState.Loading || state.areaRequired }` on Explore (`areaRequired` because `load()` leaves `feed` at `Loading` when no area exists, `ExploreViewModel.kt:113`; review F-14). P2: a `:benchmark` module with Macrobenchmark journeys and, only after a measured benefit, a Baseline Profile.

#### BLD-04: MapLibre default artifact requires Vulkan 1.0.3
- Merged manifest lines 28-31: `android.hardware.vulkan.version` `required="true"` from `org.maplibre.gl:android-sdk:13.8.0`. Sideloading ignores `uses-feature`, so a device without usable Vulkan installs the app and then cannot render maps. Fix (approval: dependency variant change): A/B `android-sdk` vs `android-sdk-opengl` on the Nothing Phone (3a) and an Android 10/11 device; adopt OpenGL ES unless Vulkan shows a measured benefit. Note also 13.8.1's "redraw TextureView maps when their window becomes visible" fix (upstream changelog).

#### BLD-08: Four ABIs of MapLibre in every APK
- `libmaplibre.so`: arm64 12.5 MB, armeabi-v7a 9.2 MB, x86 12.8 MB, x86_64 13.0 MB. In demoPerf only: `abiFilters` arm64-v8a, armeabi-v7a and x86_64. Dropping x86 removes 12.8 MB. x86_64 stays so the demoPerf build can run on API 29/30 x86_64 emulators for R8 and compatibility checks (build.md proposed arm64 + armeabi-v7a only; this report keeps x86_64 for that reason). armeabi-v7a stays for 32-bit Android 10/11 budget phones.

#### MED-03: Postcard fallback decodes a 6 MiB atlas on Main to draw one cell
- `Postcard.kt:33` `ImageBitmap.imageResource(if (extra) R.drawable.rova_river else R.drawable.rova_postcards)` in composition; one tile uses about a sixth of the atlas. Fix: split into 10 cell images at cell size (WebP, crop-matched to today's 10 px inset and center crop), render via the async `RovaArtwork`. Depends on MED-01. S-M.

#### MED-05: Destination hero downloads the original photo
- `DestinationVisuals.kt:140-150` uses `photo.url` when `highQuality`. The backend stores a 1280 px `thumbnail_url` (`backend/app/domains/discovery/ingestion.py:179,216`). Fix: use the thumbnail unless the measured width in px exceeds 1280 and `photo.width > 1280`. Same `Photo` record, so the credit is unchanged. S.

#### MED-06: Owner-only footprint photos re-downloaded per composition
- `ContributionMedia.kt:207-223` fetches `/api/v1/media/{id}` into a `ByteArray` in `LaunchedEffect` with no cache. Fix: a Coil `Fetcher.Factory` + `Keyer` for an `OwnerMediaRef(id)` model using the authenticated `MediaService` (token stays on the ROVA host), memory cache on, disk cache off, Coil memory cache cleared on sign-out. Replace `SubcomposeAsyncImage` in lists with `AsyncImage`. M, risk Medium (security review).

#### MED-07 [UI-I1]: `AssetManager.list("nearby")` on Main per image
- `DestinationImage.kt:10-18` and the duplicate in `QuietNearbyScreen.kt:510-523`. Fix: one process-wide lazily computed set of bundled names; Quiet Nearby calls `destinationImage()` and keeps the stricter rule (`/wikipedia/commons/` prefix, excludes `CREDITS.txt`, which `DestinationImage.kt:15-16` already has). XS-S.

#### MED-12: Offline viewer GPS stream not tied to the screen lifecycle
- `OfflineMapsViewModels.kt:322-346` collects high-accuracy updates in `viewModelScope` from viewer open until the ViewModel is cleared, including while the viewer sits in the back stack. `startUpdates()` and `stopUpdates()` exist, but the permission collector in `init` starts updates whenever permission is granted, even while the screen is paused (review F-16). Fix: updates run only while `resumed && granted`; `onResume()`/`onPause()` are called from the existing `LifecycleResumeEffect` (`OfflineViewer.kt:73-76`), and the permission collector starts updates only when resumed. Accuracy downgrade until "locate" is optional and needs approval. S.

#### UI-A1: Quiet Nearby hero touch targets below 48 dp
- `QuietNearbyScreen.kt` `DestinationFrame` and `QuietNearbyContentList`: save button ≈ 35 dp, page dots ≈ 18 dp wide, info icon 27 dp, crowd-insights row ≈ 23 dp tall (computed for a 360 dp window). Fix: `minimumInteractiveComponentSize()` or a transparent hit area around the same visual. No visual change. S.

#### BLD-16 (new): Three modules fail Gradle 9's `failOnNoDiscoveredTests`
- `:core:demo`, `:core:testing` and `:feature:terrain` `testDebugUnitTest` fail with "test sources present … did not discover any tests" (baseline section 6). The full test command reports BUILD FAILED while 761 tests pass. None of the three has a `src/test` directory (baseline section 6). Fix: inside `disableNonDebugHostTests()` in `build-logic/.../RovaBuild.kt` (`:94-97`, already called by both convention plugins), set `failOnNoDiscoveredTests` to false on `Test` tasks only when the module has no `src/test` directory. Until then, every verification command in the roadmap excludes those three tasks. XS.

### C.3 P2 and P3 findings (summary)

These are documented in full in the area reports; the roadmap carries their files, risks and validation.
- **MED-02**: every large PNG is about 1.57 MP whatever its display size and is lossless 24-bit. Resize to display size and re-encode as lossy WebP (opaque) at about quality 90; keep names. Excludes the CC BY-SA demo photos in `app/src/demo/assets/nearby/` (credits say "unmodified downloads"). Needs licensing and visual approval.
- **MED-04**: stickers (`Stickers.kt:92`) and onboarding pages decode synchronously; move to async after MED-01.
- **MED-10**: destination detail creates a live map for a non-interactive preview; reuse MED-09's snapshot helper or create the map after first frame.
- **MED-11**: `MapLibreMapHost.apply` re-sends all GeoJSON sources each update and parses twice; cache last string per source.
- **MED-18**: footprint crop allows a 10 MP decode plus a rotated copy (≈ 80 MB peak); cap pixels and longest edge (needs approval: lower max zoom on huge photos).
- **UI-S2, UI-G1, UI-G2, UI-G3, UI-M1, UI-M2, UI-A2, UI-A3, UI-A4**: see ui.md. UI-M1 (push transitions) and UI-A2 (Display size) need approval.
- **NET-09** (entitlements on every foreground), **NET-10** (double hidden-gems request, suspected), **NET-12** (crowd sheet race), **NET-14** (map discovery waterfall), **NET-15** (`prune()` never called), **NET-18** (doc drift).
- **BLD-11** (opt-in Compose reports), **BLD-09** (startup initializers, measure first), **MED-13** (keep map trim on background), **MED-15** (Creator ambience requests a frame every vsync), **MED-17** (bearing read in composition), **NET-11** (conditional requests after backend ETag), **UI-S3, UI-M3, UI-A5, UI-L2**.

### C.4 Already right (preserve)
- Wave bottom bar: animation read in draw only, single retargeted spring, labels always shown, `Role.Tab`, selection not by colour alone.
- Content kept during reloads; skeleton only on first load; non-blocking pull to refresh.
- Tab ViewModels and scroll positions survive tab switches.
- Remote photos through Coil with sensible defaults; no duplicate image or HTTP stack.
- No real-time blur; reduced motion honoured live (`ReducedMotion.kt`).
- No refresh-rate forcing.
- Single-flight token refresh; cancellation of obsolete loads; WorkManager only for persistent work.

---

## D. Technology decision matrix

| Technology | Decision | Reason |
|---|---|---|
| Navigation Compose 2.10.2 with saved tab state | **Retain** | Already keeps ViewModels and scroll state per tab. Cost is composition and decode work, which other fixes address. |
| Custom always-composed tab host | **Reject** | Holds three trees, their bitmaps and map views on 2 to 3 GB devices. Revisit only if traces still show tab-composition cost after P0/P1. |
| Coil 3.7.0 for bundled artwork | **Adopt (existing library, new use)** | Off-main decode, downsampling and a bounded cache, already shipped and configured. |
| Second image library or own bitmap cache | **Reject** | Duplicates Coil. |
| Room `CachedReads` with cache-first `stream` | **Retain + extend** | Already stores server freshness. |
| Store5 / another cache library | **Reject** | New dependency for about 80 lines on existing types. |
| OkHttp HTTP disk cache | **Reject** | Personalised bearer responses without `Vary`/`private`; risk of cross-account replay. Revisit with backend ETag (NET-11). |
| DataStore / Room additions | **Reject** | Existing persistence is enough. |
| `kotlinx.collections.immutable`, blanket `@Immutable`/`@Stable` | **Reject for now** | Strong skipping is on. Narrow parameters instead (UI-S1). Re-evaluate only with recomposition evidence. |
| MapLibre `MapSnapshotter` | **Adopt (existing SDK)** | Static thumbnails without GL views per visit. |
| MapLibre OpenGL ES artifact (`android-sdk-opengl`) | **Defer to A/B measurement, approval** | Compatibility benefit on Android 10/11; adopt unless Vulkan shows measured benefit. |
| R8 + resource shrinking in a demo perf build | **Adopt** | Only way to test release-like behavior with demo data. |
| profileinstaller 1.4.1 | **Retain** | Installs library profiles in non-debuggable builds. |
| Baseline Profile Gradle plugin + `:benchmark` module | **Defer to P2, approval** | Justify with a measured `CompilationMode.None` vs `Partial` difference first. |
| Macrobenchmark / UiAutomator (catalogued) | **Adopt in P2** | Repeatable startup and frame metrics; test-only. |
| JankStats | **Defer** | `gfxinfo` and Perfetto cover the audit's needs without a runtime library. |
| LeakCanary | **Defer** | No leak suspected in code (map lifecycle verified). Add as `debugImplementation` only if a heap dump shows a leak. |
| StrictMode (debug only) | **Adopt (P2, no dependency)** | Catches main-thread disk reads such as MED-07 during development. |
| AndroidX App Startup changes | **Defer** | Measure `WorkManagerInitializer` first (BLD-09). |
| WorkManager for new work | **Reject** | No new persistent background work is needed. |
| Device-tier rendering system | **Reject** | No effect justifies it; no blur exists. |
| Forced 120 Hz / `setFrameRate` | **Reject** | System policy is correct; `Surface.setFrameRate` is API 30+. |
| `material-icons-extended` replacement | **Defer (P3)** | R8 removes unused icons in optimized builds. |
| Material3 `ModalBottomSheet` for Crowd Insights | **Defer (P3)** | Changes the navigation model; a spring on the existing sheet is smaller. |

---

## E. Target Android architecture

- **Navigation lifecycle**: unchanged structure (three saved tab roots, Explore anchor). Tab switches cut instantly with a shorter content settle (≤ about 250 ms). Pushed screens get a short shared-axis transition if approved (UI-M1). No retained compositions.
- **State**: same MVVM and `StateFlow`. Narrower composable parameters on Quiet Nearby. Fewer emissions (batched page publication). Static content separated from user marks only where the inspector shows wide recomposition.
- **Caching**: cache-first `CachedReads.stream` for the explore feed within server and embedded-crowd freshness, a process-memory memo for device-location feeds (cleared on sign-out and preferences sync), one crowd display rule that never draws expired crowd as current. `read()` stays for every other caller. Destination details become cache-first only after the backend gives them freshness (P2-16); a single-flight map only if measured (P2-17).
- **Network**: bounded and de-duplicated Quiet Nearby lookups now; backend `primary_photo` on `QuietAlternative` later with field-presence detection. Mapping and encoding off the main thread.
- **Image pipeline**: every large bundled raster through Coil (off-main, display-size decode, bounded cache); postcard atlas split; thumbnails instead of originals for the destination hero; Coil fetcher for owner media; static map snapshots instead of live thumbnail maps; bounded Creator cache with trim callbacks.

```mermaid
flowchart LR
  Art["RovaArtwork(@DrawableRes)"] --> Coil["Coil singleton<br/>(off-main decode, display size,<br/>memory cache, HARDWARE)"]
  Photos["Remote photos"] --> Coil
  Owner["OwnerMediaRef(id)"] --> Fetcher["Coil Fetcher via authenticated MediaService<br/>(memory only)"] --> Coil
  Snap["Offline package"] --> MS["MapSnapshotter once -> filesDir WebP"] --> Coil
```

- **Rendering**: preserve the visual identity. Merge redundant full-screen fills, cache Canvas paths with `drawWithCache`, read animated values in draw or layer phases. Generic-path clips only changed if an API 29/30 trace shows cost.
- **Build**: `demoDebug` (development, default), `demoPerf` (release-like local testing), `liveDebug`, `liveStaging`, `liveRelease`. No `demoStaging`, `demoRelease` or `livePerf`.

---

## F. Performance baseline

All from [`baseline/BASELINE.md`](../../../.agents/tasks/android-perf-audit/baseline/BASELINE.md), captured 2026-12-29, 14:28 to 15:26 IST, on the development laptop (Windows 11, 15.7 GB RAM, under 1 GB free during the release build, JDK 21.0.8). Build-time and static measurements only.

### F.1 Build results

| Variant | Result |
|---|---|
| demoDebug | PASS |
| liveDebug | PASS (up to date) |
| liveStaging | PASS only with `-x :core:brand:verifyBrandAssets` |
| liveRelease | FAIL (brand gate, deliberate). With the gate skipped: Kotlin daemon OOM at default parallelism (environmental); with `--max-workers=2`: R8 succeeds, then FAIL at `lintVitalLiveRelease` (BLD-15). With lint-vital also skipped: PASS, unsigned measurement artifact only. |
| demoPerf | Does not exist yet |

### F.2 APK size (universal, 4 ABIs, MiB)

| APK | Total | dex (files, compressed / raw) | res/ | native libs (all ABIs) |
|---|---|---|---|---|
| demoDebug | 129.6 | 26, 28.2 / 86.6 | 49.5 | 47.6 |
| liveDebug | 130.2 | 26, 28.2 / 86.6 | 49.5 | 47.6 |
| liveStaging (debuggable, unminified) | 122.6 | 26, 28.0 / 86.2 | 45.4 | 47.6 |
| liveRelease unsigned (R8 + shrink, gates skipped) | 94.2 | 1, 3.2 / 6.4 | 42.5 | 47.6 |

### F.3 Static image and Compose data
- Packaged raster images: 147 files, 49.1 MB on disk, 140.8 MB decoded ARGB_8888 if all were decoded. 13 photographs at 6.00 MiB decoded each (78.0 MiB together, 32.4 MB on disk).
- Compose compiler: 389 named composables, 325 restartable, 325 skippable, 59 unstable parameters, 104 unstable classes; strong skipping on.
- Unit tests: 761 tests in 34 module test tasks, 0 failures, 8 skipped; the run reports BUILD FAILED only because of BLD-16.

### F.4 Device
Nothing Phone (3a) (A059, SM7635), Android 16 (API 36), 7.6 GB RAM, `heapgrowthlimit=256m`, 1080 × 2392, 120/90/60/30 Hz with adaptive selection, animation scales 1.0. Installed: `com.rova.app.demo.debug` 0.1.0-demo-debug, dexopt `run-from-apk`. Its installed `base.apk` (99,004,624 B) is not the APK measured above (probably a single-ABI IDE deploy; inferred, not verified).

### F.5 Missing measurements

Every runtime metric is **missing**:
- Cold, warm and hot startup (TTID and TTFD), any variant, any device.
- Frame timing (p50/p90/p95/p99, jank %, missed deadlines) for tab switching, rapid tab switching, scrolling, Quiet Nearby open, destination detail, search, map pan/zoom, bottom sheets.
- Navigation response latency and the actual length of the reveal on device.
- Memory (PSS, Java/native/graphics), GC counts, leak checks.
- CPU, GPU and main-thread utilization; Perfetto traces.
- Network request counts (including the ~33 on Quiet Nearby), bytes, cache-hit behavior, image load time.
- Slow network, offline, failure, memory pressure, thermal, battery saver, extended use.
- Budget devices (realme RMX3782, about 3.5 GB RAM, API 35) and 60/90 Hz settings; Android 10/11 dropped (minSdk 33).
- Macrobenchmark and Baseline Profile results; AAB and per-ABI download size; instrumented tests.

Why: the phone was in personal use (foreground Instagram at 15:11), the demo backend was not listening on laptop port 8000 and `adb reverse` had no rules, and the phone disconnected at 15:25 (baseline section 7). The procedure to collect them is in [NOTHING_PHONE_3A_TESTING_GUIDE.md](NOTHING_PHONE_3A_TESTING_GUIDE.md) and [BENCHMARKING.md](BENCHMARKING.md). Numbers from demoDebug must be labelled as debuggable and never compared directly with demoPerf.

---

## G. Implementation roadmap

Summary only; the full roadmap with per-item files, dependencies, implications, risks, validation, rollback, approval flags and work packages is [ROADMAP.md](ROADMAP.md).

| Priority | Items |
|---|---|
| P0 | demoPerf variant with BLD-01/02/03/08/15 (WP-A); async `RovaArtwork` (MED-01); Creator cache bound (MED-08); "before" measurements on demoPerf |
| P1 | Crowd display rule (NET-06) → cache-first explore stream (NET-02/03/05/07) → Quiet Nearby request fix and recomposition (NET-01, NET-04, UI-S1, UI-L1, MED-07, UI-A1); shorter tab reveal (UI-N4/N5); Offline Maps snapshots (MED-09); postcard split (MED-03); hero thumbnail (MED-05); owner media fetcher (MED-06); lifecycle-bound GPS (MED-12); lazy MapLibre (BLD-05); bounded start gate (BLD-06); TTFD hook (BLD-07); MapLibre renderer A/B (BLD-04); test-task fix (BLD-16) |
| P2 | Asset resize and WebP (MED-02); stickers/onboarding async (MED-04); destination map preview (MED-10); GeoJSON diffing (MED-11); crop cap (MED-18); push transitions (UI-M1); graphics and recomposition polish (UI-S2, UI-G1, UI-G3, UI-M2); text and font-scale fixes (UI-A3, UI-A4); request hygiene (NET-09/10/12/14/15); Macrobenchmark module and conditional Baseline Profile (BLD-07); opt-in Compose reports (BLD-11); debug StrictMode; `PostArtwork` async (measure first); cache-first destination detail after backend H-5 (NET-17); explore single-flight only if measured (NET-03) |
| P3 | Creator ambience timing (MED-15), bearing in layer phase (MED-17), conditional requests after backend ETag (NET-11), sheet motion (UI-M3), search pill feedback (UI-A5), banner overlay (UI-L2), header VM scope (UI-S3), startup initializer review (BLD-09) |

---

## H. Before-and-after comparison

**Status 2026-12-31.** The roadmap is implemented except the items listed in [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) section 1. The release-like baseline (`demoPerf` batch 1) was measured on the Nothing Phone (3a); **the final APK has no physical-device measurement**, so the "After" column below is still pending. Measured results with their build, conditions and raw files (debug against release-like, batch 2 against baseline on the realme, emulator swipes) are in IMPLEMENTATION_STATUS.md section 3. Its remaining risks are in section 4 and rollback in section 6.

The comparison table will cover these metrics, each labelled with build variant, compilation state, device, Android version, refresh-rate setting, network and thermal state:

| Metric | Before (demoPerf, no optimizations) | After | Method |
|---|---|---|---|
| Tab switch: frame p50/p90/p99, jank % | 15/23/42 ms, 1.87 % (Nothing Phone, speed-profile; `phase2/measurements/M0-device/`) | pending | `dumpsys gfxinfo` framestats, Perfetto |
| Tab switch: tap to first new frame | pending | pending | Perfetto (input → `Choreographer#doFrame`) |
| Rapid tab switching (20 taps) | pending | pending | gfxinfo, screen recording |
| Cold / warm startup TTID, TTFD | TTID median 268 / 51.5 ms; TTFD not summarized (same raw folder) | pending | `am start -W`, `Fully drawn` logcat (after BLD-07) |
| Main-thread decode slices on Explore/Quiet Nearby | pending | pending | Perfetto |
| Memory PSS, graphics, native after the tab journey | 261,908 / 76,316 / 110,988 KB (same raw folder) | pending | `dumpsys meminfo` |
| CPU and main-thread time | pending | pending | Perfetto, `top -H` |
| Quiet Nearby API request count, first open and revisit | first open, warm cache: 6 in 15 s (same raw folder); revisit not measured | pending | backend access log / demoDebug `RovaHttp` |
| Image loading (first Explore art, destination hero bytes) | pending | pending | Perfetto, network bytes |
| Battery behavior (10 min map session GPS time) | pending | pending | `dumpsys batterystats`, `dumpsys location` |
| Android 13 floor compatibility smoke (minSdk 33) | n/a | 2026-12-30: demoPerf (minSdk 33) on an API 33 emulator; signed-out paths only, no crash (backend not running) | API 33 Google APIs x86_64 emulator, functional only |

---

## I. Backend integration requirements

Summary; the full document is [BACKEND_HANDOFF.md](BACKEND_HANDOFF.md).
- **H-1 (required)**: add `primary_photo: Photo | null` (with attribution) to `QuietAlternative`; keep `primary_photo_url` deprecated for one contract version. Removes up to 30 detail requests per cold Quiet Nearby open.
- **H-5**: `freshness` on `DestinationDetail`; confirm `stale_after` semantics and the precedence between the envelope and embedded crowd `valid_until`. The freshness questions for the user are in section L.2.
- **H-6 (optional)**: `ETag`/`304` and `Cache-Control: private` with `Vary: Authorization`.
- Optional: multi-origin Quiet Nearby (H-2), batch summaries (H-3), sized photo variants for cards.
- Auth, error envelope, rate-limit, cancellation and provider-spend questions, and backward-compatibility rules.
- Android never depends on an unshipped field: optional DTO fields with defaults, feature detection by field presence, the bounded client fallback kept.

## J. Physical-device testing guide

Summary; the full guides are [NOTHING_PHONE_3A_TESTING_GUIDE.md](NOTHING_PHONE_3A_TESTING_GUIDE.md) (install `demoPerf`, connect the demo backend, smoke-test R8, collect Perfetto traces and frame, startup and memory data, validate each work package) and [BENCHMARKING.md](BENCHMARKING.md) (reproducible procedures for every TASK.md section 27 scenario, with conditions to record). Steps that need `demoPerf` or later work are marked as depending on unimplemented work.

---

## Remaining limitations and risks

- Implementation status, measured results, current risks and rollback are in [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md). No "expected improvement" is confirmed on the final APK, which has not been measured on a device. Bullets below that describe planned behaviour were written before implementation.
- Android 10 to 12 are no longer supported (minSdk 33). No physical Android 13 or 14 device was available; the API 33 floor is checked on an emulator, which gives functional, not performance, evidence.
- R8 passed the smoke journeys (FEAT-001 and FEAT-006); that is functional evidence only.
- The demo backend runs on the laptop; network timings over `adb reverse` or LAN are not representative of mobile networks.
- `docs/ARCHITECTURE_DECISIONS.md` and `docs/android/*.md` updates are proposed only (ROADMAP section 6); they need a concurrency check with the backend agent before any edit.
- `PostArtwork`, `IntegratedScene` and `PostcardPaper` still decode their 0.4 to 1.5 MB assets on the main thread after P0/P1 (P2-15, measure first), because their layout depends on the image's intrinsic size.
- The first show of each bundled artwork per process now appears a frame or more after its screen (P0-07). This is most visible on sign-in.
- Explore cache-first reads skip the network for at most the 300 s explore envelope after a fetch (shorter only when an embedded observed condition expires first). The rule is the user's decision Q2 (a), section L.5. Destination details still refresh on every open (NET-17 deferred).
- `RewardCatalogue.kt:158` (four reward JPEGs) and `SetupChrome.kt:141` (`coast.png`, `name_tag.png`) still decode with `painterResource` on the main thread after P0/P1, about 1.1 to 1.5 MB each (review C5). They are in P2-15, measure first.
- A Quiet Nearby open that starts while Explore's first request is in flight can still send a second `/explore` (no single-flight in P1).
- P1-14 (bounded start gate) is blocked and not implemented, so cold start still waits for session restore.
- The onboarding line that promised "live crowd insights" was replaced with "Know the crowds. Find your calm." (decision D12).
- A failed refresh that falls back to the saved copy is shown with "Saved" and its time, not with an error or offline banner (L.5; review F3). The shell's offline banner appears only while the device has no connectivity.
- After a missed reconnect (Explore not composed when connectivity returned) or an HTTP 500, Explore's automatic revalidation stays off until the user pulls, retries or changes the area, or the app restarts; the content stays with "Saved" and its time (review P-09). No client retry interval is added.
- The destination screen and Quiet Nearby re-evaluate crowd expiry with `delay`, which does not advance while the device sleeps. The destination screen also re-evaluates on `onStart()`; Quiet Nearby's existing `reading()` timer re-evaluates on its next composition (L.7.3).
- Quiet Nearby's "Couldn't refresh" banner is drawn above the content by the existing message slot and moves the content down for 5 s, as the other Quiet Nearby messages do today (P1-05).

---

## K. Revision 2: response to the independent review

Every finding in `.agents/tasks/android-perf-audit/review/audit-review.md` was checked against the code. None was rebutted; each changed the plan as below.

| ID | Sev | Resolution | Where |
|---|---|---|---|
| F-01 | HIGH | Patch-based rollback replaced by per-item byte copies in `rollback/<item>/before/`, a manifest with pre- and post-edit SHA-256, a hash check before restoring, newest-first order across items that share a file, and no writes to `snapshot/` | ROADMAP 1.4 |
| F-02 | HIGH | Restore-time refresh runs in an application-scoped `async` with a 3 s bounded wait; the non-cancellable rotation is kept; worst case corrected to 7 s; `watchSessionExpiry` starts from the routed state; tests with a delayed server for late `Rotated` and late `Rejected` | ROADMAP P1-14; C.2 BLD-06; BACKEND_HANDOFF H-7; testing guide 6 |
| F-03 | HIGH | `observeDestination` keeps refreshing (NET-17 moved to P2-16, after backend H-5); `stream` validity is the earlier of the envelope and the earliest embedded crowd `valid_until`; test for a 3-minute-old copy with 120 s crowd validity (revision 3: the 120 s figure was wrong, see L.1; the test now uses a synthetic short `observed` validity) | ROADMAP P1-03, P2-16; C.0; C.2 NET-02, NET-17 |
| F-04 | MEDIUM | No single-flight map in P1; sequential reuse through the fresh cache and memo; the shared in-flight design with its scope, waiter and removal rules is P2-17, only if S7 shows concurrent duplicates | ROADMAP P1-03, P2-17; C.0 |
| F-05 | MEDIUM | `DeviceAreaMemo` cleared by `DataCleanup.onSignedOut` with a generation check; `syncPreferences` success invalidates `explore/*` and the memo; entitlement changes need none (the Plus field is not read by any screen) | ROADMAP P1-03; ADR-A270 amendment |
| F-06 | MEDIUM | `currentLevelAt` treats a null `validUntil` as not current; the backend never sends a usable condition without it (`engine.py:316`) | ROADMAP P1-02; C.2 NET-06 |
| F-07 | MEDIUM | Hidden Gems stay on `read()`; the Plus rule is dropped from the data layer and the amendment; no new module edge | ROADMAP P1-03, section 4 |
| F-08 | MEDIUM | P1-03 and P1-04 flagged **A/P**; checklist row added | ROADMAP P1-03, P1-04, section 7 |
| F-09 | MEDIUM | Quiet Nearby reads the feed through `observeExplore(area, IfStale).last()` | ROADMAP P1-05; C.2 NET-01, NET-03 |
| F-10 | MEDIUM | Request-count regex matches `--> METHOD host/path` (no scheme); note that the logger is a network interceptor, so retries count separately | BENCHMARKING section 4; testing guide 5.6 |
| F-11 | MEDIUM | Setup-theme and sign-in images join P0-07 through `RovaArtwork`; `PostArtwork`, `IntegratedScene` and `PostcardPaper` recorded as a measure-first P2 item and a limitation | ROADMAP P0-07, P2-15; C.2 MED-01 |
| F-12 | MEDIUM | Page 1 published as soon as its photos resolve, then pages 2 and 3 together (3 emissions) | ROADMAP P1-05, P1-06; C.2 UI-S1 |
| F-13 | MEDIUM | `MapSnapshotter` created and started on Main, WebP written on IO (`WEBP` on API 29); the logo and attribution overlay disabled to match the live thumbnail; no retry loop on error | ROADMAP P1-07; C.2 MED-09 |
| F-14 | LOW | `ReportDrawnWhen { state.feed !is UiState.Loading \|\| state.areaRequired }` | ROADMAP P0-04; C.2 BLD-07 |
| F-15 | LOW | Mapper keeps the URL with `attribution = null`; the uncredited photo is dropped by `hasCredit()`. The ~33 match is described as an inference | BACKEND_HANDOFF 1.1, 1.2; C.2 NET-01 |
| F-16 | LOW | GPS runs only while `resumed && granted`; `onResume()`/`onPause()` from the existing `LifecycleResumeEffect`; existing test updated | ROADMAP P1-08; C.2 MED-12 |
| F-17 | LOW | `failOnNoDiscoveredTests` rule placed inside `disableNonDebugHostTests()`; stale comments at `RovaBuild.kt:105-106` and `AppConfig.kt:44-45` updated in P0-01 | ROADMAP P0-01, P0-05 |
| F-18 | LOW | `isProfileable = true` on the `perf` build type; no perf manifest | ROADMAP P0-01, ADR-A013 amendment |
| F-19 | LOW | Every P1-P3 file has an owner, including WP-E2 for phase 2; hand-over table includes `MapPreviewSnapshots.kt` | ROADMAP section 3 |
| F-20 | LOW | `crossfade(false)` on the `RovaArtwork` request; first-show appearance flagged as V (minor) | ROADMAP P0-07 |
| F-21 | LOW | "2 free per-host slots" replaced by "at most 3 concurrent detail lookups" | ROADMAP P1-05; C.2 NET-04; BACKEND_HANDOFF 1.3 |
| F-22 | LOW | The failure-only rule for `explore/device` is written as a new rule in the ADR-A270 amendment, not attributed to ADR-A271 | ROADMAP section 6 |
| F-23 | LOW | Destination → crowd sheet → map is 2 detail requests; NET-17 corrected; BENCHMARKING S13 expects 2 (no P1 change) | C.2 NET-17; BENCHMARKING S13 |
| F-24 | LOW | Absent-versus-null detection uses a non-null `JsonElement` property with a private sentinel default (or a custom serializer), with tests for both payloads | BACKEND_HANDOFF 4.2 |

---

## L. Revision 3: second review findings C1 to C10 (phase 2)

Source: `.agents/tasks/android-perf-audit/review/audit-review.md` (verdict CHANGES_REQUESTED: C1 and C2 MEDIUM, C3 to C10 LOW) and the user's instructions in `.agents/tasks/android-perf-audit/TASK_PHASE2.md`. Backend code and the contract were read only. No file under `android/`, `backend/` or `contracts/` was edited.

### L.1 Crowd freshness: seven separate concepts (C1)

Checked in this revision against `contracts/openapi.yaml` 0.4.0, `backend/app/**` (read only) and the Android code. These seven values are different things. The plan never uses one in place of another.

| # | Concept | What it is | Value today | Source | How Android uses it |
|---|---|---|---|---|---|
| 1 | Client-side cache lifetime | How long Room keeps a cached document, and the validity used when the server sent none | Retention 7 days (`maxRetention`). Fallback validity 15 minutes (`fallbackMaxAge`), used only for responses without `freshness` (destination details) | `android/core/database/.../cache/CacheStore.kt:45-60` | Storage and offline serving. It never makes a crowd level current. Live crowd, heatmap, prediction and Quiet Nearby responses are not cached (section B). |
| 2 | Client-side refresh frequency | When the app sends a request | No periodic polling on Explore or Quiet Nearby. Requests go out on screen open, on area change, on pull to refresh, on reconnect (`RefreshOnReconnect`) and on retry. Map discovery polls `GET /crowds/conditions` every 300 s while the screen is started (`MapDiscoveryScreen.kt:155-158`). Quiet Nearby's `reading()` timer only redraws when `valid_until` passes and sends nothing (`CrowdViews.kt:71-77`) | Android code | Unchanged by this plan. The proposed cache-first rule (L.2, Q-C1-2) adds no timer and no polling. |
| 3 | Backend cache lifetime (response envelope) | `Freshness {generated_at, as_of, stale_after, max_age_seconds}` on a response. Contract: "Clients may display cached data until `stale_after`, then mark it stale" (`openapi.yaml:7360`) | 300 s for explore and discovery lists (`DISCOVERY_MAX_AGE`, `discovery/service.py:34`). 120 s for the crowd endpoints: conditions, heatmap and quiet-nearby (`CROWD_MAX_AGE`, `crowds/router.py:47, 50-54`). 120 s for the local-awareness and footprint feeds. `DestinationDetail` has none. No `Cache-Control` or `ETag` headers | Backend code, contract | Stored with each cached document as `valid_until` (`CachedReads.put`). Proposed: the main limit on skipping a revalidation (Q-C1-2). |
| 4 | Provider data validity | `CrowdCondition.valid_until` on each condition | `estimated` and `unavailable`: `as_of` + `crowd_condition_validity_minutes`, 60 minutes by default (`core/config.py:74`; `crowds/engine.py:186, 257, 274`). Conditions are recomputed every 5 minutes (`crowd_aggregate`, `workers/scheduler.py:14`). `observed`: the authorized source's `valid_for_minutes`, 5 to 240 minutes after `observed_at` (`crowds/schemas.py:150`, `crowds/router.py:417`). When read, an expired condition becomes `unavailable` with reason `stale` (`engine.py:316`) | Backend code | P1-02: a level is drawn as current only while `now <= valid_until`. Proposed: an embedded `valid_until` earlier than the envelope also triggers revalidation (Q-C1-2). |
| 5 | Actual crowd observation time | `CrowdCondition.as_of` | `estimated`: the end of the 15-minute aggregation window (`engine.py:246`). `observed`: the source reading's `observed_at` (`engine.py:242`). Envelope `as_of` on crowd endpoints is the newest item `as_of` (`crowds/router.py:111, 281`). It differs from `generated_at` (response time) and from Room's `fetched_at` (when the device stored it) | Backend code | Shown as "as of HH:MM" where the layout has room. It is never replaced by the fetch time. |
| 6 | Historical and predicted crowd | `status = predicted`, `basis = historical_model`; Plus `GET /crowds/predictions` windows and best time | Model forecast, Plus only | Contract `CrowdCondition.status`, `crowds/router.py` | Never drawn as a current level. Labelled as a forecast, as today (`CrowdViews.kt`). Not cached. |
| 7 | Verified live crowd | The contract has no "live" field or flag | Nearest equivalent: `status = observed` with `basis = authorized_source`, while `now <= valid_until`. `estimated` is relative busyness from the opted-in contributor sample (`basis = simulated` in demo). Quiet Nearby `verified_quieter`/`verified_low` are computed by the server per request and need current evidence (`crowds/quiet.py:4-6`) | Contract, backend code | Today Quiet Nearby's crowd meter labels a level **"Live"** when it is not simulated, not predicted or historical, and has `as_of` and `valid_until` (`CrowdViews.kt:87-94`, part of the user's uncommitted work). After `valid_until` the meter drops to "No data" with no label (`CrowdViews.kt:72-88`), so an expired level is never called live. In LIVE mode an `estimated` contributor-sample level is also labelled "Live". The meter's condition is the network `quiet-nearby` origin crowd, falling back to the feed's embedded crowd (`QuietNearbyViewModel.kt:396-401`, `QuietNearbyScreen.kt:304`). With a cache-first feed, that fallback can come from a saved copy. The onboarding line "Find quieter places with live crowd insights." (`intro_1_body`) also says "live". See Q-C1-3 and Q-C1-4. |

The 60-minute value is the backend's validity window for a published contributor-sample (`estimated`) condition and for an `unavailable` marker. It is not an Android constant: no Android source defines a 60-minute crowd or cache period. It is not a client cache lifetime and not a response envelope. The 120 s value is the response envelope of the crowd endpoints. Revision 2 called it crowd validity, which was wrong. The corrected figures are now used in ROADMAP P1-02, P1-03 and P2-16, in C.2 NET-02, NET-06 and NET-17, in BACKEND_HANDOFF H-5 and in the testing guide section 6.

Provider spend: the crowd reads that the app makes (`conditions_for`, `engine.py:310-330`) read the database. Authorized-source readings are pushed to the backend by a service caller (`ingestCrowdReadings`, `crowds/router.py:385-417`), so no Android crowd request calls an external provider in the code that was read. Whether a destination-detail miss calls a paid photo provider is still BACKEND_HANDOFF H-11. The plan does not add any request. Every cache-first change removes requests.

### L.2 Contract gap and questions for the user (C1)

**What was checked (2026-12-29, phase 2):**
- `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md`, the handoff the user named: **absent**. `docs/handoff/` does not exist. It was checked at the phase 2 launch, in the preflight and again in this revision.
- `docs/HANDOVER_KIRO_LOCAL.md` (2026-12-21): a local demo setup handover. On crowds it says only that they are simulated, that they change while the worker runs (every 5 minutes) and that about 30 % of places are `unavailable`. It defines no freshness rule, so it is not the freshness contract.
- `contracts/openapi.yaml` 0.4.0: defines the `Freshness` envelope ("display cached data until `stale_after`, then mark it stale"). It does not describe `CrowdCondition.valid_until`, does not say which applies when an embedded `valid_until` and the envelope `stale_after` disagree, and has no notion of "live" crowd data.

**Gaps:**
- G1. The authoritative backend handoff is missing.
- G2. The contract does not say whether a client may keep showing a saved response inside its envelope after an embedded crowd `valid_until` has passed, or whether it must revalidate.
- G3. The contract does not define "verified live" crowd information.
- G4. Values can change: the backend agent's next batch is not visible to Android. The plan reads every value from the responses and hardcodes none, so a change of 60 minutes, 120 s or 300 s needs no app change. A changed meaning would.

**Questions (answered by the user on 2026-12-29; answers in L.5):**
- **Q-C1-1. Source.** Is `KIRO_BACKEND_INTEGRATION_2026-12-29.md` coming, or is it elsewhere? If not, may Android treat contract 0.4.0 plus the backend behaviour in L.1 (read only) as the freshness contract until it exists? *Recommended: yes.*
- **Q-C1-2. Revalidation trigger for saved explore feeds.** (a) Revalidate (one request) when `now` reaches the earlier of the envelope `stale_after` and the earliest embedded usable crowd `valid_until`; before that, send no request. (b) Revalidate only at `stale_after`; a level whose `valid_until` passes earlier is hidden by the P1-02 rule until the next revalidation. *Recommended: (a). It is the stricter option and in practice differs from (b) only for `observed` readings with short validity.*
- **Q-C1-3. Showing a saved copy first.** On a cold start, may the saved feed appear immediately, with its "as of" time and the stale marker when past `stale_after`, and the revalidation running in the background? Crowd levels in that copy would be drawn only while their own `valid_until` holds (P1-02), and never labelled as current or live after it. How a level from the saved copy is labelled before then is Q-C1-4. *Recommended: yes. This is the user's "immediate cached presentation, then asynchronous revalidation".*
- **Q-C1-4. What may be labelled "Live".** Quiet Nearby's meter labels any current, non-simulated, non-predicted level "Live" (`CrowdViews.kt:92`), including an `estimated` contributor-sample level in LIVE mode and a level taken from a saved feed copy. Which should apply? (a) Keep today's rule: "Live" while `now <= valid_until`, whatever the source. (b) "Live" only for a level from a network response in this session; a level from a saved or served-offline copy shows its "as of" time instead. (c) Also restrict "Live" to `status = observed`. *Recommended: (b). It is the smallest change that keeps saved data from being presented as live; (c) is a product decision. The demo always shows "Demo", so the demo cannot show any of these.* The onboarding line stays unchanged unless the user says otherwise.

**Before the answer, these could proceed** (no freshness semantics involved): all P0 items, P1-01, the NET-05 dispatcher change in P1-03, `cachedPhoto` (P1-03), P1-04 Part A and the P1-05 refresh lifecycle (C2), P1-05 lookup de-duplication and its bound, P1-06 to P1-09 and P1-11 to P1-16.

**Waited for the answer (released by L.5):** P1-02 (confirmation of the display rule, Q-C1-3), the `stream` cache-first path, `observeExplore` and `DeviceAreaMemo` (P1-03), P1-04 Part B, the cache-first feed read in P1-05, P1-10, the ADR-A270 amendment text, P2-16, and any change to the Quiet Nearby "Live" label (Q-C1-4; it would be a new WP-E item in `CrowdViews.kt`, flagged **P/V**).

### L.3 Pull-to-refresh lifecycle (C2)

The revision 2 defect: under `RefreshPolicy.Always`, `stream` emitted the cached copy first and P1-04 cleared `isRefreshing` on that emission, so the indicator stopped before the network answered. A non-servable failure after a cached emission was dropped. Revision 3 fixes both in ROADMAP P1-03 (`stream` steps 1 to 4), P1-04 Part A and P1-05:

| User requirement (`TASK_PHASE2.md` section 2) | How the plan meets it |
|---|---|
| Indicator stays on until success, failure, cancellation or timeout | `isRefreshing` is cleared only in the load coroutine's `finally`, never on an emission. Timeouts are the existing OkHttp call (60 s) and connect (15 s) timeouts, which become `Offline`, and the 10 s location timeout. For Quiet Nearby the operation ends when the refreshed content is published; photo enrichment continues without the indicator. |
| Not stopped right after launching async work | Under `Always`, `stream` emits once, the result of `read()`. There is no cached emission to stop on. |
| Refresh stays non-blocking | All work runs in `viewModelScope` coroutines; mapping and JSON run on the Default dispatcher (NET-05). |
| Existing content stays visible | A refresh never sets `Loading`. `Offline` keeps the cached content, and a served-offline copy arrives as stale content. A non-servable error shows the error state, as today. Keeping content with a local error would change product behaviour, so it is offered in ROADMAP section 7 and not planned. (Superseded in revision 5, review P-02: see L.7.2.) |
| Scrolling and navigation stay responsive | No main-thread blocking. The indicator is the existing `PullToRefreshBox`. |
| Duplicate refreshes prevented or coordinated | `onPull()` returns early while a pull refresh is in flight, and `onReconnect()` does nothing while any load is in flight, so a pull and a reconnect at the same time send one request. A pull during a non-refresh load (area load, automatic revalidation) cancels and replaces it (revision 4, review F1). An area change or retry supersedes and cancels a refresh. |
| Cancellation handled | A `loadToken` stops a superseded refresh's `finally` from clearing a newer refresh's indicator. The cancelled request is cancelled through `loadJob`. |
| Errors never leave the indicator on | `finally` runs on every exit path, including exceptions and early returns. |
| State survives recompositions | `isRefreshing` lives in the ViewModel `StateFlow` and is read with `collectAsStateWithLifecycle`. A Robolectric Compose test checks the indicator across a forced recomposition. |
| No artificial delay | No delay, debounce or minimum spinner time. The timeout test asserts the virtual time equals the fake's delay. |
| Tests: success, failure, cancelled, concurrent | `ExploreViewModelTest` and `QuietNearbyViewModelTest` cases listed in P1-04 Part A and P1-05 (plus timeout), and `CachedReadsStreamTest` emission-count cases for `Always` and for failures after a cached emission. |

### L.4 LOW findings

| ID | Resolution | Where |
|---|---|---|
| C3 | `cachedPhoto` is `suspend fun cachedPhoto(id: EntityId): Photo? = null` | ROADMAP P1-03 |
| C4 | `load` takes an explicit `policy`; `retry()` passes `Always` with `refreshing = false` (no indicator) | ROADMAP P1-04 Part A and Part B, P1-05 |
| C5 | Reward JPEGs (`RewardCatalogue.kt:158`) and setup chrome PNGs (`SetupChrome.kt:141`) added to P2-15 (measure first) and to the limitations | ROADMAP P0-07, P2-15, section 3; Remaining limitations |
| C6 | "about 20" replaced by "up to 30 (3 pages × 10 alternatives, fewer when pages overlap); at most 3 in flight" | BACKEND_HANDOFF 1.3 |
| C7 | The stray file was deleted by the orchestrator before phase 2; the full-rollback check expects no exception | ROADMAP 1.4; status line above |
| C8 | One sentence in BENCHMARKING section 4: the `RovaHttpClients.kt:23-24` and `BaseOkHttpClient.kt:9` comments predate ADR-A415; no interceptor is contributed to `@EnvironmentInterceptors` | BENCHMARKING section 4 |
| C9 | Two-preview cap kept, `take(2)` computed once; snapshot files keyed `{regionId}-{packageVersion}-{theme}`, older files deleted on write | ROADMAP P1-07; C.2 MED-09 |
| C10 | S21 uses `HIDDEN`, to be confirmed on the device | BENCHMARKING S21 |

### L.5 User decisions on C1 (binding; `phase2/C1_DECISIONS.md`)

**Freshness authority (Q1: yes).** Until the backend handoff is available in this checkout, contract 0.4.0 and the verified backend behaviour in L.1 are the provisional freshness rules. The plan does not wait for the handoff. Assumptions to reconcile when the handoff appears:
- A1. `stale_after` is the response reuse limit: the client may show the response without revalidating until then (contract `Freshness` description).
- A2. `CrowdCondition.valid_until` is the validity of that observation or estimate. After it, the level is not current, even inside the envelope.
- A3. `as_of` on a condition is the observation (or aggregation window end) time. Room's `fetched_at` is the response fetch time. Neither is replaced by the other.
- A4. `status` and `basis` are the only provenance. `observed` + `authorized_source` is an observation, `estimated` + `rova_contributor_sample` is an estimate, `predicted` or `historical_model` is a forecast and `simulated` is demo data.
- A5. No live-data recency threshold exists in the contract or the backend. So "Live" cannot be justified (Q4 below).
- A6. Every value is read from the response. Android hardcodes no TTL and changes no backend policy.

The user's eight terms map to L.1 as follows: response reuse duration (row 3, `stale_after`); feed staleness (`now` after `stale_after`; shown as stale or served-offline); crowd observation validity (row 4); observation timestamp (row 5, `as_of`); response fetch timestamp (Room `fetched_at`, the `asOf` of a cached explore copy because the explore envelope sends `as_of = null`); estimated (row 4/7, `status = estimated`); predicted (row 6); verified live (row 7, never shown, A5).

**Revalidation of the explore feed (Q2: option (a), with safeguards).**
- Revalidation time `revalidateAt` = the earlier of the feed's `stale_after` (envelope `validUntil`) and the earliest `valid_until` of the usable (level-bearing) crowd conditions embedded in the feed. `unavailable` markers do not count, because their expiry changes nothing on screen.
- Event-driven, never a timer: the check runs when Explore starts collecting (cold start, area change) and when the Explore screen returns to `STARTED` (tab revisit, app foreground). If `now >= revalidateAt`, one `IfStale` load runs without the pull indicator. No timer, no polling, and nothing runs while the screen is not started. Quiet Nearby gets no new trigger: its existing load events read the feed with `IfStale`, so its heavier `quiet-nearby` calls are not repeated by crowd expiry.
- Deduplicated: a check is skipped while any load is in flight. A reconnect during any load in flight sends nothing (`onReconnect()`). A pull during an automatic revalidation **cancels and replaces it**: the revalidation's request is cancelled and one `Always` request follows, so at most one cancelled request precedes the pull's request (ROADMAP P1-04 Part A, `onPull()`; revision 4, review F1). A second pull during a pull joins it.
- Saved-copy re-emission (corrected in revision 5, review P-01): a saved copy that equals the content already on screen for the same area is not re-applied, so "Saved" does not flash over the same content. Any other saved copy is applied, stale or not, online or not (L.7.1; ROADMAP P1-04 Part B). The revision 4 rule (skip every saved-copy emission during an automatic revalidation) is withdrawn: it could drop a newer copy.
- No loop on expired timestamps: when a revalidation returns a feed whose `revalidateAt` is already `<= now` (clock skew, or a condition expiring within seconds), automatic revalidation is switched off for that content. Only a pull, a reconnect, an area change or the next successful load can switch it on again.
- Failed refresh, defined (revision 4, review F2): `CachedReads.onFailure` returns a saved copy as `DataResult.Success` for `Offline`, 5xx and `RateLimited` whenever one exists (`CachedReads.kt`, `isServableFromCache`). A revalidation runs only when a copy exists, so in production its failure usually arrives as that `Success`. `stream` therefore emits `Sourced.refreshError`, the network error behind a served-offline copy. A load has failed when its result is a `Failure` or its `refreshError` is set.
- Backoff on failure: after a failed automatic revalidation, there is no automatic retry until the next reconnect load, a user pull, a retry or an area change. For `RateLimited` with `Retry-After` (`RovaError.RateLimited.retryAfterSeconds`, carried as the `Failure` error or the `refreshError`), neither `onStart()` nor a reconnect sends a request before `now + retryAfterSeconds` (review F7). User actions (pull, retry, area change) are always allowed. No client interval is invented.
- Response reuse respected: no request while `now < revalidateAt`.
- Coordinated expirations: one `revalidateAt` per feed, the earliest one. One `/explore` request refreshes every embedded level at once. No request is made per destination or per level, and no detail or provider lookup is made because of an expiry.

**Cold start (Q3: yes).**
- Manual area: the saved feed from Room is shown on the first content frame, followed by the asynchronous revalidation above. Startup and navigation never wait for it.
- Device location: the persisted `explore/device` copy has no coordinates (ADR-A271), so it cannot be shown to be "usable" for the current position. It stays failure-only, and the in-process memo serves revisits. P1-10 remains optional, default no.
- Fetch time: while a saved copy is on screen and no network result has replaced it, Explore shows "Saved HH:MM" (its `fetched_at`), or "Saved" with the short date and time when the copy is not from today, because Room keeps copies for up to 7 days (review F10). It is drawn in an overlay so it causes no layout shift, and it disappears only when a network result arrives. A device-area memo emission counts as a saved copy, with the memo's store time.
- Failed refresh with a saved copy (corrected in revision 4, review F3): today a served-offline copy reaches Explore as `Success` and is drawn as `Content`, with no banner (`UiStateContent.kt` draws a banner only for `UiState.Offline`). The app shell's offline banner (`RovaAppShell.kt`) shows only while the device has no connectivity, and without an as-of time. Revision 3 said served-offline copies "keep the existing offline banner with the as-of time"; that was wrong. With `refreshError`, Explore keeps or sets "Saved" (with the copy's fetch time) after a refresh that fell back to the saved copy, so the user can see the content was not updated. Adding the offline banner for this case is offered as an option in ROADMAP section 7, not planned.
- Expired crowd levels: the card and all other destination data stay. Only the level is replaced by the unavailable state in the same slot (P1-02: the destination Crowd Now panel shows the unknown level with "Out of date", pins and related cards show the unknown style; Quiet Nearby meter "No data" with the source line "Expired", so the badge keeps its height). The destination screen re-evaluates at the next `valid_until` without a request (L.7.3).
- Scroll and interaction state: a new `Content` replaces the old one in the same composition slot, and the scroll state is hoisted so `Content` → `Offline` → `Content` keeps the position. Compose tests cover this.
- Offline and temporary failures: the saved copy stays with "Saved" and its time, the app shell's offline banner shows while the device has no connectivity, and nothing loops.
- Scope of the crowd term (review F9): Explore draws no crowd level (no file under `feature/explore/src/main` reads a crowd field). The `valid_until` term in `revalidateAt` protects the shared feed that Quiet Nearby reads for its fallback crowd (`QuietNearbyViewModel.kt:396-401`) and keeps the saved explore copy from carrying expired levels longer than needed. Quiet Nearby itself has no automatic revalidation; its meter hides an expired level with its own timer. The on-device crowd-expiry check is on Quiet Nearby (testing guide section 6). Narrowing the term to Quiet Nearby only would change the approved Q2 (a) rule, so it is not proposed.

**Crowd label (Q4: option (c), conservative).** The targeted edit of the Quiet Nearby meter label in `CrowdViews.kt` (the user's uncommitted work) is authorized. Only the `source` branch of `reading()`, the expired source text and the level gate change. The level gate (revision 4, review F4): `reading()` and `CrowdSummary` draw a level only when `currentLevelAt(now)` returns one (P1-02). Today they use `isStaleAt`, which is false for a null `valid_until`, so a usable level without `valid_until` would still be drawn; the row "`valid_until` missing" below needs this change. Because no authoritative live threshold exists (A5), **"Live" is never shown**:

| Server data (now ≤ `valid_until`) | Source label |
|---|---|
| `status = observed`, `basis = authorized_source` | "Observed" |
| `status = estimated`, `basis = rova_contributor_sample` | "Estimated" |
| `basis = simulated` | "Demo" (unchanged) |
| `status = predicted` or `basis = historical_model` | "Typical" (unchanged) |
| `basis` missing or inconsistent with `status` | no source label; the level is still drawn (no provenance is invented) |
| `valid_until` passed (a usable level, whether it passed while shown or before the first frame; revision 5, review P-04) | level "No data", source "Expired" |
| `valid_until` missing, or `unavailable` | level "No data", no source label (P1-02: a null `valid_until` is never current) |
| `as_of` missing | label per the rows above; no as-of time is shown |

If the backend later defines a live threshold, "Live" can be added as one row. The same rule applies to a cached observation.

**Tests required by the user and where they live:**

| Case | Test |
|---|---|
| Fresh observed; cached still-valid observation; valid but not live; recently downloaded estimate; predicted; expired; missing timestamps; missing provenance | `feature/quietnearby/src/test/.../CrowdSourceLabelTest.kt` (new, pure functions `crowdSourceLabel(condition, expired: Boolean)` and `crowdMeterCount(condition, expired, now)`, ROADMAP P1-02b; a usable condition with null `valid_until` → count 0, "No data", no source); `core/model/.../CrowdDisplayTest.kt` (P1-02) |
| Offline startup | `CachedReadsStreamTest` (stale copy offline → cached, then served-offline with `refreshError = Offline`; the same for 500 and for 429 with `Retry-After: 30`); `ExploreViewModelTest` (saved copy, then served-offline `Success` with `refreshError` → content kept, "Saved" stays set; no saved copy and `Failure(Offline)` → offline state) |
| Concurrent refresh requests | `ExploreViewModelTest`, `QuietNearbyViewModelTest` (P1-04 Part A, P1-05); `ExploreViewModelTest`: `onStart()` during an in-flight load sends no request; `onReconnect()` during a load sends none; a pull during an automatic revalidation cancels it and sends one request (two calls, one cancelled) |
| Multiple crowd-level expirations | `DiscoveryRepositoriesTest`: a feed with three levels expiring 1 s apart gives `revalidateAt` = the earliest and one request after it; `ExploreViewModelTest`: repeated `onStart()` after that sends nothing more until `revalidateAt` |
| Refresh failures and cancellation | P1-04 Part A and P1-05 cases; `ExploreViewModelTest`: a failed automatic revalidation (a `Failure`, or a served-offline `Success` with `refreshError`) is not retried on `onStart()` until a reconnect or pull; a served-offline `Success` with `refreshError = RateLimited(30)` blocks `onStart()` and `onReconnect()` for 30 s of virtual time while a pull still sends a request; a response with `revalidateAt <= now` does not trigger another request |
| Pull during an automatic revalidation; no "Saved" flash for an equal copy; newer copy applied; saved-time date | `ExploreViewModelTest` (ROADMAP P1-04 Part B, review F1, F6, F10, P-01) |

### L.6 Revision 4: plan review findings F1 to F11 (phase 2)

Source: `.agents/tasks/android-perf-audit/phase2/plan-review/plan-review.md` and `plan-gate.json` (verdict CHANGES_REQUESTED; F1 to F4 MEDIUM, F5 to F11 LOW). The code facts behind F2 to F4 were re-checked for this revision: `CachedReads.kt` `onFailure`/`isServableFromCache`, `ExploreViewModel.kt` `load()`, `UiStateContent.kt`, `RovaAppShell.kt` offline banner, `CrowdViews.kt` `reading()`/`CrowdSummary`, `Crowd.kt` `isStaleAt`, `CrowdFacts.kt`. The handoff `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md` is still absent; no freshness semantics changed beyond the user's decisions in L.5.

| ID | Sev | Resolution | Where |
|---|---|---|---|
| F1 | MEDIUM | One rule: a pull during an automatic revalidation (or any non-refresh load) cancels and replaces it, at most one cancelled request. A second pull joins a pull. A reconnect during any load sends nothing. Test counts the calls | L.5 "Deduplicated"; ROADMAP P1-04 Part A `onPull()`, Part B tests |
| F2 | MEDIUM | `Sourced.refreshError: RovaError?` carries the error behind a served-offline copy (`read()` unchanged, through a private `readSourced`). A failed load is `Failure` or `refreshError != null`. `RateLimited(retryAfterSeconds)` sets `retryNotBefore`. `CachedReadsStreamTest` covers 429 with `Retry-After: 30`; the ViewModel test uses that shape | L.5 "Failed refresh, defined", "Backoff"; ROADMAP P1-03, P1-04 Part B |
| F3 | MEDIUM | The revision 3 banner claim is corrected. "Saved" is kept or set while the result is a served-offline copy and cleared only by a network `Success`. Tests use the real repository's shape (saved copy, then served-offline `Success`) | L.5 "Failed refresh with a saved copy"; ROADMAP P1-04 Part A and B; limitations |
| F4 | MEDIUM | `reading()` and `CrowdSummary` gate the level on `currentLevelAt(now)`; testable `crowdMeterCount`; test for a usable condition with null `valid_until` → 0 / "No data" | L.5 label paragraph; ROADMAP P1-02, P1-02b |
| F5 | LOW | One signature, `crowdSourceLabel(condition, expired: Boolean)` | L.5 test table; ROADMAP P1-02b |
| F6 | LOW | During an automatic revalidation with content shown, the saved-copy pre-emission is skipped; test asserts `savedAt` stays null. **Superseded in revision 5 (P-01, L.7.1):** only a copy equal to the content on screen is skipped | L.5; ROADMAP P1-04 Part B |
| F7 | LOW | `onPull()` (always allowed) and `onReconnect()` (respects `retryNotBefore` and in-flight loads); `ExploreRouteScreen` passes `viewModel::onReconnect` to `RefreshOnReconnect` | ROADMAP P1-04 Part A and B |
| F8 | LOW | ROADMAP title and status updated to revision 4, approved scope | ROADMAP header |
| F9 | LOW | The crowd term's purpose is stated (protects the shared feed Quiet Nearby reads); the crowd-expiry device check moves to Quiet Nearby. Q2 (a) unchanged | L.5 "Scope of the crowd term"; testing guide section 6 |
| F10 | LOW | "Saved" shows the short date when the copy is not from today (`savedAtText`); memo emissions are `fromCache = true` with the memo's store time as `asOf` | L.5 "Fetch time"; ROADMAP P1-03, P1-04 Part B |
| F11 | LOW | Onboarding "live crowd insights" added to the limitations and to ROADMAP section 7 as a question for the user; copy unchanged | Remaining limitations; ROADMAP section 7 |

### L.7 Revision 5: plan review findings P-01 to P-10 (phase 2, final targeted pass)

Source: `.agents/tasks/android-perf-audit/phase2/plan-review/plan-review.rev4.md` and `plan-gate.rev4.json` (verdict CHANGES_REQUESTED; P-01 to P-03 MEDIUM, P-04 to P-10 LOW), resolved with the user's binding rules in `phase2/P01_P03_DECISIONS.md`. Consolidated register: `phase2/FINDING_REGISTER.md`. Code re-read for this revision: `ExploreViewModel.kt` (`load()`, `failureState`), `ExploreScreen.kt` (`ExploreRouteScreen`, `ExploreContent`, `CardGrid`), `DestinationViewModel.kt` (`crowdDisplay`, `observe()`, `failure`), `DestinationScreen.kt` (`:218-241`, `CrowdStatus` `:314-322`, `RelatedDestinationCard`), `MapDiscoveryScreen.kt` (`:113, 132, 253-259`), `DestinationViewModelTest.kt`, `DiscoveryRepositories.kt` `observeDestination` (`:121-140`), `CachedReads.kt` (`onFailure`, `isServableFromCache`), `QuietNearbyViewModel.kt` (`load()`, `failureState`, `QuietNearbyMessage`), `QuietNearbyScreen.kt` (message banner), `CrowdViews.kt`, `Crowd.kt`, `DataTestHarness.kt:79`, `SearchViewModel.kt:148-149`. The handoff `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md` was checked again and is still absent (and `docs/handoff/`), so the freshness source is unchanged: the user's decisions in L.5. No freshness semantics changed in this revision.

#### L.7.1 Saved explore feed: decision table (P-01)

"Usable" means the copy decodes, belongs to the current account and request context, and is for the current area. A stale copy is usable. Rows apply to Explore (manual area; device area through the in-process memo, L.5 "Cold start") and, through `observeExplore(...).last()`, to the Quiet Nearby feed read.

| # | Situation | What is shown | Network | Where in the plan | Test |
|---|---|---|---|---|---|
| 1 | Valid saved copy (`now < revalidateAt`) | The copy at once, with "Saved" and its fetch time | None until `revalidateAt` (envelope `stale_after` or the earliest usable crowd `valid_until`) | P1-03 step 3; P1-04 Part B | `CachedReadsStreamTest` fresh copy; `ExploreViewModelTest` row 1 |
| 2 | Stale but usable saved copy | The copy at once, with "Saved" and its time; then the network result replaces it | One `IfStale` request, through `CachedReads` (backend envelope and provider safeguards unchanged) | P1-03 steps 3 and 4 | `CachedReadsStreamTest` envelope expired; `ExploreViewModelTest` row 2, stale-but-different copy |
| 3 | Expired individual crowd levels inside a usable copy | The card and all other data; the expired level shows the unavailable state in its slot | Counted in `revalidateAt` (one request for all levels), never a per-level request | P1-02, P1-02b, P1-03 | `CrowdDisplayTest`, `CrowdSourceLabelTest`, `DiscoveryRepositoriesTest` three levels |
| 4 | No saved copy | Today's initial skeleton (`ExploreSkeleton`) | One request | P1-03 step 2 | `ExploreViewModelTest` row 4 |
| 5 | Corrupted or incompatible copy (does not decode, for example after a schema change) | Treated as no copy: skeleton, then the network result | One request | P1-03 step 2 (`decode` failure → `read()`) | `CachedReadsStreamTest` undecodable copy |
| 6 | Copy from another account or request context | Never shown | As row 4 | Sign-out and account deletion clear Room (`database.clearAll()`, ADR-A273) and the memo (generation check); a preferences sync invalidates `explore/*` and the memo (theme order); keys are per place id; the persisted device copy has no coordinates, so it is never shown first | `DataCleanupAndSyncTest`, `AccountRepositoriesTest`, `DiscoveryRepositoriesTest` memo clear |
| 7 | Explicit pull to refresh | The content stays; the indicator runs until a terminal state | One `Always` request | P1-04 Part A and Part B | Part A tests; background-safe tests |
| 8 | Offline with a usable copy | The copy with "Saved" and its time; the shell offline banner while there is no connectivity | The request fails; served-offline copy (`refreshError = Offline`); no loop | P1-03 step 4; P1-04 Part B | `CachedReadsStreamTest` stale copy offline; `ExploreViewModelTest` offline startup with a copy |
| 9 | Offline without a usable copy | The existing offline state (`UiState.Offline(null)`, retry button) | No retry loop | today's mapping | `ExploreViewModelTest` offline startup without a copy |
| 10 | A saved copy equal to the content on screen, same area | Nothing changes (no "Saved" flash) | As row 1 or 2 | P1-04 Part B saved-copy rule | `ExploreViewModelTest` equal copy |
| 11 | A saved copy different from the content on screen (for example newer, written by Quiet Nearby) | The copy replaces the content, with "Saved" and its time | As row 1 or 2 | P1-04 Part B saved-copy rule | `ExploreViewModelTest` newer valid copy |

Mechanism chosen: equality of the mapped `ExploreHome` with the content on screen. The reviewers proposed a `revalidateAt`-based skip (Opus) or a `willRevalidate` flag (Sonnet). Both still skip a newer copy that is stale, which row 2 and the user's rule ("do not skip usable cached content simply because a network connection is available or a freshness deadline has passed") forbid. Equality needs no API change. Obsolete results cannot overwrite newer state because each new load cancels the previous collection.

#### L.7.2 Background refresh keeps content (P-02)

Initial loading and background refresh are separate states. Initial loading (`feed = Loading`, the skeleton) happens only when nothing is on screen: a cold start without a usable copy, or a load from an error or area prompt. A background refresh (`Start`, `Reconnect`) or a pull (`Pull`) never sets `Loading`, never blanks the screen and, with content on screen, never replaces it with a full-screen error or the area prompt, except when the data was deleted or is no longer authorized:

| Outcome of a pull, reconnect or automatic refresh with content on screen | Explore (P1-04 Part B) | Quiet Nearby (P1-05) |
|---|---|---|
| Success | Applied in place (`Content` → `Content`); the saved-copy rule avoids re-applying equal data | Applied in place, as today |
| Device location unavailable (services off, permission revoked, no fix within 10 s) | Content kept, no area prompt, "Saved" with the content's fetch time; automatic revalidation off until a user action or reconnect | Content kept, no area prompt, "Couldn't refresh. Showing earlier results." banner |
| `Offline` without a saved copy | `UiState.Offline` with the content and the offline banner (today) | Same (today) |
| 5xx or 429 with a saved copy | Served-offline copy, "Saved" with its time; 429 `Retry-After` blocks automatic triggers | Feed read returns the copy (P1-05) |
| `NotFound`, `Forbidden`, `SessionExpired` | Error state (today): deleted or unauthorized data is not kept | Same (today) |
| Any other error (`Validation` including `location_required`, `Unknown`, other 4xx) | Content kept, "Saved" with its time; automatic revalidation off | Content kept, "Couldn't refresh" banner |

Preserved during any refresh: the content and its cards, the scroll position (hoisted `ScrollState`), the selected area, the navigation back stack (the refresh does not navigate), the Hidden Gems hero, and an ongoing gesture (the update is applied in place; the Compose test drags while content changes). Explore has no search input, filters, map camera or expandable components; Quiet Nearby keeps its selected carousel page and wishlist state because only `content` changes. Destination detail already keeps its cached copy on a non-servable failure in the repository (`DiscoveryRepositories.kt:131-137`), so it needs no change for this rule. Area change and the retry button keep today's mapping, because the request context changed or the user asked from an error screen. Retry and backoff: L.5 "Backoff on failure", unchanged.

Implementation notes on Quiet Nearby (implementation review round 1):

- A refresh whose feed read is answered by the saved copy after a failed request keeps everything on screen and shows "Couldn't refresh". The saved copy has no device distances (ADR-A271) and is no newer than the screen.
- A failed first-page `quiet-nearby` call during a refresh keeps that page's earlier alternatives, as pages 2 and 3 do (IR1-02). Their crowd levels still expire at `valid_until`.
- Exception to P-01: on a first load with an expired saved feed, Quiet Nearby waits for the network and shows the saved copy only if the failure is servable. A non-servable failure shows the error state, as before this work (IR1-10). Publishing the saved copy first is a visible change that has not been approved.

#### L.7.3 Expired crowd levels on destination screens (P-03)

Same semantics as Explore (no crowd drawn) and Quiet Nearby (P1-02b): a level is current only while `now <= valid_until` (`currentLevelAt`). On the destination screen (ROADMAP P1-02):
- `crowdDisplay` returns `level = null, stale = true` for an expired usable condition, and `level = null, stale = false` for a usable condition without `valid_until` (no provenance or validity is invented).
- `CrowdStatus` shows "Out of date" when `stale` (it was unreachable with the revision 4 rule), the estimate or prediction label only while the level is current, and nothing otherwise. The Crowd Now panel, the map pin and related cards use the existing unknown style in the same slots.
- Photos, description, hours, related cards and the footprint row are unchanged. The screen re-evaluates at the next `valid_until` (a ViewModel timer and `onStart()`), recomposing once; no request is sent because of an expiry. Fresh data arrives through the existing events (each open refreshes; the retry button) and replaces the crowd slots in place.
- Neither the destination screen nor the Crowd Map renders an "as of" time today, so the testing-guide criterion no longer mentions one.
- The existing `DestinationViewModelTest` assertion `assertEquals(CrowdLevel.LOW, d.level)` for an expired condition changes to `assertNull(d.level)`. New deterministic tests cover valid on entry, expired on entry, expiring while open, refresh after expiry (success, served-offline failure, `NotFound`), offline after expiry and missing `valid_until` (ROADMAP P1-02 Tests).

The destination wording ("Out of date" with the unknown level) and the Quiet Nearby wording ("No data", source "Expired") are the screens' existing strings. No new crowd copy is added.

#### L.7.4 All findings P-01 to P-10

| ID | Sev | Resolution | Where |
|---|---|---|---|
| P-01 | MEDIUM | Decision table L.7.1; saved copy applied unless equal to the content on screen; tests for equal, newer valid and stale-but-different copies and each table row | ROADMAP P1-04 Part B |
| P-02 | MEDIUM | Background-safe failure rule for pull, reconnect and automatic refresh in Explore and Quiet Nearby; `LoadTrigger` table; tests for location failure, non-servable errors, `NotFound`, out-of-order responses and a refresh during a drag | L.7.2; ROADMAP P1-04 Part B, P1-05 |
| P-03 | MEDIUM | `CrowdDisplay` for expired conditions, `crowdStatusText` and the `CrowdStatus` guard, `crowdNow` re-evaluation without requests, the existing test assertion changed, seven new destination tests, testing-guide criterion rewritten | L.7.3; ROADMAP P1-02; testing guide section 6 |
| P-04 | LOW | Fixed: `expiredNow = expired.value || valid_until passed` feeds both helpers; test for a condition expired before the first frame | ROADMAP P1-02b; L.5 label table |
| P-05 | LOW | Fixed: the allowed differences in `CrowdViews.kt` list the two new functions, the two new lines and the imports | ROADMAP P1-02b |
| P-06 | LOW | Fixed: `DataTestHarness.kt:79` changes to pass `Dispatchers.Default` | ROADMAP P1-03 Tests |
| P-07 | LOW | Fixed: `savedAt` cleared on area change, error states and the area prompt; test | ROADMAP P1-04 Part B |
| P-08 | LOW | Fixed: with `Always` the memo is neither read nor emitted; emission-count test | ROADMAP P1-03 |
| P-09 | LOW | Initial value `true` stated. Re-enabling after a missed reconnect is deferred and recorded as a known limitation: a fix would need a client retry interval, which the user ruled out (C1 Q1). Impact: after a missed reconnect or an HTTP 500, Explore keeps the saved content with "Saved" until the user pulls, retries, changes the area or restarts the app | ROADMAP P1-04 Part B; Remaining limitations |
| P-10 | LOW | Fixed: BACKEND_HANDOFF section 6 states what Android sends for search (300 ms debounce, `MIN_QUERY = 2`) and that no Android change depends on the short-query optimization | BACKEND_HANDOFF section 6 |
