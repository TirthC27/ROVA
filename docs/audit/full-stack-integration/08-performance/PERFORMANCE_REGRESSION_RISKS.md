# Performance regression risks (Agent H)

Snapshot `21b66d1`. What could make ROVA slower, chattier or more expensive during Workflows 2 (seeding), 3 (integration) and 4 (validation), and which existing decisions must be protected. "Measured" refers to the Agent H harness (sandbox, fake provider); everything else is static.

## 1. Decisions to protect

These held in every measured case. Changes that touch them need a regression test from section 3.

| Decision | Why it matters | Where |
|---|---|---|
| Crowd reads default to `fetch=cache`; `fetch=demand` only for one explicitly opened destination | Keeps lists, maps, search and prefetch free of paid calls (TEST-4009: 0 calls in 15 reads) | `crowds/router.py:145-169`, `engine.conditions_for` |
| PostgreSQL credit ledger with hard daily/monthly caps, reserved before each call | No overspend under concurrency (TEST-4003; repository test `test_budget_cannot_be_bypassed_concurrently`) | `besttime/credits.py` |
| Shared venue cache, single flight, hourly Quiet Nearby marker, 12-credit cap | One call per venue for any number of users (TEST-4007, TEST-4010); refreshes free within the hour (TEST-4001) | `besttime/service.py` |
| Batched list queries | SQL statement count independent of list size (TEST-4000: identical at 20 and 200 destinations) | `discovery/service.py:190-221` |
| Tab state retention and cancellation of obsolete loads on Android | Tab switches send no requests; area or query changes cancel the previous load | `RovaAppShell.kt:240-245`; `loadJob?.cancel()`, `collectLatest` |
| Stored copies shown offline are always labelled stale; crowd items keep their own `valid_until` | Prevents expired data from looking current | `CachedReads.kt:149-152`; `Crowd.kt:121-139` |
| No extra infrastructure | Measured per-request cost is small (sandbox p95 under 8 ms at 50,000 destinations, TEST-4012); the PostgreSQL job queue and ledger already cover deduplication | `docs/backend/INFRASTRUCTURE_COST_POLICY.md` |

## 2. Risks

