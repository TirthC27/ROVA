# Investigation E — Performance, caching and paid-provider reconciliation

Scope: the Android performance batch on main 63bcb0e and the backend PR stack #11 → #13 → #14 → #15, evaluated against both integration baselines from Addendum 1:
- **Baseline A (current):** Android main 63bcb0e + backend main (contract 0.11.0; backend byte-identical to 21b66d1).
- **Baseline B (intended):** Android main + backend/perf-batch3 @68cbe70 (contract 0.14.0).

I verified every conclusion against current code, and backend behaviour by running tests in my own detached worktrees. Baseline conclusions were not carried forward. Under Addendum 1, the "local backend stash" is the b9abaf9 backend. No conclusion here relies on it, and none would change if it were used: b9abaf9 does not touch BestTime, rate limiting, the database pool or the HTTP layer. Every entry therefore has `stash_dependent: false`.

## Counts
22 baseline findings are in scope (performance, caching, Redis, rate limits, paid providers). The JSON field `proposed_classification` holds the Baseline A value; `baseline_B_classification` holds the Baseline B value.

| Classification | Baseline A | Baseline B |
|---|---|---|
| STILL VALID | 18 | 11 |
| PARTIALLY RESOLVED | 4 | 6 |
| ALREADY RESOLVED | 0 | 3 |
| REQUIRES COMBINED IMPLEMENTATION | 0 | 2 |

There is 1 new candidate, NEW-E-001 (P3).

## Conclusions

