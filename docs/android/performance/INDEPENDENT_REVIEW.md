# Independent review: ROVA Android performance audit and plan (revision 2)

> Historical record of the plan before implementation. minSdk has since been raised to 33 (Android 13 to 17 supported), so Android 10/11 and API 29 statements below no longer apply. Current state: [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

Verdict: **CHANGES_REQUESTED**. Both reviewers set `approved: false`.

- Reviewer 1: Claude Opus (`reviewer-opus.md`, `reviewer-opus.json`).
- Independent second reviewer: Claude Sonnet 5.6 (`reviewer-sonnet.md`, `reviewer-sonnet.json`).

Both JSON files are well-formed. Full evidence and fix detail for each consolidated finding: `.agents/tasks/android-perf-audit/review/audit-review.md`.

## Consolidated findings

### MEDIUM

- **C1. Embedded crowd validity is 60 minutes, not "about 120 s".** Raised by Opus. `backend/app/domains/crowds/engine.py:186, 257, 274` sets `valid_until` from `crowd_condition_validity_minutes` (default 60, `config.py:74`). The 120 s figure is the quiet-nearby response envelope (`crowds/router.py:47`). The wrong figure appears in ROADMAP P1-03, AUDIT_REPORT, BACKEND_HANDOFF and testing guide row P1-02, which would record a false failure. Fix: correct each location and test the P1-02 expiry with a clock change or unit tests.

- **C2. Pull-to-refresh spinner ends before the network answers; a non-servable failure is silent.** Raised by Opus and Sonnet. `CachedReads.stream` (P1-03) emits the cached copy for every policy. P1-04 maps each `Success` through a path that sets `isRefreshing = false` (`ExploreViewModel.kt:120-125`), and `ExploreScreen.kt:102-103` binds that flag. Sonnet also found that step 3 emits nothing after a cached emission on a non-servable failure, which ends the refresh silently (`ExploreViewModel.kt:186-193` shows an error today). Fix: `Always` skips the cached emission and calls `read()` once; choose and document the failure behaviour; add tests that `isRefreshing` stays true until the network result; delete the unreachable step 3 branch.

### LOW

- **C3. `DestinationRepository.cachedPhoto` must be `suspend`.** Raised by Opus. `DestinationSnapshots.find` is suspend and reads Room (`core/data/.../discovery/DestinationSnapshots.kt:29-33`).
- **C4. `retry()` policy does not match the stated rule.** Raised by Opus and Sonnet. `ExploreViewModel.kt:90-92` calls `load(..., refreshing = false)`, while P1-04 says `retry()` passes `Always`. Fix: add an explicit policy parameter.
- **C5. Synchronous decodes outside `RovaArtwork` are not planned.** Raised by Sonnet. `RewardCatalogue.kt:158` (four 693 x 553 JPEGs) and `SetupChrome.kt:141` (`coast.png`, `name_tag.png`) decode on the main thread. Fix: route them through `RovaArtwork` in P0-07 or P2-02, or list them as limitations.
- **C6. Backend handoff says "about 20" detail calls; the code bound is 30.** Raised by Opus. `QuietNearbyViewModel` uses `MAX_ALTERNATIVES = 10` across three pages. Fix: "up to 30, at most 3 in flight".
- **C7. Stray `android/AUDIT_REPORT.md` fails the full-rollback check.** Raised by Opus. `diff-against-snapshot.ps1` reports it as new (6 bytes). Fix: add a deletion approval row, or list it as the one expected exception in ROADMAP 1.4.
- **C8. Stale code comments contradict the request-count method.** Raised by Opus. `RovaHttpClients.kt:23-24` and `BaseOkHttpClient.kt:9` predate ADR-A415. Fix: one explanatory sentence in BENCHMARKING section 4.
- **C9. P1-07 Offline Maps snapshot plan is ambiguous.** Raised by Sonnet. "Drop the `packages.take(2)` allocation" could remove the two-preview cap, and the file key uses `styleVersion`, which does not exist (use the package `version`, `MapContracts.kt:92`).
- **C10. BENCHMARKING S21 uses an invalid trim level.** Raised by Sonnet. `UI_HIDDEN` should be `HIDDEN` for `am send-trim-memory`. Not run on a device.

Both reviewers verified the rollback-related, session-refresh and cache assumptions listed in their documents below. Neither reviewer ran a build, a test suite or a device measurement, and this consolidation did not either.

---

# Reviewer 1: Claude Opus

Source: `.agents/tasks/android-perf-audit/review/reviewer-opus.md`

# Independent review 1 (Opus), revision 2: Android performance audit and plan

Reviewed: `docs/android/performance/AUDIT_REPORT.md`, `ROADMAP.md`, `BACKEND_HANDOFF.md`, `NOTHING_PHONE_3A_TESTING_GUIDE.md` and `BENCHMARKING.md` (all revision 2). I checked them against the working tree under `android/` (read only), `baseline/BASELINE.md`, `TASK.md` and read-only views of `backend/`. I also re-checked my first review (18 findings). No build or test suite was run. I did not read the other reviewer's files, `audit-review.md` or `INDEPENDENT_REVIEW.md`. Paths are relative to `android/` unless stated.

**Verdict: CHANGES_REQUESTED** (0 HIGH, 2 MEDIUM, 5 NIT).

Revision 2 closes all 18 earlier findings. The start-gate redesign (P1-14) is now correct against the code. The blocking problems that remain are a wrong backend fact, which leads to a pass criterion that cannot work, and a pull-to-refresh regression introduced by the new `stream` contract.

---

## Status of the first review's findings

| # | Sev | Finding | Status | Evidence in revision 2 |
|---|---|---|---|---|
| 1 | HIGH | P1-14 timeout cannot bound a `NonCancellable` refresh | **Closed** | P1-14 runs `refreshScope.async { refresh(...) }` and then `withTimeoutOrNull(3_000) { job.await() }`. `SessionModule.kt` passes `@ApplicationScope` (it exists, `Dispatchers.kt:42-45`). The worst case is corrected to 7 s (`AppShellViewModel.kt:96-98`, two 2 s waits). `watchSessionExpiry` now starts from the routed state, which fixes the missed-message race I found at `AppShellViewModel.kt:101`. The profile waits can still time out while the rotation holds `mutex`: `AuthInterceptor.kt:31` blocks an OkHttp thread in `runBlocking`, and the Retrofit suspend call itself stays cancellable. Tests use real sockets, as the file's KDoc requires (`DefaultSessionRepositoryTest.kt:36-40`). |
| 2 | MED | Request-count regex matched nothing | **Closed** | BENCHMARKING:89 pattern `'--> (GET\|...) [^/\s]+(/\S*)'` matches `RedactingHttpLogger` output (`url.host + path`). The empty-table warning and the note on network-interceptor retries were added. |
| 3 | MED | Patch rollback could not undo one item | **Closed** | ROADMAP 1.4 uses byte copies plus a manifest with before and after SHA-256 values, LIFO order and a hash check before restore. Nothing is written to `snapshot/`. |
| 4 | MED | No change reached Quiet Nearby's duplicate `/explore` | **Closed** | P1-05 changes `:180` to `observeExplore(area, IfStale).last()`. The flow always emits at least once, so `last()` cannot throw. |
| 5 | MED | Single-flight scope and cancellation undefined | **Closed** | Single-flight was removed from P1. P2-17 lists the needed rules and is gated on S7 evidence. |
| 6 | MED | Null `validUntil` treated as current | **Closed** | `currentLevelAt` returns null for a null `validUntil`. The backend never sends a usable condition without it (`backend/app/domains/crowds/engine.py:316-317`, verified). |
| 7 | MED | Plus rule had no home module | **Closed** | Hidden Gems stay on `read()`, and no `:core:entitlements` edge is added. `hiddenGemsAccess` is never read by a screen (grep: only `Destinations.kt:126` and the mapper). |
| 8 | MED | Cache-first change not flagged for approval | **Closed** | P1-03 and P1-04 are flagged **A/P**, and section 7 has a row for them. |
| 9 | NIT | TTFD field name / `areaRequired` | Closed | P0-04 |
| 10 | NIT | Handoff misdescribed the mapper | Closed | BACKEND_HANDOFF 1.2 |
| 11 | NIT | MapSnapshotter "off the main thread" | Closed | P1-07 (`MapLibreSetup.kt:30` verified) |
| 12 | NIT | GPS code description | Closed | P1-08 |
| 13 | NIT | P0-05 placement, stale comments | Closed | P0-01, P0-05 |
| 14 | NIT | `isProfileable` instead of a manifest | Closed | P0-01 |
| 15 | NIT | Ownership gaps | Closed | Section 3, including WP-E2 and the hand-over table |
| 16 | NIT | Artwork fade | Closed | `crossfade(false)`, flagged V (minor) |
| 17 | NIT | "2 free slots" | Closed | P1-05, BACKEND_HANDOFF 1.3 |
| 18 | NIT | ADR-A271 attribution | Closed | ADR-A270 amendment, device rule |

---

## New findings

### 1. MEDIUM: embedded crowd validity is 60 minutes, not "about 120 s". A pass criterion and several stated expectations rest on the wrong number
- **Where**:
  - ROADMAP P1-03 (`:271` "embedded crowd for about 120 s", `:274`, `:282`, `:287` "about 2 minutes after the last fetch").
  - AUDIT_REPORT `:135`, `:276` ("120 s crowd validity"), `:543` (limitation: "skip the network only for about 2 minutes").
  - BACKEND_HANDOFF `:88` ("`quiet-nearby` freshness equals crowd validity (120 s today)").
  - Testing guide section 6, row P1-02 ("airplane mode, wait 3 min, reopen → map pins … show no crowd level").
- **Evidence**:
  - `CrowdCondition.valid_until` is `as_of + validity`, where `validity = timedelta(minutes=s.crowd_condition_validity_minutes)` (`backend/app/domains/crowds/engine.py:186, 257, 274`). The setting defaults to 60 (`backend/app/core/config.py:74`; `backend/.env.example:59` `ROVA_CROWD_CONDITION_VALIDITY_MINUTES=60`). For observed data it is the source reading's own `valid_until` (`engine.py:243`). Estimated data has `as_of = window_start + 15 min`, so a condition is valid for about 45 to 60 minutes after it is fetched.
  - The 120 s figure is `CROWD_MAX_AGE` (`backend/app/domains/crowds/router.py:47`). That is the **response envelope** of the crowd endpoints (`_fresh`, `:50-54`), not the `valid_until` of a condition.
- **Consequences**:
  - (a) The P1-02 manual check cannot pass as written. Three minutes after a fetch the condition is still valid, so the pins correctly keep their level, and the tester would record a false failure.
  - (b) The binding limit for the explore cache-first window is the 300 s envelope, not the crowd validity. The limitation in AUDIT `:543` and the expectation in P1-03 understate the effect.
  - (c) The backend handoff asks the backend owner to confirm a relationship that does not exist.
  - (d) P1-03 justifies deferring NET-17 with "its crowd expires after about 120 s". The other reason (details have no server freshness) still holds. Only the crowd reason is wrong.
- **Fix**:
  - Replace "about 120 s" with "`as_of` + 60 min by default (`crowd_condition_validity_minutes`); the 120 s figure is only the quiet-nearby envelope" in every place listed above.
  - In P1-03 expected improvement and AUDIT `:543`: "no `/explore` is sent while the copy is inside its 300 s envelope and every embedded crowd level is still valid (normally the envelope binds)".
  - BACKEND_HANDOFF `:88`: "`quiet-nearby` responses have a 120 s envelope (`router.py:47`); embedded crowd conditions carry their own `valid_until` (60 min by default, `engine.py:186`)".
  - Testing guide P1-02 row: test with an expired condition. Open a destination, switch to airplane mode, turn off automatic time and move the device clock forward 65 minutes, then reopen. Pass: pins and related cards show no level, and the "as of" text remains. Restore automatic time afterwards. Alternatively, rely on the `CrowdDisplayTest` and `DestinationViewModelTest` cases and drop the manual check.
  - Keep the `CachedReadsStreamTest` case as a synthetic input, but describe it as "crowd `valid_until` earlier than the envelope", not as typical server behaviour.

### 2. MEDIUM: under `RefreshPolicy.Always`, P1-04 ends the pull-to-refresh indicator before the network answers
- **Where**: ROADMAP P1-03 `stream` step 1 and step 3; P1-04.
- **Problem**:
  - `stream` always emits a decodable cached copy first (step 1). `Always` only stops step 2 from skipping the network.
  - P1-04 turns each `Success` into `Content` through today's update code, which sets `isRefreshing = false` on every success (`ExploreViewModel.kt:120-125`).
  - `PullToRefreshBox(isRefreshing = state.isRefreshing)` (`ExploreScreen.kt:102-103`) therefore stops spinning a few milliseconds after the pull, when the Room copy is emitted. The real network result then replaces the content with no indicator. Offline, the user sees the copy twice and no sign that the refresh failed.
  - The planned test "`refresh()` passes `Always`" does not catch this.
- **Fix**: pick the stream rule, which is simpler and also helps `retry()`. In `CachedReads.stream`, `RefreshPolicy.Always` skips step 1 and returns exactly one emission, `read(key, …)`. `read()` already serves the copy as served-offline on `Offline`, 5xx and 429 (`CachedReads.kt:136`), and the ViewModel's `failureState` keeps existing content on other failures. Update the tests:
  - `CachedReadsStreamTest`: "`Always` with a fresh copy → exactly 1 emission (network), 1 request"; "`Always` offline with a copy → 1 served-offline emission".
  - `ExploreViewModelTest`: "`refresh()` keeps `isRefreshing == true` until the network result, then false".
  - If the cached-first emission under `Always` is kept on purpose instead, P1-04 must set `isRefreshing = false` only in `onCompletion` of the collected flow, and the ViewModel test above still applies.

### 3. NIT: `DestinationRepository.cachedPhoto` must be `suspend`
- ROADMAP P1-03 declares `cachedPhoto(id: EntityId): Photo?` and implements it as `snapshots.find(id)?.primaryPhoto`. `DestinationSnapshots.find` is a `suspend fun` that reads Room through `cache.getDto` (`core/data/.../discovery/DestinationSnapshots.kt:29-33`).
- **Fix**: `suspend fun cachedPhoto(id: EntityId): Photo? = null` in the interface. The P1-05 caller already runs in a coroutine.

### 4. NIT: P1-04 says `retry()` passes `Always`, but `retry()` calls `load(…, refreshing = false)`
- `ExploreViewModel.kt:90-92`. With the rule `if (refreshing) Always else IfStale`, `retry()` would use `IfStale`.
- **Fix**: `private fun load(selection: AreaSelection, refreshing: Boolean, policy: RefreshPolicy = if (refreshing) RefreshPolicy.Always else RefreshPolicy.IfStale)`, with `retry()` passing `policy = RefreshPolicy.Always`. Alternatively, state that `retry()` uses `IfStale` and drop the sentence. After a failure there is no fresh copy, so both choices send a request.

### 5. NIT: BACKEND_HANDOFF 1.3 "still up to about 20 detail calls on a fresh install"
- P1-05 de-duplicates across pages, but each of the 3 `quiet-nearby` pages can return 10 alternatives (`MAX_ALTERNATIVES = 10`; backend default `limit=10`). The code bound is therefore 30 distinct lookups. "About 20" has no source.
- **Fix**: "up to 30 (3 pages × 10 alternatives, fewer when pages overlap); at most 3 in flight".

### 6. NIT: the stray `android/AUDIT_REPORT.md` breaks the whole-run rollback check
- AUDIT_REPORT `:5` discloses the stray file honestly: 6 bytes, content `1.11.0`. `diff-against-snapshot.ps1` reports `NEW-SINCE-SNAPSHOT android/AUDIT_REPORT.md` (re-run read-only for this review). ROADMAP 1.4 expects "no `NEW-SINCE-SNAPSHOT` android rows" after a full rollback, which will not hold while the file exists.
- **Fix**: add a row to ROADMAP section 7: "Delete the stray `android/AUDIT_REPORT.md` (created by this run): Approve". Until it is deleted, list it in 1.4 as the one expected exception.

### 7. NIT: stale code comments contradict the request-count method
- `RovaHttpClients.kt:23-24` says the logger "does not see DEMO traffic, which is answered before the network". `BaseOkHttpClient.kt:9` says the environment set is "the in-app demo backend in DEMO". No module contributes to `@EnvironmentInterceptors` any more: there is only the `@Multibinds` declaration (`core/network/.../env/EnvironmentInterceptors.kt:27-30`), and `:core:demo` has no interceptor. So the `RovaHttp` log does see demo traffic, and the BENCHMARKING method is valid.
- A reader who checks the code would doubt S7.
- **Fix**: one sentence in BENCHMARKING section 4: "The comments at `RovaHttpClients.kt:23-24` and `BaseOkHttpClient.kt:9` predate ADR-A415. DEMO uses the real demo backend, and the logger sees its traffic." Optionally add both comment fixes to WP-A (it already owns related build files; this adds two files to its list).

---

## Coverage of TASK.md Part 2 section 4

| Item | Where | Status |
|---|---|---|
| Architecture assessment | AUDIT B | Present |
| Verified and suspected bottlenecks | AUDIT C.1/C.2 | Present, labelled |
| Baseline measurements | AUDIT F, BASELINE.md | Present; missing runtime data listed in F.5 |
| P0 to P3 roadmap | ROADMAP 5 | Present |
| Proposed file modifications | ROADMAP 3 and each item | Present; every file has one owner |
| Dependencies | ROADMAP 4 | Present (two module edges; P1-15 and P2-08 gated) |
| Expected improvements | each item | Present as hypotheses; finding 1 corrects one |
| Memory and battery | each item | Present |
| Android compatibility | each item, testing guide 7 | Present |
| Regression risks | each item | Present (finding 2 adds one) |
| Rollback strategy | ROADMAP 1.4 | Present and workable (finding 6 exception) |
| Independent reviewer findings | AUDIT K | Present |

Approval flags: D, V, P, A and X are present on every item that needs them, including P1-03/P1-04 (A/P), P0-07 (V minor), P1-02 (P/V), P1-06 (P/V), P1-09 (X) and P1-14 (P). Scope: no edits to `backend/` or `contracts/` are planned. Shared docs are deferred to WP-J behind a concurrency check. The only `android/` change during the audit is the disclosed stray file (finding 6). Work packages that run at the same time own disjoint files. I checked the WP-A/WP-D split of `feature/explore` (`ExploreScreen.kt` vs `ExploreViewModel.kt`) and the WP-B/WP-D split of `feature/destination` (`DestinationVisuals.kt` vs `DestinationViewModel.kt`, `DestinationScreen.kt`, `MapDiscoveryScreen.kt`).

## Verified assumptions
- `DefaultSessionRepository.refresh` is `withContext(NonCancellable) { mutex.withLock { refreshLocked } }` (`:225-231`). `refreshLocked` returns the new token to a caller whose stale token was already replaced (`:236`), so a late API call during the background rotation sends no second `/auth/refresh`. `restore()` publishes through `compareAndSet(Restoring, …)` (`:108`), so a late `Rejected` cannot be overwritten by SignedIn. `401 refresh_token_reused` maps to `Expired(REVOKED)` (`:272-276`).
- `SessionModule.kt` builds the repository in a `@Provides` function that can take `@ApplicationScope CoroutineScope`. `:core:session` already uses `:core:common` (`AppConfig` import).
- `AuthInterceptor.kt:31` uses `runBlocking { tokenSource.accessToken() }` on the OkHttp thread, so the 2 s profile timeouts still bound the splash while the rotation holds `mutex`.
- `CachedReads.read`, `onFailure`, `servedOffline`, `cachedFreshness` and `isServableFromCache` behave as P1-03's `stream` assumes (`CachedReads.kt:55-197`). `invalidatePrefix` exists (`:125`).
- `observeDestination` emits the cached copy and then refreshes (`DiscoveryRepositories.kt:121-140`), so `.first()` returns a Room copy without network.
- `NetworkExploreRepository.explore` keys by `CacheKeys.areaScope` and strips device position (`:53-73`). The explore `transform` calls `snapshots.record`, which is `synchronized` (`DestinationSnapshots.kt:22-24`), so it is safe on the Default dispatcher.
- `AreaQuery.fromCoordinates` rounds to 3 decimals (`CommonMappers.kt:171-178`), so it is a valid memo key.
- `ExploreSectionDto` items are `DestinationSummaryDto` with `crowd: CrowdConditionDto?` carrying `valid_until` (`DiscoveryDtos.kt:23`, `CommonDtos.kt:149`), so `contentValidUntil` is computable from the DTO.
- `DataCleanup.onSignedOut` clears the database and the in-memory indexes. `onAccountDeleted` calls it (`DataCleanup.kt:42-64`). `syncPreferences` is at `AccountRepositories.kt:96-104`. The server orders explore by travel theme (`backend/app/domains/discovery/router.py:119-127`), and `hidden_gems` depends on Plus (`:86-87`).
- `DataTestHarness.kt:79` is the only direct `CachedReads(...)` construction, and it is in WP-C. The only `ExploreRepository`/`DestinationRepository` implementations are the network classes and the test fakes (`ExploreViewModelTest.kt:166`, `Fakes.kt:103,146`, `DestinationViewModelTest.kt:126`), so default interface bodies keep them compiling.
- QuietNearbyViewModel today emits 4 states on first open (content `:202-209`, page 1 `:211`, pages 2-3 `:212-223`). The re-sort is at `:253`. The detail lookup is unbounded `async` (`:240-249`).
- `RovaJson` has `explicitNulls = true` and `coerceInputValues = false`. Quiet Nearby uses `safeApiCall` with no cache (`CrowdRepositories.kt:90`), which supports the sentinel approach in BACKEND_HANDOFF 4.2.
- The P0-07 call sites match: `SignInScreen.kt:96-99` (`FillBounds`) and `SetupThemeScreen.kt:96-102` (`Crop`). The live thumbnail turns logo and attribution off (`MapLibreMapHost.kt:61-62, 126-127`).
- The request logger is DEBUG only (`RovaHttpClients.kt:52-53`), which matches "demoPerf: use the backend log".
- The snapshot manifest has 155 android rows. `diff-against-snapshot.ps1` reports `UNCHANGED 155` and only the disclosed stray file as new.

## Unverified or wrong assumptions
- **Wrong**: "embedded crowd validity about 120 s" (finding 1). It is 60 minutes by default (`engine.py:186`, `config.py:74`). The 120 s is the quiet-nearby envelope (`crowds/router.py:47`).
- **Wrong (design consequence)**: that each `Success` from `stream` can be handled the same way under `Always` (finding 2).
- **Unverified**: the `org.maplibre.gl:android-sdk-opengl` coordinates for 13.8.x. They are not in the local Gradle cache. P1-15 already makes this measurement-first.
- **Unverified**: that `MapSnapshotter.Options` has `withLogo` in 13.8.0. P1-07 makes the `javap` check its first step and provides a fallback.
- **Unverified**: that `lintVitalDemoPerf` has no fatal issue beyond `backup_rules.xml`. P0-02's validation settles it on the first perf build.

---

# Reviewer 2: Claude Sonnet 5.6

Source: `.agents/tasks/android-perf-audit/review/reviewer-sonnet.md`

# Independent architecture review: ROVA Android performance audit and plan (Sonnet), round 2

Scope: `docs/android/performance/` (AUDIT_REPORT, ROADMAP, BACKEND_HANDOFF, testing guide, BENCHMARKING), checked against the working tree, `baseline/BASELINE.md` and `TASK.md`. No build or test suite was run. I did not read the other review files.

**Verdict: CHANGES_REQUESTED** (0 HIGH, 1 MEDIUM, 3 NIT). All ten findings from round 1 are closed. The MEDIUM finding is in the Explore consumer of the revised cache-first stream.

## Round 1 findings

| # | Severity | Finding | Status | What I checked |
|---|---|---|---|---|
| 1 | HIGH | Rollback patch deleted the source and overwrote the snapshot | Closed | ROADMAP 1.4 now uses byte copies under `rollback/<item>/`, checks `sha256_after` before restoring, and never writes to `snapshot/`. |
| 2 | HIGH | 3 s start-gate timeout could not bound a non-cancellable refresh | Closed | P1-14 bounds only the wait (`refreshScope.async` plus `await`). `refresh()` still rotates under `NonCancellable` and applies a late rejection itself. `watchSessionExpiry` takes the routed state. H-7 is corrected. |
| 3 | HIGH | Cache-first details hid crowd levels for minutes | Closed | `observeDestination` is unchanged, and `stream` uses the earlier of the envelope and crowd validity. Explore renders no crowd level (no crowd reference in `feature/explore/src/main`). |
| 4 | MEDIUM | Memo and single-flight had no clearing or ownership rules | Closed | Single-flight is removed. The memo has a generation check, sign-out clearing and theme invalidation. |
| 5 | MEDIUM | 6 MiB decodes outside `RovaArtwork` | Closed | Setup theme and sign-in are in P0-07. `PostArtwork` is P2-15 and listed as a limitation. Smaller images remain, see finding 2. |
| 6 | MEDIUM | `MapSnapshotter` thread and overlay | Closed | P1-07 constructs and starts on Main, writes on IO, and specifies overlay and error handling. |
| 7 | MEDIUM | Quiet Nearby held page 1 back | Closed | P1-05 publishes page 1 first. |
| 8 | NIT | NET-17 request count | Closed | Now 2 in AUDIT C.2 and BENCHMARKING S13. |
| 9 | NIT | `JsonElement?` cannot detect absent | Closed | Handoff now uses a non-null `JsonElement` with a sentinel. |
| 10 | NIT | GPS could start while paused | Closed | P1-08 adds the `resumed` guard. |

## Findings

### 1. MEDIUM: the two-emission stream breaks pull-to-refresh on Explore

Where: ROADMAP P1-03 (`CachedReads.stream`, steps 1 and 3) and P1-04.

Evidence:
- Step 1 emits the cached copy whatever the `RefreshPolicy` is, so a pull-to-refresh (`Always`) gets the cached `Success` first.
- P1-04 says each `Success` becomes `UiState.Content` through the existing path. That path sets `isRefreshing = false` (`ExploreViewModel.kt:120-126`). The spinner therefore disappears as soon as the cache is read, while the network request is still running.
- Step 3 emits nothing for a non-servable failure after a cached emission. A pull-to-refresh that fails this way ends silently. Today `failureState` shows the error (`ExploreViewModel.kt:186-193`).
- P1-04 says `isRefreshing` "stays tied to pull-to-refresh only" but never says when it clears. Its three tests do not assert it.
- The step 3 branch "`isServableFromCache()` → emit the copy again" cannot run: `read()` already returns `Success` with served-offline freshness for those errors (`CachedReads.kt`, `onFailure`).
- `retry()` calls `load(refreshing = false)` today, so passing `Always` from `retry()` needs a policy argument separate from `refreshing`.

Fix: state these rules.
1. `stream` performs step 1 only when `refresh == IfStale`. With `Always` it goes straight to `read()`, which still returns the served-offline copy when the network is down, and it emits any `Failure`. Quiet Nearby's `.last()` then always receives one emission.
2. In `ExploreViewModel`, on a pull-to-refresh non-offline failure, choose one behaviour and write it down: keep the content and show a local error (preferred, TASK.md §17), or today's error state.
3. `load(selection, refreshing, policy)`; `retry()` passes `Always` with `refreshing = false`.
4. Tests: `isRefreshing` stays true until the network result arrives; it is false after a failed refresh.
5. Delete the unreachable servable-failure branch from step 3.

### 2. NIT: some synchronous decodes are neither planned nor listed as limitations

`RewardCatalogue.kt:158` calls `painterResource` for four 693 x 553 reward JPEGs (about 1.5 MB decoded each). `SetupChrome.kt:141` does the same for `coast.png` (898 x 348) and `name_tag.png` (705 x 396), about 1.1 to 1.2 MB each. AUDIT "Remaining limitations" lists only the `PostLandscape` cases, while TASK.md Part 2 section 6 asks for no main-thread image decoding.

Fix: route the reward and setup-chrome images through `RovaArtwork` in P0-07 or P2-02 (and add the files to WP-B), or list them in the limitations.

### 3. NIT: two ambiguities in the Offline Maps snapshot plan (P1-07)

- "drop the per-item `packages.take(2)` allocation" can be read as hoisting the list or as removing the cap. Removing it would compose a live `RovaMap` for every package without a snapshot (`OfflineMapsScreens.kt`, `preview = pkg in packages.take(2)`).
- The file key uses `styleVersion`, which does not exist in `core/` main sources. The installed package's `version` does (`MapContracts.kt:92`, `Maps.kt:120`). Without it, an updated package can keep its old thumbnail.

Fix: "keep the two-preview cap; compute `take(2)` once outside `items`", and key the file as `{regionId}-{packageVersion}-{theme}`, deleting older files for that region on write.

### 4. NIT: BENCHMARKING S21 uses a trim level that `am` does not accept

S21 runs `am send-trim-memory <pkg> UI_HIDDEN`. The shell option is `HIDDEN` (AOSP `ActivityManagerShellCommand`; not run here, no device). Fix: replace `UI_HIDDEN` with `HIDDEN` in the command.

## Challenge areas with no new finding
- Navigation and dependencies: unchanged from round 1 and still supported. No new runtime library in P0 or P1.
- Memory: the Creator cache cap and trim (P0-08) evict from the `LruCache` without recycling bitmaps that may still be drawn.
- Android 10/11: the API 29 `WEBP` branch in P1-07 is specified; minSdk is unchanged.
- Complexity: dropping single-flight and the `:core:data` to `:core:entitlements` edge removed the weakest parts of the earlier design.

## Verified assumptions
- `DefaultSessionRepository.refresh` rotates under `NonCancellable`, and `refreshLocked` returns the new token to a stale-token caller without a second request.
- MapLibre is initialized from `RovaApplication` and `MapLibreMapHost` only, and `MapLibreSetup.ensureInitialized` requires the main looper. Lazy init (P1-13) leaves no map path uncovered.
- Demo sign-in is gated on `config.isDemo`, not on the debug build, so `demoPerf` can sign in.
- `demoPerf` receives the generated demo network security config, which is attached by flavour.
- Offline glyph assets are added by the `:core:maps` `debug` source-set entry, so P0-01 is right to add them for `perf`.
- Quiet Nearby responses are not cached, and its crowd badges suppress expired levels.

## Unverified or wrong assumptions
- Wrong: a two-emission flow can feed the existing Explore success path unchanged (finding 1).
- Unverified: `MapSnapshotter` overlay options in 13.8.0; P1-07 requires `javap` confirmation first.
- Unverified: every runtime improvement, R8 behaviour and the `demoPerf` build. The documents say so.