| # | Risk | Trigger (workflow) | Likely effect | Evidence | Mitigation to require |
|---|---|---|---|---|---|
| R1 | Photos arrive (FINDING-3000 resolved) and image bytes become the main network cost | WF2 seeding / enrichment | Larger downloads per card; the destination hero loads originals (FINDING-527); Quiet Nearby keeps fetching details for credited photos until FINDING-2500 is fixed | Commons thumbnails are requested at 1280 px width (`discovery/ingestion.py:216`); sizes not measurable here (TEST-4015) | Measure IMG-1 on device; bounded-width renditions; fix FINDING-2500 |
| R2 | Explore starts rendering its sections (FINDING-510 resolved) | WF3 | 20-40 cards with images on the home tab; scroll jank and image bursts if unbounded | The data is already downloaded (19.6 KB at 200 destinations, TEST-4000) | Prefetch policy in PREFETCH_AUDIT.md §3; keep embedded crowd cache-only |
| R3 | A change sends `fetch=demand` from a list, a `LaunchedEffect`, or for several ids | WF3 | Paid calls on scroll or recomposition; the server rejects several ids (422) but would accept repeated single-id calls | `router.py:162-168`; FINDING-524 | Regression tests T-PAID-1 to T-PAID-3 |
| R4 | BestTime is enabled for launch with the validation allowance | WF3/WF4 | Live crowd stops for everyone after about 16 first-time lookups per day | TEST-4003; FINDING-4001 | Approved limits before enabling |
| R5 | The proactive live plan is enabled | operations | Up to 8 live calls per hot venue per day (static); hotness inflatable by one client | FINDING-4002 | Distinct-user hotness first |
| R6 | Quiet Nearby keeps rendering only after the demand response, or the enrichment cap grows | WF3 | Slower first open; worst case beyond the 30 s client read timeout | TEST-4006 (8 sequential calls); FINDING-4000 | Render cache-mode first |
| R7 | Android adopts server freshness for request reuse (FINDING-522 fix) and reuses a whole response until `stale_after` without checking item `valid_until` | WF3 | Expired crowd levels shown for up to 240 s (300 s response age vs a 60 s item, measured in TEST-4008) | DATA_FRESHNESS_AUDIT.md §2 | Keep `displayState(now)` on every item; test FRESH-2 |
| R8 | Several API processes | deployment | Per-user and per-IP BestTime trigger limits multiply by the process count (memory counters) | `core/ratelimit.py:67-72` | Configure the existing optional Redis store or divide the limits |
| R9 | Pagination fixed (FINDING-1000, FINDING-1012) | WF3 | More pages requested by scrolling; bounded by user action | — | Keep scroll-triggered loading; no eager page loops |
| R10 | Catalogue grows dense in launch areas (WF2) | WF2 | Explore and Quiet Nearby still consider only the nearest 200 (FINDING-1506); request cost stays flat (TEST-4000), Quiet Nearby ranking time grew from 9 to 18 ms in the sandbox between 20 and 200 candidates | TEST-4000 | Correctness fix per FINDING-1506; re-run TEST-4000 at catalogue density |
| R11 | `destinationImage()` lists the `nearby` asset folder on the main thread the first time each photo is composed (`core/ui/DestinationImage.kt:10-18`, also `QuietNearbyScreen.kt:579-586`) | any | Possible frame drops on first scroll in builds that bundle assets; cost unknown | static only (hypothesis) | Device check IMG-3; cache the asset list once |
| R12 | No baseline profile or macrobenchmark exists (`androidx.profileinstaller` is a dependency, `app/build.gradle.kts:228`, but no `baseline-prof.txt` and no benchmark module) | WF4 | Startup and jank regressions cannot be caught automatically; the Android performance work referred to in the brief is not in the snapshot (`00-preflight/KNOWN_LIMITATIONS.md`) | repository search | Add a macrobenchmark module or a scripted device run (DEVICE_TEST_REQUIREMENTS.md) |
| R13 | The splash gate waits for session restore and up to two 2-second profile timeouts | WF3 | Up to about 4 s of splash on a slow network before a token refresh is counted (static bound from `AppShellViewModel.kt:96-98,122`) | static | Measure START-1 |
| R14 | Quiet Nearby asks the server for 10 alternatives (default `limit`) and shows 3 | — | Small extra ranking and serialization work per request | `QuietNearbyViewModel.kt:400,431-433`; `router.py:440` | Optional: send `limit=3` |

## 3. Regression tests to add (backend tests use the existing fake provider)

| ID | Test |
|---|---|
| T-PAID-1 | With the provider enabled, every endpoint the app calls without `fetch=demand` makes 0 provider calls (TEST-4009 procedure; extend the repository test `test_default_and_viewport_reads_never_call_provider` to all of them) |
| T-PAID-2 | Android unit test: no repository call with `CrowdFetch.DEMAND` is reachable from list, carousel or prefetch code paths |
| T-PAID-3 | N simultaneous demands for one venue make 1 forecast and 1 live call (exists, keep) |
| T-PAID-4 | Quiet Nearby demand repeated within the local hour makes 0 calls (exists: `test_quiet_nearby_hourly_cap_per_origin`) |
| T-PERF-1 | SQL statement count per endpoint does not grow with list size (TEST-4000 procedure at 20 and 200 destinations) |
| T-PERF-2 | `tests/test_perf.py -m perf` in CI on a schedule (sandbox figures only) |
| T-UI-1 | Quiet Nearby publishes content before a delayed demand response (FINDING-4000) |
| FRESH-2 | A response reused until `stale_after` never shows an item past its `valid_until` |