### Paid provider (BestTime)
- **DEF-02 / FINDING-1010 (anonymous paid demand).** On main, an anonymous `fetch=demand` reached the fake provider (probe p19: `['forecast_new']`). On #15 the same request made 0 provider calls. The demand paths are gated on `p is not None` (router.py:202, 247, 563; commit d91f453, PR #11). Resolved in B, still open in A. Signed-out users now get cached data only, which is a product-visible change.
- **DEF-01 (never repeat an unrecorded paid call).** Commits ded4dd3 and 547164a (PR #11) hold a venue until its call is reconciled. 05a7f3f and 7a03944 (#13) and ced6634 (#14) add the race fix, hourly reporting and an operator view. `tests/besttime/test_ledger_recovery.py` passed on #11, #13, #14 and #15. There was no baseline finding for this; it is new hardening.
- **#13 PostgreSQL-shared trigger counts.** `_abuse_ok` now counts in PostgreSQL through `ratelimit.enforce_persistent` (service.py:706-727, commit cd9341c), so limits hold across processes and restarts. It still counts **one trigger per billable call** (call sites 777, 994, 1062). The default per-account limit dropped from 30 to 12 per day (d91f453). One cold Quiet Nearby demand can make up to 8 billable calls (measured in H06), so one Quiet Nearby open can use 8 of a user's 12 daily triggers. This tightens FINDING-4001 rather than resolving it. The figure is derived statically: the harness fixture sets the limit to 30, so the default of 12 was not exercised.
- **#13 held paid calls / #14 shared circuit breaker and in-flight cap.** `test_connection_hold`, `test_shared_circuit`, `test_global_in_flight` and `test_week_hours` passed on #15. Default `besttime_global_max_in_flight` is 8 (config.py:133). The H05 circuit-breaker probe made 4 `forecast_new` calls before opening on #15, against 5 on main (threshold 5). This is consistent with the shared breaker counting across requests; I did not investigate further.
- **Budget defaults (FINDING-4001), hot counter (FINDING-4002) and timeout docs (FINDING-4003)** are unchanged in both baselines. The H03a, H03b and H04 results on main and #15 are identical.
- **Quiet Nearby latency (FINDING-4000).** B adds an 18 s response deadline (config.py:171; router.py:449-460, 543-578). Late provider work keeps running and is recorded. Enrichment is still sequential: H06 recorded 8 sequential calls, taking 3,512 ms on main and 3,550 ms on #15, with a 0.4 s fake provider. Android main still waits for the demand response before showing first content (QuietNearbyViewModel.kt:242, 267, 294). Classification: partially resolved in B, still valid in A.
- **No current crowd reading by default (FINDING-1002).** `besttime_enabled=False` on both heads. This needs a product and budget decision.

### Rate limits and Redis
- **X-Forwarded-For spoofing (FINDING-1011)** is fixed in PR #11 (Dockerfile:22-23; `test_forwarded_headers.py` passed). Deployment must set `FORWARDED_ALLOW_IPS` to the proxy range.
- **Shared per-IP limits (FINDING-4503)** still apply in both baselines. Probe i11 on both heads returned 429 for a valid user's refresh after 60 invalid refreshes from the same IP.
- **Redis:** both heads keep optional `ROVA_REDIS_URL` (config.py:34 main, :52 #15) for the general rate-limit store, with an in-process fallback. #13 moves only the paid-trigger counters to PostgreSQL. Redis was not exercised here: no Redis is configured, and the tests use the memory store.

### Database pool and errors (#13)
- #13 adds `db_idle_in_transaction_timeout_ms` (default 90,000; config.py:43) and pool and connection-release changes (db.py:109-139). `test_connection_lifecycle.py` and `test_db_outage.py` passed on #13, #14 and #15.
- **FINDING-4511.** With the database unreachable, main returned 500 `internal_error` with no X-Request-ID, X-ROVA-Mode or Retry-After, and the log mentioned the database host and port 3 times. #15 returned 503 `database_unavailable` with Retry-After 5 and both headers, and the log mentioned the host and port 0 times. The mapping comes from 335dd70 (PR #11).

### Search, Quiet Nearby CPU, gzip and ETag (#14, #15)
- **Search pagination (FINDING-1012)** is still broken on #15. Probe p11 returned 5 rows with 4 unique, and the nearest match was never returned, the same as main. The prefix-only, GIN and KNN changes alter candidate selection but not paging.
- **SQL statement counts (H01, synthetic fixture).** #15 issues fewer statements than main on most read endpoints. Examples: anonymous `GET /explore` 13 → 8, signed-in Plus explore 18 → 12, `GET /destinations/{id}` 17 → 10. These are statement counts from one synthetic run, not latency figures.
- **Quiet Nearby candidates (FINDING-1506).** The window is still the 200 nearest (quiet.py:34 `CANDIDATE_LIMIT = 200`).
- **gzip and ETag/304 (#15, httpcache.py).** JSON bodies of 1 KB or more are gzipped at level 1. A weak ETag and 304 are applied only to routes that set Cache-Control: destination detail (max-age ≤ 300 s, capped by the earliest crowd `valid_until`), boundary, and the geofence cells route. OkHttp decodes gzip transparently, so this is compatible with Android. Android has no OkHttp cache and sends no If-None-Match on API calls, so in Baseline B the 304 path saves Android nothing. This is an integration note, not a defect. I did not decode gzip responses with the Android DTO harness (that is investigation C's scope).
- **Quiet Nearby `primary_photo` (FINDING-2500, FINDING-523).** The field exists from #14 (schemas.py:207-211) and `test_quiet_nearby_photos.py` passed. Android main's `QuietAlternativeDto` reads only `primary_photo_url` (CrowdDtos.kt:148), so the per-alternative detail fan-out remains. Removing it requires a combined Android and backend change.

### Android performance batch on main (static only; no Android SDK)
These files are present: `DeviceAreaMemo.kt` (in-memory explore memo, 4 entries, cleared on sign-out), `CachedReads.stream` (cache-first with server-given validity), `CachedReadsStreamTest.kt` (12 `@Test` methods), `DebugStrictMode.kt` (debug-only StrictMode, logging penalty), `OwnerMediaModule.kt` (clears Coil's memory cache on session end), `WaveNavigationBar.kt`, and the `demoPerf` variant (app/build.gradle.kts:201-219, demo flavour only, no `livePerf`). Effects on baseline findings:
- **FINDING-522:** partially resolved. Explore and Quiet Nearby reuse one valid result. Concurrent requests are still not de-duplicated, and other lists still go to the network first.
- **FINDING-514:** partially resolved. Expiry timers now run on screen. There is no resume-driven revalidation, and `displayState` still treats a usable condition with a null `valid_until` as current (Crowd.kt:131-135), while `currentLevelAt` does not.
- **FINDING-524:** partially resolved. Automatic reloads use the cache, but retry, pull-to-refresh and every crowd-sheet open still send `fetch=demand`.
- **FINDING-527:** partially resolved. The hero loads the original photo only when both the slot and the photo are wider than 1,280 px.
- **Still valid:** 515, 535, 536 (Hidden Gems is UNDER DEVELOPMENT — INTENTIONALLY DEFERRED) and 4512.

The owner reports that all six Android performance batches are present, that minSdk 33 applies across 39 modules, and that the Android build and 1,001 unit tests pass (excluding `:app`). These remain external evidence; I reproduced none of them. Android unit tests would not prove integration in any case.

## Method
- I created my own detached worktrees: `diffaudit-e-main` (63bcb0e), `-pr11` (0159176), `-pr13` (2d9e6a3), `-pr14` (a3d7320) and `-pr15` (68cbe70). The read-only checkouts were not touched. `uv.lock` is identical on all five refs (sha256 prefix 64b5d248ec97fb2d), so one locked virtualenv (Python 3.12.13) served all of them.
- PostgreSQL 16.10 with PostGIS 3.4 came from conda-forge via micromamba, with its data directory under `scratch/E`. It listened on 127.0.0.1:55445 and a Unix socket. I used one disposable database per ref (`rova_e_<ref>`), populated only with the repositories' synthetic test fixtures, and dropped everything at the end.
- **Network isolation for paid providers.** Every test command ran inside `unshare -rn`, a private network namespace with only loopback brought up. Inside it, a small TCP forwarder exposed the database socket on 127.0.0.1:55445. An external connection attempt from inside the namespace failed (curl rc 7), and DNS did not resolve. In addition, `env -i` rebuilt the environment with BestTime disabled, keys empty, the base URL set to 127.0.0.1:9 and proxies pointed at 127.0.0.1:9. Tests use the repositories' fake BestTime clients and MockTransport. Nothing that ran could reach a paid provider.
- I re-ran the baseline harnesses unmodified (B probes p09/p10/p11/p19/p20, I probes i09/i11/i12 plus `nodb_probes.py`, and H `test_agenth_perf.py`), copying them only into my own worktrees, on main and #15.
- All timings are from this Kiro cloud sandbox with a fake provider and synthetic data. They show structure (call order and call counts), not production latency.

## Blocked or not done
- **Android build, unit tests and device performance (Nothing Phone 3a):** BLOCKED. There is no Android SDK (`ANDROID_HOME` and `ANDROID_SDK_ROOT` are unset, and `sdkmanager`, `adb` and `kotlinc` are absent). Every Android conclusion is static.
- **Real BestTime latency and budget behaviour:** not measured, by rule (no paid calls).
- **The commit-reported multi-worker benchmark (p99 24.5 s at a 2,000 ms provider delay):** not reproduced.
- **Redis-backed rate limiting:** not exercised.
- **Behaviour at the per-user trigger default of 12:** not exercised by the harness. The figure is static.
- **FINDING-1506 runtime fixture (TEST-1513):** not re-run. The conclusion is static.
- **Android DTO decoding of gzip and 0.14.0 responses:** left to investigation C.
