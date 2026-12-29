# ROVA backend architecture audit (2026-12-29)

Scope: backend (`backend/`), contract (`contracts/`), deployment templates (`deploy/`), CI (`.github/`), and the
Android integration (`android/`) where it affects perceived performance. Commit audited: `21b66d1` (main).

**Addendum (2026-12-29, after review).** The audit read `main`. Open PR #11 (`fix/sprint4-5-validation-defects`, not
merged) already fixes DEF-01, DEF-02, DEF-03, DEF-10 and adds statement and command timeouts (part of F-10). The P0
implementation batch builds on PR #11; its results are in `docs/backend/performance/P0_BATCH_2026-12-29.md`. Android
findings (C.1) are handed to Kiro Local and are out of the backend lane's scope.

This is an audit only. No production code, configuration, infrastructure or dependency was changed. No load test,
provider call or billable operation was run. The only file added is this report.

## Evidence labels

| Label | Meaning |
|---|---|
| **Verified** | Read directly in code or configuration at the cited line, or a measurement already recorded in the repository |
| **Inferred** | Follows from reading the code, but behaviour at runtime was not observed in this audit |
| **Measure** | A risk that needs a measurement before acting |
| **Missing** | Information that does not exist in the repository |
| **Proposed** | A recommendation |

Measurements quoted below come from the repository's own benchmark records (sandbox: 8 logical CPUs, Xeon 8488C,
30 GiB, PostgreSQL on the same host). They are sandbox figures, not production figures. This audit did not re-run
them: no PostgreSQL runtime or catalogue restore exists in this session, and installing one needs approval.

---

## A. Executive summary

**Overall health: good foundations, not yet operated.** The backend is a well-structured FastAPI modular monolith on
PostgreSQL 16 + PostGIS 3.4 with a durable Postgres job queue. Privacy controls, idempotency, credit accounting and
test coverage (540 backend tests against real PostGIS) are above what is typical at this stage. There is **no
production deployment**: no host, no TLS proxy, no backups, no monitoring (B-07, B-32). Every performance number in
the repository is a sandbox number.

**Retain and optimize the existing architecture. Do not redesign it.** Nothing in the evidence justifies
microservices, a new database, a message broker or Kubernetes. The current single-node design (API + PostgreSQL +
worker on one 2 vCPU / 16 GiB VM) is the right shape for launch and can serve roughly 10,000 daily active users
after the P1 optimizations below (estimate, section G).

**Most significant performance bottlenecks**

1. **The bottom-navigation lag is most likely a client-side and build issue, not a backend issue.** The demo APK can
   only be built as a debug build (`android/app/build.gradle.kts`, `androidComponents.beforeVariants`), so every
   owner test on the Nothing Phone (3a) runs a debuggable, non-minified Compose app without a baseline profile. Tab
   switches also use the navigation library's default cross-fade, and tab roots decode 1.5–3 MB PNG artwork
   (6.3 MB bitmaps) on the main thread. None of this involves the network. (Inferred; needs a Perfetto trace.)
2. **Screens wait for the network even when a cached copy exists.** `CachedReads.read()` is network-first and only
   falls back to the cache on failure (`core/data/.../cache/CachedReads.kt:55`). The Quiet Nearby tab then runs a
   sequential waterfall: location fix, `/explore`, `/quiet-nearby`, then one `/destinations/{id}` call per
   alternative to find a credited photo, then two more Quiet Nearby pages with their own detail calls.
3. **API CPU, not the database, limits throughput.** One uvicorn worker saturates one CPU at 89–100 req/s on the
   cached crowd mix while PostgreSQL uses 37–72 % (verified, `BENCHMARK_RESULTS.md`). With one worker the P95 targets
   are met only at 1 client (at 10 clients: cached state 184–201 ms, Quiet Nearby 294–308 ms). At 10 clients they were
   met only with four workers, and at 50 and 100 clients with no worker count. The Dockerfile starts one worker.
4. **The paid (empty-cache) Quiet Nearby path holds database connections while waiting.** Cross-process
   single-flight followers poll PostgreSQL every 0.2 s inside an open transaction for up to 25 s
   (`besttime/service.py:322-358`). The benchmark recorded up to 20 connections idle in transaction at 100 clients,
   which is the whole per-worker pool.

**Most significant scalability risks**: per-process rate limits and circuit breaker (looser with every added worker),
no database statement or idle-transaction timeouts (DEF-13), no request-level load balancing across workers, and a
crowd-data supply that depends on a 200-credit/month provider budget (DEF-06: 0 verified alternatives under
synthetic load).

**Most significant cost inefficiencies**: none in infrastructure today, because nothing is provisioned ($0/month,
verified in the cost policy § 8). The largest future cost is **BestTime, not hosting**: about $104–127/month at
100 MAU against about $56–70/month for the whole host (repository projections). Uncompressed JSON responses and
missing HTTP caching headers will cost egress and CPU once traffic exists.

**Most significant security and reliability risks**

* DEF-01 (open, P1 in the project's own register): repeated paid calls when the ledger completion write fails.
* DEF-03: `--forwarded-allow-ips=*` lets any client choose the IP its rate limits count against.
* DEF-02: anonymous callers can trigger billable `fetch=demand` requests and use up the shared daily budget.
* No backups, restore drill or monitoring exist for production because production does not exist yet.

**Missing product capability**: the "I am going there" visit intention does not exist in the backend, the contract
or the Android app (searched: no route, model or screen). Quiet Nearby ranking is deterministic, so every user near
the same origin receives the same top alternative. That is the crowd-shifting feedback loop the product is meant to
avoid.

---

## B. Current architecture

### B.1 Technology stack (verified)

| Layer | Technology | Source |
|---|---|---|
| Language / runtime | Python 3.12, uvicorn 0.58 (uvloop, httptools) | `backend/pyproject.toml`, `Dockerfile` |
| Framework | FastAPI 0.168, Pydantic 2.14 | `pyproject.toml` |
| API | REST/JSON, `/api/v1`, OpenAPI 3.1 contract 0.11.0, 113 operations, SHA-256 pinned by Android | `app/main.py:32-33`, `contracts/` |
| Database | PostgreSQL 16 + PostGIS 3.4 (`postgis/postgis:16-3.4`), pg_trgm | `docker-compose.yml`, migrations |
| ORM / driver | SQLAlchemy 2.1 async + asyncpg 0.32, GeoAlchemy2, Alembic (13 migrations) | `app/core/db.py` |
| Connection pool | SQLAlchemy pool per process: 10 + 10 overflow, `pool_pre_ping=True` | `app/core/db.py:43-55`, `config.py:32-33` |
| Cache | No response cache. In-process caches: geofence cell payloads (bounded bytes), Google JWKS. Provider data cached in PostgreSQL tables (`besttime_*`, `crowd_conditions`) | `discovery/geofences.py:153-172` |
| Redis | Optional, only for rate limiting (`ROVA_REDIS_URL`); not used otherwise | `app/core/ratelimit.py` |
| Background jobs | Durable Postgres queue (`jobs`), `FOR UPDATE SKIP LOCKED`, exponential backoff, dead state, dedupe keys; one worker loop | `app/core/jobs.py`, `app/workers/` |
| Scheduled jobs | 10 periodic kinds (crowd aggregate/alerts every 5 min, purge hourly, train daily, billing 6 h, …) | `app/workers/scheduler.py:13-24` |
| Batch ingestion | OSM venue pipeline (pyosmium), `scripts/venue_refresh.sh`, systemd timer or temporary EC2 (templates only) | `deploy/venue-refresh/`, `deploy/aws/` |
| Auth | Google ID token → ROVA HS256 access JWT (15 min) + rotating opaque refresh tokens (60 days) with reuse detection; per-request session-revocation check in DB | `core/security.py`, `core/deps.py` |
| External APIs | BestTime (crowd, budget-ledgered), Google Sign-In JWKS, Google Play Developer API, Pub/Sub RTDN, FCM HTTP v1 (most not configured: B-01–B-04) | `config.py` |
| Object storage | Local disk; S3/R2 SigV4 presigning implemented; R2 preferred, not provisioned | `core/storage.py` |
| Container | `python:3.12-slim`, non-root, single uvicorn process | `backend/Dockerfile` |
| Hosting | **None.** Kiro sandbox only. Plan A (AWS credits) and Plan B (minimum cost) documented | `INFRASTRUCTURE_COST_POLICY.md` § 1–3 |
| CI | GitHub Actions: ruff, contract drift, migration round trip, pytest on PostGIS, pip-audit; image tz check. No Android CI, no CD | `.github/workflows/` |
| Observability | JSON access log per request (path, status, duration; no query string), `/healthz`, `/readyz`, admin diagnostics. No metrics, tracing or alerting | `core/middleware.py` |
| Android client | Kotlin, Compose, Navigation-Compose 2.10.2, Hilt, Retrofit 3 / OkHttp 5, Room cache, DataStore, MapLibre 13.8, Coil 3 | `android/gradle/libs.versions.toml` |

### B.2 Component inventory

The FastAPI app registers 15 routers (`app/main.py:80-97`): demo auth, auth, users, discovery, local awareness,
crowds, maps, engagement (wishlist, footprints), media, notifications, support, billing, creators, reward admin,
admin. All run in one process and share one database and one pool.

### B.3 Current architecture (actual)

```mermaid
flowchart LR
  subgraph Device["Android app (demo = debug build only)"]
    UI[Compose UI<br/>3 bottom tabs]
    VM[ViewModels]
    Repo[Repositories<br/>CachedReads network-first]
    Room[(Room cache<br/>DataStore)]
    OK[OkHttp 5<br/>timeouts 15/30/60 s<br/>5 req/host]
    Map[MapLibre<br/>offline PMTiles]
    UI-->VM-->Repo-->OK
    Repo<-->Room
    UI-->Map
  end

  subgraph Sandbox["Kiro sandbox (only environment that exists)"]
    API[uvicorn x1 process<br/>FastAPI monolith<br/>pool 10+10]
    W[Worker x1<br/>scheduler + job loop]
    PG[(PostgreSQL 16 + PostGIS<br/>catalogue 1.2 M venues<br/>jobs, ledger, crowd tables)]
    FS[(Local disk<br/>map packages, media)]
    API-->PG
    W-->PG
    API-->FS
  end

  OK -- "HTTP (adb reverse / LAN, cleartext in demo)" --> API
  API -- "httpx, max 4 in flight per process" --> BT[BestTime API<br/>credit ledger in PG]
  API -. not configured .-> G[Google Sign-In / Play / FCM]
  Refresh[venue_refresh.sh<br/>Geofabrik extracts] --> PG
```

Production is not drawn because it does not exist. Plan A and Plan B in the cost policy both put API, PostgreSQL and
(optionally) Redis on one VM.

### B.4 Request lifecycle: opening the Quiet Nearby tab (verified from code)

```mermaid
sequenceDiagram
  participant U as User taps tab
  participant VM as QuietNearbyViewModel
  participant L as Fused location
  participant API as FastAPI
  participant DB as PostgreSQL
  participant BT as BestTime
  U->>VM: first composition (ViewModel created once, kept by saveState)
  VM->>L: currentLocation(timeout 10 s)
  L-->>VM: fix (cached if recent, else up to 10 s)
  VM->>API: GET /explore (auth: 2 queries)
  API->>DB: nearby 200 rows, favourite counts, summaries x2, prefs upsert, plus check, attributions (about 20 queries)
  API-->>VM: feed (uncompressed JSON)
  VM->>API: GET /quiet-nearby?fetch=demand
  API->>DB: candidates (200 ORM rows), conditions, cached live, photos, attributions (about 11 queries)
  opt cache miss and budget available
    API->>BT: up to 8 calls, 12 credits, 300 ms to 19 s each
  end
  API-->>VM: alternatives (photo URL without credit)
  par per alternative without credited photo
    VM->>API: GET /destinations/{id} (about 15+ queries each)
  end
  par 2 more carousel pages
    VM->>API: GET /quiet-nearby?fetch=cache
    VM->>API: GET /destinations/{id} for their alternatives
  end
```

Request count for one cold tab open: 1 explore + 3 Quiet Nearby pages (`carousel().take(3)`) + up to 3 detail reads per
page (`MAX_ALTERNATIVES` = 3), so at most **13** API requests, of which up to 9 are photo detail reads (corrected on
review; the first version said 33). OkHttp's default dispatcher
allows 5 concurrent requests per host, so the parallel part queues.

### B.5 Crowd data flow (verified)

```mermaid
flowchart TB
  BT[BestTime typical week + live] -->|on demand, ledgered, single-flight| BTT[(besttime_venues / mappings / usage)]
  Partner[Authorized partners<br/>service key] --> SR[(crowd_source_readings)]
  Legacy[Legacy coordinate observations<br/>OFF by default] --> OBS[(sensitive.crowd_observations, 48 h)]
  Demo[demo_crowd_tick] --> OBS
  OBS -->|crowd_aggregate every 5 min, k-anonymity| AGG[(crowd_aggregates, 400 days)]
  SR --> AGG
  AGG --> COND[(crowd_conditions, valid_until)]
  Device[On-device geofence confirmation] -->|POST /crowds/presence, no coordinates, HMAC contributor| VP[(sensitive.venue_presence, expires)]
  VP -->|banded, k>=10, display flag off| CP[GET community presence]
  COND --> READ[conditions_for]
  BTT --> READ
  READ --> QN[Quiet Nearby ranking at request time]
  READ --> LIST[Lists, details, heatmap]
```

Presence never feeds `crowd_conditions` by design (`crowds/presence.py` docstring). In live mode the only current
crowd signal for Quiet Nearby is BestTime, within the approved credit budget.

### B.6 Critical dependencies and single points of failure

| Dependency | Failure effect today | Notes |
|---|---|---|
| PostgreSQL (single instance) | Total outage of every endpoint | Expected at this stage; needs backups and restore drill, not replication |
| Single uvicorn process | Total outage on crash; no zero-downtime deploy | Process manager restart is enough initially |
| Single worker loop | Crowd aggregation, purges, billing reconcile stop | Jobs are durable and resume; alert on oldest queued job age |
| BestTime | Crowd data becomes `unavailable`; circuit breaker opens per process | Degrades correctly (verified design); cost and budget risk |
| Google JWKS | New sign-ins fail; existing sessions unaffected | JWKS cached per `Cache-Control` |
| Host disk | Map packages and media lost if on local disk | Use object storage (R2) before launch |

---

## C. Detailed findings

Severity: **Critical** (security, correctness or data-loss risk at launch), **High** (large UX, performance or cost
effect), **Medium**, **Low**. Existing defect IDs from `docs/validation/SPRINT4_5_INTEGRATED_VALIDATION_REPORT.md`
are referenced as DEF-nn so nothing is counted twice.

### C.1 Mobile perceived performance

**F-01. Owner performance testing runs on a debug-only build.** Critical (for the investigation itself).
* Evidence (verified): `android/app/build.gradle.kts`, `androidComponents { beforeVariants { … demo && buildType != "debug" → enable = false } }`; comment "Demo exists only as demoDebug (ADR-A013)". `release` is the only type with `isMinifyEnabled = true`. No baseline profile file exists (searched `baseline-prof*.txt`: none), although `profileinstaller` and `benchmark-macro` are declared.
* Cause: debuggable Compose apps run without R8 optimization and with debug inspection hooks; frame times on
  debug builds are commonly several times worse than release. The phone model is not the limiting factor.
* UX impact: lag on every tab switch and list scroll regardless of backend speed.
* Recommendation: add a non-debuggable, minified "demoBenchmark" or "demoProfile" build type that still talks only
  to the demo backend, used only for performance measurement and owner evaluation. This changes ADR-A013 and needs
  owner approval. Then add a baseline profile for app start and the three tab roots.
* Alternatives: measure with a `liveStaging` build pointed at the demo backend (also needs an ADR change).
* Effort: 0.5–1 day (build type) + 1 day (baseline profile and macrobenchmark). Risk: low (build-only).
* Confidence: high that debug builds are slower; the size of the effect on this device is **Measure**.
* Validation: Macrobenchmark `FrameTimingMetric` on tab switches, debug vs profile build, same device.

**F-02. Tab switches use the default NavHost transition.** High.
* Evidence (verified): `android/app/.../RovaAppShell.kt:153-161` creates `NavHost` without `enterTransition` /
  `exitTransition`; no custom transitions anywhere (`grep enterTransition`: none). Inferred: Navigation-Compose's
  default is a 700 ms fade in and out (library default since 2.7; confirm for 2.10.2).
* UX impact: the new tab does not look settled for up to 0.7 s even when its content is ready.
* Recommendation: for top-level tab destinations use `EnterTransition.None`/`ExitTransition.None` or a short
  (≤ 150 ms) fade, honouring the existing reduced-motion setting.
* Effort: hours. Risk: low. Validation: screen recording at 120 Hz plus `FrameTimingMetric`.

**F-03. Tab roots decode large PNG artwork synchronously on the main thread.** High.
* Evidence (verified): `RovaArtwork` = `Image(painterResource(art))` (`core/designsystem/.../Artwork.kt:33-35`).
  Quiet Nearby tab: `pine_ridge.png` 2158×729 / `quiet_ridge.png` 2170×725 (1.6–1.8 MB, 6.3 MB decoded,
  `QuietNearbyScreen.kt:610`). Explore tab: `gems_valley.png` 1526×1030 (3.0 MB, 6.3 MB decoded,
  `ExploreScreen.kt:221`) plus card artwork (`ExploreScreen.kt:319`). 8.8 MB of PNGs in
  `core/designsystem/src/main/res/drawable-nodpi` alone.
* Inferred: `painterResource` decodes rasters on first composition on the UI thread; the bitmap is not reused after
  the tab leaves composition, so it is decoded again on return.
* UX impact: a visible hitch (dropped frames) on entering a tab. Memory pressure on budget Android 10/11 devices.
* Recommendation: export artwork at display size (≈ 1080 px wide is enough for a header), convert to lossy WebP,
  load through Coil (already the image loader, memory cache enabled) so decoding is off the main thread and cached.
* Effort: 1–2 days. Risk: low; visual review against the approved references (`ROVA_UI/`).
* Validation: Perfetto trace of a tab switch; APK size before/after.

**F-04. Cached data is not shown before the network answers (network-first cache).** High.
* Evidence (verified): `CachedReads.read()` calls the network first and uses the stored copy only on a transient
  failure (`core/data/.../cache/CachedReads.kt:55-70`, class doc lines 33-45).
* UX impact: every refresh shows a loading state for a full round trip even when a recent copy exists. On mobile
  networks in India that is typically hundreds of milliseconds to seconds (**Measure**).
* Recommendation: stale-while-revalidate in the repository layer: emit the cached copy immediately with its
  `as_of` / `stale_after` (already stored), then the network result. Crowd values keep their freshness label, so an
  old crowd level is never presented as current (the server already returns `valid_until`).
* Effort: 2–3 days including tests. Risk: medium (UI states). Validation: time to first content on a cold-start
  tab with cache present, with network throttled to 3G profile.

**F-05. Quiet Nearby makes one destination-detail request per alternative to find a credited photo.** High.
* Evidence (verified): `QuietNearbyViewModel.kt:262-280` (`withPhotos` → `destinations.observeDestination(id)` per
  missing photo) and `:236-247` (two more pages, each with `quietNearby` and `withPhotos`). Cause: the
  `QuietAlternative` schema carries `primary_photo_url` without attribution (contract note CC-20,
  `crowds/quiet.py:163`). Each detail request runs about 15+ queries (`discovery/service.py:252-330`).
* Impact: up to 13 requests for one cold tab open, 9 of them detail reads (corrected on review from 33); OkHttp allows 5 concurrent per host, so the tail queues.
  Server cost: each detail call is heavier than the Quiet Nearby call itself.
* Recommendation: add the credited `primary_photo` (the existing `Photo` object with `attribution`) to
  `QuietAlternative` as an additive contract change (0.12.0); delete the client detail fan-out. Optionally load the
  carousel's other two pages lazily when the user swipes.
* Effort: backend 0.5 day, contract + Android 1 day. Risk: low (additive). Validation: request count per tab open
  (OkHttp event listener) before/after; Quiet Nearby P95 unchanged.

**F-06. The Quiet Nearby tab waits for a fresh location fix before any request.** Medium.
* Evidence (verified): `QuietNearbyViewModel.kt:194` → `deviceArea()` → `currentLocation(timeout 10 s)`; fused
  request with `setMaxUpdateAgeMillis` (`FusedLocationFixSource.kt:50`), high-accuracy priority when precise.
* Impact: when no recent fix exists, the first content can wait seconds. Not a backend issue.
* Recommendation: start with the last known coarse fix or the saved area, show content, then refine when a precise
  fix arrives (only re-query if it moved beyond a threshold, for example 500 m).
* Effort: 1 day. Validation: time to first content with location cache cleared.

**F-07. Offline Maps tab creates up to two live MapLibre views as thumbnails.** Low–Medium.
* Evidence (verified): `OfflineMapsScreens.kt:277` (`preview = pkg in packages.take(2)`) and `:312` (`RovaMap` in
  each card). The bound to two is deliberate.
* Impact: two GL surfaces and style loads each time the tab is entered (composition is disposed when the tab is left).
* Recommendation: render a static snapshot once per package version (MapLibre snapshotter) and cache it as a file.
* Effort: 1 day. Validation: tab-entry frame timing with two packages installed.

### C.2 Backend performance and concurrency

**F-08. Throughput is limited by Python CPU in a single process.** High.
* Evidence (verified, `BENCHMARK_RESULTS.md`): 1 worker 89–100 req/s at 10–100 clients, API at 99–100 % of one
  CPU, PostgreSQL 37–72 %. Cached crowd state P95 184 ms at 10 clients and about 3 s at 100 clients; cache-only
  Quiet Nearby P50 37–53 ms at 1 client (not profiled). Dockerfile CMD starts one process (`Dockerfile:20`).
* Cause (inferred, needs profiling): per-request ORM hydration of up to 200 `Destination` objects
  (`quiet.py:56-63`), Pydantic object construction for every candidate, repeated reference-data reads
  (`category_map`, `discovery/service.py:54`, called up to 3 times per detail request), and two auth queries per
  authenticated request (`core/deps.py:57-68`).
* Recommendation, in order: (1) profile with `py-spy` on the benchmark harness that already exists
  (`scripts/multiworker_bench.py`); (2) remove the obvious waste: cache `destination_categories` and data sources in
  process (they change only through migrations or admin edits), fold roles into the session query, select only the
  columns ranking needs instead of full ORM entities; (3) run one worker per vCPU behind a reverse proxy that
  balances per request (the benchmark showed `uvicorn --workers` imbalance of up to 9:1 with keep-alive).
* Expected benefit: **Measure**. A 2–3× CPU reduction on Quiet Nearby is plausible given the work removed, but is not
  claimed until profiled.
* Effort: 2–4 days. Risk: low–medium (behaviour must stay byte-identical; the contract tests cover it).

**F-09. Single-flight followers hold a database connection in an open transaction while they wait.** High.
* Evidence (verified): `_marker_gone` ends the transaction and immediately runs a new query, which opens a new
  transaction that stays open during `asyncio.sleep(0.2)` (`besttime/service.py:322-327, 352-357`); the loop runs up
  to `besttime_singleflight_wait_seconds` = 25 s (`config.py:141`). Measured symptom: "up to 20 idle in transaction
  at peak" at 100 clients with 1 worker, the entire 10 + 10 pool (`BENCHMARK_RESULTS.md`, resources section).
* Impact: during a cold burst, cached reads in the same worker wait for a connection; this contributes to DEF-05
  (cold-burst P95 26–30 s, at the Android 30 s read timeout).
* Recommendation: commit (or close the session) after each poll, or wait on PostgreSQL `LISTEN/NOTIFY` for the
  marker key instead of polling. Add `idle_in_transaction_session_timeout` as a safety net (F-10).
* Effort: 0.5–1 day. Risk: low. Validation: `pg_stat_activity` idle-in-transaction count during
  `empty_cache_qn_100`; P95 of cached reads during the burst.

**F-10. No database statement, command or idle-transaction timeouts.** High (reliability). Extends DEF-13.
* Evidence (verified): `create_async_engine(...)` sets only pool size, overflow and pre-ping
  (`core/db.py:46-53`); no `statement_timeout`, `idle_in_transaction_session_timeout` or asyncpg `command_timeout`.
* Impact: one slow query or a stalled network holds a worker's connection indefinitely; the pool empties and every
  request queues.
* Recommendation: server settings `statement_timeout` ≈ 5 s for the API role (longer for the ingest role),
  `idle_in_transaction_session_timeout` ≈ 30 s, asyncpg `command_timeout` slightly above the statement timeout,
  `pool_timeout` ≈ 5 s so callers fail fast instead of hanging. `pool_timeout` only raises SQLAlchemy's `TimeoutError`;
  without an explicit exception handler it becomes a 500, so map it to a retryable 503 and test it (implemented in
  PR #13 as `503 service_busy`). Values are initial assumptions: the slowest
  measured API query path is far below 1 s; confirm with `pg_stat_statements` max times.
* Effort: hours. Risk: low–medium (long admin queries need their own role or `SET LOCAL`).

**F-11. Idempotent mutations check out extra connections while the request connection is held.** Low.
* Evidence (verified): `run_idempotent` opens up to three additional sessions (`core/idempotency.py`, insert key,
  record result, release) while the request's own session is open.
* Impact: a mutation can hold two connections at once; halves effective pool capacity under mutation-heavy load.
* Recommendation: keep it (correctness first), but count it in pool sizing (section F-13). Revisit only if pool
  wait time becomes measurable.

**F-12. Reads write to the database.** Low.
* Evidence (verified): `ensure_preferences` runs `INSERT … ON CONFLICT DO NOTHING` then a `SELECT` on every
  authenticated `/explore` and `/quiet-nearby` call (`users/service.py:25-29`; `crowds/router.py:468`;
  `discovery/router.py`, explore handler).
* Impact: one extra write round trip per read, WAL activity, and it prevents ever routing these reads to a replica.
* Recommendation: read preferences with a plain `SELECT` and fall back to defaults when absent; create the row on
  sign-up or first preference write.

**F-13. Pool sizing and worker multiplication.** Medium.
* Evidence (verified): 10 + 10 per process; benchmark peak 80 connections with 4 workers against
  `max_connections` 100; "5 or more workers at these settings could exceed it".
* Analysis: by Little's law, connections in use ≈ request rate × connection hold time. At the measured single-worker
  ceiling (≈ 100 req/s) and about 3–11 queries of ≈ 0.5–1 ms each, the steady need is about 1–5 connections per
  worker. The pool is sized for burst concurrency, not throughput. Hold time grows when connections are held across
  waits (F-09), not because of query volume.
* Recommendation: after F-09 and F-10, set `pool_size` = 5 and `max_overflow` = 5 per worker; with 2–4 workers plus
  the job worker and venue refresh that stays under 50 connections. Keep `max_connections` at 100. Do not add
  PgBouncer until there is more than one API host or measured pool wait time.
* Monitor: pool checked-out connections and checkout wait (SQLAlchemy pool events), `pg_stat_activity` by state.

**F-14. `pool_pre_ping=True` adds a round trip to every checkout.** Low.
* Evidence (verified): `core/db.py:51`.
* Impact: negligible on a local socket; ≈ 0.2–1 ms per request when the database is on another host.
* Recommendation: keep while the database is on the same host. If the database moves to another host, replace it
  with `pool_recycle` plus disconnect handling, and measure.

**F-15. No response compression for JSON.** Medium.
* Evidence (verified): no `GZipMiddleware`; only `/geofences` serves gzip (`discovery/router.py:257-309`). The
  geofence measurement shows the effect: 1,028 kB → about 252 kB gzip for the densest cell (cost policy § 9).
* Impact: list, explore, search and Quiet Nearby responses (attributions, reasons, crowd blocks, 20–30 items) travel
  uncompressed to phones on mobile networks.
* Recommendation: compress responses above about 1 KB (Starlette `GZipMiddleware(minimum_size=1024)`, or at the
  reverse proxy, which keeps the CPU off the Python event loop). Measure payload size and API CPU before/after.
* Effort: hours. Risk: low.

**F-16. No HTTP caching headers on public, cacheable reads.** Medium.
* Evidence (verified): `Cache-Control`/`ETag` appear only on geofence cells (`max-age=86400`), one admin file and
  one creator route. Destination detail, boundary, categories and search carry none, although the server already
  computes `freshness.max_age_seconds` (`discovery/service.py:44-52`).
* Recommendation: `Cache-Control: private, max-age=<freshness>` plus a weak `ETag` for destination detail and
  boundary (catalogue data changes at most daily), and `no-store` for anything personal. Android's OkHttp can then
  revalidate with `If-None-Match` and receive 304s. Do not add a CDN in front of personalised or location-keyed
  routes.
* Effort: 1 day. Risk: low (contract: additive headers).

**F-17. Global trigram search with OFFSET pagination.** Medium (**Measure**).
* Evidence (verified): `discovery/service.py:481-513`: `lower(name) % q OR lower(name) LIKE 'q%'` over the whole
  catalogue (1,199,311 venues), ordered by `similarity()`, `LIMIT limit + offset` up to 200, for both places and
  destinations, then sorted in Python.
* Risk: short queries (2–3 characters) match many rows; ordering by similarity must score all matches. No measured
  latency exists for search in the repository.
* Recommendation: run `EXPLAIN (ANALYZE, BUFFERS)` for 2-, 3- and 5-character queries on the restored catalogue.
  If P95 exceeds the target, raise the minimum length for global search to 3, prefer a nearby-first query when
  coordinates are present, and set `pg_trgm.similarity_threshold` per query. Do not add Elasticsearch.

**F-18. Destination detail runs about 15 sequential queries.** Low–Medium.
* Evidence (verified): `destination_detail` (`discovery/service.py:252-330`) calls `summaries` twice (each:
  categories, photos, sources, places, crowd + cached live), photos again, sources, categories again, related
  query, wishlist, attributions (1–3), venue info.
* Recommendation: the reference-data cache from F-08 removes about 4 of them; merge the photo reads. Keep a single
  endpoint; do not build an aggregated mega-endpoint.

### C.3 Database

**F-19. Index coverage is appropriate for current access paths.** Informational (verified).
GiST on `destinations.location`, `places.location/boundary`, `timezone_areas.geom`, `map_regions`; GIN trigram on
destination, place and region names; composite indexes on presence `(destination_id, expires_at)`, aggregates
unique `(destination_id, window_start)`, jobs `(status, run_at)`, a partial index for open BestTime reservations.
Nearby uses `ST_DWithin` on geography (index-assisted) with keyset pagination. Polygons are deferred on list and
detail reads (`defer(Destination.boundary)`, `discovery/service.py:136`). No missing index was found by reading;
confirm with `pg_stat_user_tables.seq_scan` once real traffic exists.

**F-20. `crowd_aggregates` retention of 400 days is unbounded by venue count.** Low now, Medium at scale.
* Evidence (verified): `workers/tasks.py:47` keeps 400 days; window 15 min.
* Projection (estimate): 96 windows/day × 400 days ≈ 38,400 rows per venue with data. 10,000 such venues ≈ 384 M
  rows. Today very few venues produce aggregates in live mode (presence does not write them, legacy observations are
  off).
* Recommendation: no change now. Trigger: table above 20 GB or purge job above 60 s → monthly range partitioning on
  `window_start` with partition drop instead of `DELETE`, or downsample older windows to hourly.

**F-21. Global advisory lock serializes credit reservations.** Low.
* Evidence (verified): `pg_advisory_xact_lock(LOCK_KEY)` around `budget_state` and the insert (`credits.py:171`).
* Assessment: correct and simple. At the approved budget (≤ 200 credits/month) contention is irrelevant. Trigger
  to revisit: more than about 20 reservations per second.

**F-22. No backup, restore drill or point-in-time recovery for production.** Critical before launch.
* Evidence (verified): cost policy § 11: database backup location "Open"; R2/S3 backups not allowed until the DPDP
  review; backups costed "on EBS" on the same host.
* Recommendation: see section H (P0-5). Same-disk dumps are not a backup. EBS snapshots (stored by AWS within the
  region, so the data stays in India for `ap-south-1`) plus daily `pg_dump` of the non-catalogue tables are the
  cheapest option that survives host loss. The catalogue itself is reproducible from the published dump.

### C.4 Caching

**F-23. Reference data is re-read on every request.** Low–Medium. Covered in F-08/F-18.
`destination_categories` and `data_sources` are small, change only through migrations or admin actions, and are
read up to 3 times per request. An in-process cache with a short TTL (for example 60 s) or explicit invalidation on
admin writes is safe. No cross-user data is involved.

**F-24. No Redis is needed for caching today.** Informational.
Crowd conditions already live in `crowd_conditions` with `valid_until`; provider results live in `besttime_*`
tables with their own expiry; geofence cells use an in-process byte-bounded cache plus `ETag`. A distributed cache
would add a network hop to reads that are already single indexed lookups. Redis is justified only for shared rate
limits once there is more than one API process (F-27).

### C.5 Background processing

**F-25. The Postgres job queue is sufficient.** Informational (verified).
Workload: about 10 scheduled kinds, the busiest every 5 minutes, plus push sends and ingestion. The queue has
`SKIP LOCKED`, backoff, dead state and dedupe keys (`core/jobs.py`). Celery, RabbitMQ or Kafka would add components
without solving a measured problem.

Gaps (Low): dead jobs are never purged or alerted on (`housekeeping` deletes only succeeded jobs, `tasks.py:115`);
there is no job timeout, so one hung handler stalls the single worker loop; the claim query uses an `OR` over two
states (`jobs.py:49-52`), acceptable at today's table size. Proposed: per-kind `asyncio.timeout`, an alert on
`dead` count and oldest queued age, and purge dead jobs after review (30 days).

### C.6 API and network

**F-26. Real-time crowd delivery: polling with freshness metadata is the right model.** Informational.
Crowd values change on 5–15 minute windows and BestTime live data is cached to the end of the venue's local hour.
WebSockets or SSE would keep connections and radios open for data that changes a few times an hour. Proposed:
foreground-only refresh driven by `valid_until` / `stale_after` (already in every response), FCM for opt-in crowd
alerts (already implemented), no background polling.

### C.7 Security and abuse (cost-relevant)

**F-27. Rate limits, circuit breaker and provider semaphore are per process.** Medium.
* Evidence (verified): `_MemoryStore` without `ROVA_REDIS_URL` (`core/ratelimit.py:27-45, 66-72`); circuit and
  semaphore are module globals (`besttime/service.py:111-145`). Fixed windows allow up to 2× the limit at a window
  edge.
* Impact: with N workers each limit is up to N× looser; total upstream concurrency is 4 × workers.
* Recommendation: when running more than one API process, set `ROVA_REDIS_URL` (Redis on the same host: no cash
  cost) or keep one process. Keep the global credit ledger in PostgreSQL as it is.

**F-28. Trusted-proxy configuration lets clients choose their IP.** Critical before exposure. Same as DEF-03.
`Dockerfile:20` `--proxy-headers --forwarded-allow-ips=*`; `client_ip` uses `request.client.host`
(`core/ratelimit.py:80-82`). Fix: allow only the proxy address; the proxy overwrites `X-Forwarded-For`.

**F-29. Anonymous billable demand.** Critical before launch. Same as DEF-02.
`/quiet-nearby?fetch=demand` and `/crowds/conditions?fetch=demand` accept anonymous callers (`OptionalUser`,
`crowds/router.py:148, 436`). Recommendation: require sign-in for `fetch=demand` (product decision recorded in
DEF-02) and keep anonymous callers on `fetch=cache`.

**F-30. Public read endpoints have no rate limit.** Medium.
* Evidence (verified): only auth, presence, geofence cells, support, posts, billing verify and BestTime triggers call
  `enforce` (grep of `enforce(`/`by_ip(`). `/destinations`, `/search`, `/explore`, `/quiet-nearby?fetch=cache`,
  `/heatmap` and `/destinations/{id}/boundary?detail=full` (up to 200,000 vertices, uncompressed) are unthrottled.
* Impact: scraping and CPU exhaustion of the single worker. The catalogue is ODbL open data, so the risk is cost and
  availability, not confidentiality.
* Recommendation: a generous per-IP limit at the reverse proxy (for example 300 requests/min per IP, burst 100;
  assumption to tune from real traffic), and a per-user limit for authenticated heavy routes.

**F-31. Request body size is unbounded.** Medium. Same as DEF-10. Set `client_max_body_size` at the proxy
(for example 1 MB for JSON routes, `media_max_bytes` + margin for uploads).

**F-32. Supply-chain hardening of the image.** Low.
`Dockerfile:7` downloads the pmtiles tarball with `ADD` and no checksum; base images use tags, not digests;
`COPY --from=ghcr.io/astral-sh/uv:0.11` floats within the minor version. CI has `pip-audit` but no secret scanning,
although a credential incident occurred (`docs/backend/security/INCIDENT_2026-12-26_CREDENTIAL_EXPOSURE.md`).
Proposed: verify the pmtiles SHA-256, pin digests, add a secret-scanning step (for example gitleaks, free) to CI.

**F-33. Crowd-signal manipulation.** Medium (design limit).
Presence is "the device's claim; it does not verify physical location" (`crowds/presence.py` docstring). One account
counts once, and public display needs k ≥ 10, but many accounts can still fake presence. Presence does not affect
`crowd_conditions` today, which contains the damage. Before presence or visit intentions influence ranking:
weight by account age and history, cap contributions per device, and consider Play Integrity attestation.

**Privacy (verified, positive):** no coordinates in access logs (path only), redaction of tokens and coordinates
in the log formatter, HMAC contributor hashes with secret epochs, 48 h raw retention, k-anonymity thresholds,
EXIF removal on uploads, consent revocation purges. DEF-09 (bound parameters in error logs) remains open:
set `hide_parameters=True` on the engine.

### C.8 Crowd intelligence and product logic

**F-34. "I am going there" (visit intention) is not implemented.** High (product gap).
* Evidence (verified): no route, model, schema or Android screen matching visit intention (`grep -i
  "going there|intent|VisitIntent"` across `backend/app`, `contracts/`, `android/`: no match).
* Design proposal: section E.6.

**F-35. Quiet Nearby ranking is deterministic and ignores expected arrivals.** High (product correctness).
* Evidence (verified): `quiet.py:146-167`: fixed weights, sort by `(verification, -score, destination_id)`.
  Every user with the same origin and theme receives the same ordering. No capacity, expected arrivals or
  recommendation exposure enters the score.
* Impact: if ROVA succeeds, its top recommendation becomes the new crowd. The risk grows with adoption, which is
  exactly when it matters.
* Proposal: section E.6 (exposure-aware, capacity-aware ranking computed from pre-aggregated counters).

**F-36. Live crowd coverage depends on a small paid-provider budget.** High (strategic).
* Evidence (verified): approved BestTime limits 50/day, 100/month per bucket, 200 total per month
  (`config.py:129-133`); DEF-06: 0 verified alternatives out of 300, 100, 69 and 22 synthetic requests.
* Impact: the headline feature mostly returns `unverified_only` at launch.
* Options (founder decision): (a) a fixed curated venue set on a predictable BestTime plan for the launch region
  (Goa) so cache hit rates are high; (b) let aggregated, thresholded presence feed `crowd_conditions` once the
  population is large enough and abuse controls exist (F-33); (c) present typical-week patterns more prominently,
  clearly labelled "usual pattern, not live" (already supported). Option (a) plus (c) is the cheapest path to a
  useful launch in one region.

**F-37. Radius and feasibility checks are straight-line only.** Low (informational).
`validate_radius` 50 m–50 km (`core/geo.py:29`), Quiet Nearby radius 0.5–50 km, distance by geography. There is no
travel-time feasibility. For launch, straight-line distance with category-specific limits is adequate. A routing
engine (OSRM/Valhalla) is a P3 item, triggered by itinerary features.

---

## D. Technology decision matrix

| Problem | Existing | Proposed | Alternatives | Expected benefit | One-time effort | Recurring cost | Ops complexity | Adopt because | Do not adopt because | Decision | Trigger if deferred |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TLS, per-request balancing, compression, body limits, edge rate limits | None (uvicorn exposed) | Caddy or nginx on the same VM | Cloud load balancer; Cloudflare in front | Fixes DEF-03/DEF-10, F-15, F-30, balances workers | 0.5–1 day | $0 | Low | Required for any public host | — | **Adopt (P0)** | — |
| CPU-bound single worker | 1 uvicorn process | 1 worker per vCPU behind the proxy + profiling fixes | Bigger VM only | ≈ linear throughput per vCPU (measured 1→4 workers: 89→112–246 req/s, uneven) | 1–3 days | $0 on the same VM | Low | Uses CPU already paid for | Needs shared rate limits (Redis) | **Adopt (P1)** | — |
| Shared rate limits across processes | In-memory per process | Redis on the same VM | Postgres UNLOGGED counter table | Correct limits with N workers | hours | $0 cash, ≈ 50 MB RAM | Low | Already in approved stack | Not needed with 1 process | **Adopt with multi-worker** | >1 API process |
| Connection pooler | SQLAlchemy pool | Keep | PgBouncer (transaction mode) | — | — | — | — | — | No measured pool pressure after F-09/F-10; asyncpg prepared statements need care with PgBouncer | **Defer** | >1 API host, or pool wait P95 > 5 ms |
| Response caching | DB-backed provider cache, cell cache | In-process reference-data cache + HTTP `ETag`/`Cache-Control` | Redis cache; CDN | Fewer queries, 304s | 1–2 days | $0 | Low | Simplest effective layer | — | **Adopt (P1)** | — |
| CDN | None | Cloudflare free plan for `/geofences` and map packages only | CloudFront | Geofence cells are 52 % of the integrated request mix and are public, 1-day cacheable | 1 day | $0 (free plan; verify terms) | Medium (proxy IP trust) | Removes half the request volume from Python | Needs `CF-Connecting-IP` trust handling; new vendor (§ 0 framework entry) | **Defer** | Geofence requests > 20 req/s sustained, or egress > 100 GB/month |
| Background jobs | Postgres queue | Keep; add timeouts and dead-job alerts | Celery+Redis, SQS | — | hours | $0 | — | Meets workload | Extra components | **Keep** | Queue age > 5 min sustained, or > 50 jobs/s |
| Real-time updates | Polling + freshness | Keep; adaptive foreground refresh; FCM alerts | SSE, WebSockets | Battery and cost | — | $0 | — | Data changes per 5–15 min | Long-lived connections for slow data | **Keep** | Sub-minute freshness requirement |
| Search | pg_trgm | Keep; tune after EXPLAIN | OpenSearch/Elasticsearch | — | — | — | — | — | Separate cluster, sync pipeline, cost | **Keep** | Search P95 > 300 ms after tuning |
| Read scaling | Single DB | Keep | Read replica | — | — | ≈ +1 DB instance | Medium | — | DB is not the bottleneck (37–72 % CPU while API at 100 %) | **Defer** | DB CPU > 70 % at peak for 7 days after query fixes |
| Database engine | PostgreSQL + PostGIS | Keep | MongoDB, DynamoDB, Citus | — | — | — | — | Spatial queries, transactions, one store | Migration cost, no benefit | **Keep** | — |
| Time-series storage | Plain table | Keep; partition when needed | TimescaleDB | — | — | — | — | — | Not needed at current row counts | **Defer** | `crowd_aggregates` > 20 GB |
| Managed DB (RDS) | Self-managed on VM (planned) | Founder decision; see F | RDS Single-AZ | Managed backups/PITR, patching | 1 day | not verified in repo (§ 13.2) | Lower | Backup/PITR without ops work | Higher cash cost, PostGIS version control | **Decide at B-07** | Ops time on DB > 2 h/week |
| Observability | JSON logs | Metrics endpoint + pg_stat_statements + host metrics + Android vitals | Full APM, Datadog | p95/p99, pool, queue visibility | 2–3 days | $0–low | Low | Required to manage SLOs | Paid APM premature | **Adopt (P1)** | — |
| AI itinerary | None | Defer; boundary only | — | — | — | — | — | — | Feature excluded today (B-21) | **Defer** | Feature approved |

### Technologies ROVA does not need right now

| Technology | Why not now | What would change the answer |
|---|---|---|
| Microservices | One team, one database, no independent scaling need; the API is CPU-bound and scales by adding processes | A component with a different scaling or release cadence that is measured to interfere (for example AI inference) |
| Kubernetes / EKS | One VM serves the projected launch load; Kubernetes adds a control plane, node overhead and ops work | More than about 5 hosts or many independently deployed services |
| Kafka, RabbitMQ, Celery | The Postgres queue handles the job volume with durability and dedupe | Sustained tens of jobs per second, or many independent consumers of the same event stream |
| Elasticsearch / OpenSearch | pg_trgm and GiST cover name and spatial search | Faceted full-text search across many languages with measured pg_trgm limits |
| Redis as a cache | Hot reads are already single indexed lookups | Measured repeated expensive computations that an in-process cache cannot hold |
| GraphQL | REST contract is stable and pinned by Android | Many clients with divergent field needs |
| WebSockets / SSE | Crowd data changes on 5–15 minute windows | A sub-minute freshness requirement |
| Serverless API (Lambda) | Cold starts, per-invocation DB connections, and a 24×7 workload | Very spiky, low-volume side workloads (possible later for image processing) |
| Read replicas, sharding, Citus | Database is not the bottleneck | DB CPU or I/O saturation after query optimization |
| Multi-region / multi-AZ | No availability objective requires it; single-region India user base | A contractual availability target above about 99.5 % |
| API gateway product | The reverse proxy provides TLS, limits and routing | Third-party API customers, API keys and metering |
| Vector database / ML platform | No AI feature is approved | AI itinerary or personalization approved |

---

## E. Recommended target architecture (current stage)

### E.1 Diagram

```mermaid
flowchart LR
  subgraph Device["Android (release-like build for measurement)"]
    UI[Compose UI<br/>instant tab switch, async artwork]
    Repo[Repositories<br/>stale-while-revalidate]
    Room[(Room cache)]
    UI-->Repo<-->Room
  end
  subgraph VM["One VM, ap-south-1 (2 vCPU / 16 GiB / 100 GB gp3)"]
    P[Caddy or nginx<br/>TLS, gzip, body limit,<br/>per-IP limits, per-request balancing]
    A1[uvicorn worker 1]
    A2[uvicorn worker 2]
    R[(Redis<br/>rate limits only)]
    W[Job worker<br/>timeouts, dead-job alert]
    PG[(PostgreSQL 16 + PostGIS<br/>statement and idle timeouts<br/>pg_stat_statements)]
    M[Metrics: app /metrics, node, postgres exporters]
    P-->A1 & A2
    A1 & A2-->PG
    A1 & A2-->R
    W-->PG
  end
  Repo -- HTTPS --> P
  A1 & A2 --> BT[BestTime<br/>signed-in demand only]
  R2[(Cloudflare R2<br/>map packages, media)]
  A1 & A2 -. presigned URLs .-> R2
  Device -- direct download --> R2
  PG -- EBS snapshots daily + WAL/dump --> Snap[(Regional snapshot storage)]
  Refresh[venue refresh 03:00 IST<br/>same VM or temporary EC2] --> PG
```

### E.2 What changes and why

| Area | Current | Target | Reason |
|---|---|---|---|
| Edge | uvicorn port, trusts every proxy | Reverse proxy on the VM | DEF-03, DEF-10, compression, balancing |
| API processes | 1 | 1 per vCPU (2) | Measured CPU ceiling per process |
| Rate limits | In-memory | Redis on the same VM (only once >1 process) | Correct limits across processes |
| DB safety | No timeouts | Statement, idle-in-transaction, command and pool timeouts | Bounded failure instead of hanging |
| Single-flight | Polls inside open transaction | Commit per poll or LISTEN/NOTIFY | Frees connections during cold bursts |
| Responses | Uncompressed, no validators | gzip > 1 KB, `ETag` + `Cache-Control` on catalogue reads | Mobile payloads, 304s |
| Quiet Nearby contract | Photo URL without credit | Credited `primary_photo` (additive 0.12.0) | Removes client N+1 |
| Paid demand | Anonymous allowed | Signed-in only | Budget protection (DEF-02) |
| Backups | None | EBS snapshots + logical dumps of user data, monthly restore drill | Durability |
| Observability | Logs | Minimal metrics + alerts (section E.5) | SLOs need measurements |
| Android | Debug-only demo, network-first, default transitions | Profile build, SWR, no tab transition, async WebP artwork | Most of the perceived lag |

### E.3 Failure handling

* Database down: `/readyz` returns 503 (exists); the proxy stops routing; Android serves cached copies labelled with
  their age (exists for transient failures; SWR extends it to normal operation).
* BestTime down or budget exhausted: circuit breaker and ledger already degrade to `unavailable` or typical week;
  never shown as quiet (verified design).
* Slow paid path: return partial Quiet Nearby results at a server deadline (for example 8 s) instead of waiting for
  every enrichment (DEF-05). The client keeps its 30 s read timeout as a backstop.
* Deploys: run two API processes and restart them one at a time behind the proxy for zero-downtime releases;
  `--timeout-graceful-shutdown` (for example 20 s) so in-flight requests finish.

### E.4 Caching strategy

| Data | Layer | Freshness | Invalidation |
|---|---|---|---|
| Categories, data sources | In-process | 60 s TTL or admin-write invalidation | Admin routes clear it |
| Destination detail, boundary | HTTP `ETag` + `private, max-age=300` | Catalogue updates daily | `content_hash`/`updated_at` in the validator |
| Geofence cells | In-process + `public, max-age=86400` + ETag (exists) | 1 day | Boundary version |
| Crowd conditions | PostgreSQL row with `valid_until` (exists) | 5–15 min; provider live to end of local hour | Expiry; never served past `valid_until` as current |
| Lists / explore / Quiet Nearby | Client Room cache, SWR | `stale_after` from server | New response replaces it |
| Personal data | No shared cache, `no-store` | — | — |

### E.5 Observability (minimum effective)

| Need | Mechanism | Cost |
|---|---|---|
| API p50/p95/p99, throughput, errors per route template | Prometheus histogram in the existing middleware (route template, not raw path) | $0 |
| DB query latency, top queries | `pg_stat_statements` (extension in PostgreSQL) | $0 |
| Pool usage and checkout wait | SQLAlchemy pool events → gauge | $0 |
| Host CPU, memory, disk | node exporter, or CloudWatch agent on Plan A | $0 within free allowances (verify) |
| Queue depth and oldest job age, dead jobs | `queue_depth()` exists; export as gauges | $0 |
| BestTime latency, failures, credits | Ledger table already records duration and outcome; export gauges | $0 |
| Android startup, frame timing, ANRs | Play Console Android vitals; JankStats in debug; Macrobenchmark in CI later | $0 |
| Storage of metrics | Prometheus on the VM with 15-day retention, or a free hosted tier (needs a § 0 entry) | $0 |

Logging: keep one JSON line per request; at 100,000 DAU that is about 4 M lines/day (estimate), so sample 2xx lines
at 10 % once volume exceeds the log budget and keep all 4xx/5xx. No user IDs, coordinates or query strings in
metric labels.

**Proposed SLOs** (targets, not achieved): common read endpoints p95 < 300 ms at the server under the defined mix;
availability 99.5 % monthly (≈ 3.6 h downtime) for launch; Quiet Nearby with paid enrichment p95 < 10 s with partial
results. Alerts: 5xx rate > 2 % for 5 min; p95 > 500 ms for 10 min; DB connections > 80 % of limit; oldest queued
job > 10 min; disk > 80 %; backup age > 26 h; BestTime monthly budget ≥ 75 % (exists in the ledger).

### E.6 Crowd intelligence design: visit intention and anti-herding

Goal: account for expected arrivals without real-time recomputation and without collecting precise locations.

1. **Visit intention ("I am going there")**: `POST /visit-intentions {destination_id, arrival_window}` where
   `arrival_window` is an hour bucket within the next 24 h. Store `(contributor_hash, destination_id, window_start,
   expires_at)` with the same HMAC scheme as presence; unique on `(contributor_hash, window_start)` so one person has
   one intention per window (re-submitting replaces it); retention: delete at `window_start + 2 h`. No coordinates
   are required. A coarse feasibility check (straight-line distance from the user's coarse area, if shared, below a
   category limit) is optional and computed on the device.
2. **Incremental counters**: on insert/replace/cancel, upsert a row in `expected_arrivals(destination_id,
   window_start, count)` in the same transaction. Ranking reads one row per candidate; no aggregation at request
   time.
3. **Exposure counting**: increment `recommendation_exposure(destination_id, hour, count)` for the top 3 shown
   alternatives per Quiet Nearby response, batched in memory and flushed every 30 s by the worker (loss of a few
   seconds of counts is acceptable).
4. **Capacity estimate**: from `boundary_area_m2` and category defaults, with a confidence flag; unknown capacity
   uses a conservative default and a lower weight.
5. **Ranking**: `crowd_score` is reduced by `w × (expected_arrivals + α × exposure) / capacity`, capped; near-equal
   candidates (within 0.05 score) are ordered by a per-request weighted random choice seeded from the request, so
   traffic spreads across them. This stays O(candidates) and adds two indexed reads.
6. **Abuse**: per-user limit (for example 10 intentions/day), account-age weighting, and intentions only influence
   ranking above a cohort threshold. Public display only as bands with k ≥ 10 (same rule as presence).

Where each computation runs:

| Calculation | When |
|---|---|
| Current crowd level | Scheduled (5 min) aggregation + provider cache with expiry (exists) |
| Typical week | Provider refresh on demand, 7–14 days (exists) |
| Predictions | Daily training (exists) |
| Expected arrivals | Incremental on write |
| Exposure | Batched every 30 s |
| Ranking | Request time, from the above |

### E.7 AI and booking readiness (boundaries to set now, build later)

Build nothing now (AI itinerary is excluded, B-21). Keep these boundaries so the later work is additive:
* AI generation runs as a job (existing queue) writing results to a table, never inline in a request; the API
  returns `202` with a status resource. A separate worker process or host only when inference load is measured.
* Cache generated itineraries by normalized input (region, dates bucket, theme) to avoid repeated token spend.
* Booking: reuse the existing idempotency-key mechanism and the billing service's state-machine pattern; external
  inventory calls go through the same reserve → call → complete ledger shape as BestTime.

---

## F. Cloud cost analysis

**Current actual cost: $0/month** (verified, cost policy § 8). Nothing is provisioned; BestTime runs on free credits.

**Prices used**: the repository's verified AWS `ap-south-1` On-Demand prices fetched 2026-12-25 (cost policy
§ 13.2, § 14.3.5): `m7g.large` $0.0583/h ($42.56/month), `r7g.large` $54.82/month, gp3 $0.0912/GB-month, public
IPv4 $3.65/month. Prices for other sizes below are **derived** by assuming linear pricing within the Graviton
families ($21.28 per vCPU-month for m7g) and are **not verified**. Load balancer, RDS and Cloudflare prices are not
verified. INR figures use an **illustrative** ₹85 = $1 (not verified; use the invoice rate). AWS accounts in India
are normally billed by AWS India (AISPL) with 18 % GST added (to verify for the actual account).

### F.1 Monthly cost model at launch (Plan B, single VM)

| Item | USD | INR (illustrative) | Source |
|---|---:|---:|---|
| `r7g.large` 24×7 (2 vCPU, 16 GiB) | 54.82 | 4,660 | Verified § 14.3.5 |
| gp3 100 GB | 9.12 | 775 | Verified |
| Public IPv4 | 3.65 | 310 | Verified |
| Backup storage (snapshots, placeholder) | 1.91 | 162 | Repository placeholder; incremental snapshot size not measured |
| Reverse proxy, Redis, metrics on the same VM | 0 | 0 | No new service |
| R2 map delivery | 0 | 0 | Repository evaluation up to 100,000 MAU (free tier; verify) |
| **Hosting subtotal** | **69.50** | **≈ 5,910** (+ GST if AISPL) | |
| BestTime after free credits (Pro Usage, 100 MAU) | 104–127 | 8,840–10,800 | Repository projection § 8 (not re-verified) |

The cheapest acceptable alternative documented in the repository is Lightsail 8 GB at $44 (+ $2.09 backups),
allowed only if the on-host benchmark passes with the refresh constraints.

### F.2 Waste and savings

There is no infrastructure waste because there is no infrastructure. Avoidable future costs:

| Item | Mechanism | Estimated effect |
|---|---|---|
| NAT gateway for the refresh | Already avoided by design (public subnet, no inbound) | ≈ $37/month avoided (repository estimate) |
| Second API host before it is needed | Use 2 workers on the existing VM first (F-08) | One `m7g.large` ≈ $54/month deferred |
| Uncompressed JSON | gzip at the proxy (F-15) | Payload reduction **Measure**; geofence example 4× |
| BestTime spend | Signed-in demand only (DEF-02), curated venue set, shared cache (exists) | Prevents budget exhaustion by one caller |
| S3 egress for maps | R2 (zero egress fees) already preferred | $32–419/month at 10k–100k MAU avoided (repository estimate) |
| Log volume | Sampling 2xx at high volume | Only matters with a paid log service |

### F.3 Unit costs (estimates)

Assumptions: 40 API requests per DAU per day (repository assumption), 30 days.

| DAU | Requests/month | Hosting/month (USD) | Per 1,000 DAU | Per 1,000 API requests |
|---:|---:|---:|---:|---:|
| 1,000 | 1.2 M | 69.50 (verified prices) | $69.50 | $0.058 |
| 10,000 | 12 M | ≈ 70–105 (same VM or 4 vCPU; 4 vCPU price derived) | $7–10.5 | $0.006–0.009 |
| 100,000 | 120 M | ≈ 400–700 (derived, not verified; topology in G) | $4–7 | $0.003–0.006 |
| 1,000,000 | 1.2 B | ≈ 3,000–6,000 (order of magnitude only) | $3–6 | $0.0025–0.005 |

BestTime cost scales with distinct venue-hours requested, not with users, because results are shared. Per-user
provider cost falls as usage concentrates on popular venues. It still needs a founder decision on the plan type.

---

## G. Scalability roadmap and capacity model

### G.1 Workload assumptions (all estimates)

* 40 requests per DAU per day; 15 % of daily requests in the peak hour (travel evenings); holiday and festival peak
  = 3× a normal peak hour; burst within a minute = 2× the peak-hour average.
* Concurrent users ≈ 1.5 % of DAU at a normal peak (15 % active in the peak hour × 6-minute sessions), ×3 on holidays.
* Read/write ratio ≈ 70/30 by request count, dominated by geofence-cell reads and presence writes (integrated mix:
  52 % cells, 28 % presence).
* Capacity per API vCPU after P1 fixes: 60–100 req/s for the integrated mix at ≤ 70 % CPU (sandbox single worker
  measured ≈ 200 req/s at 90 % CPU on the integrated mix and ≈ 90 req/s on the crowd-heavy mix; production vCPUs may
  differ by 0.8–1.2×).

| DAU | Normal peak req/s | Holiday peak req/s | Concurrent users (holiday) | API vCPU needed | DB connections in use (est.) | Likely first bottleneck |
|---:|---:|---:|---:|---:|---:|---|
| 1,000 | 1.7 | 5 | ≈ 45 | < 0.2 | 1–2 | BestTime budget / crowd coverage |
| 10,000 | 17 | 50 | ≈ 450 | ≈ 1 | 2–5 | Single-process CPU if still 1 worker; cold paid bursts |
| 100,000 | 167 | 500 | ≈ 4,500 | 5–9 | 10–25 | API CPU on one VM; per-IP limits behind CGNAT (mobile carriers share IPs) |
| 1,000,000 | 1,667 | 5,000 | ≈ 45,000 | 50–85 | 50–150 (needs pooler) | API fleet + DB CPU; geofence/catalogue read volume |

Storage growth (estimate): user data is small (wishlist, footprints, sessions); presence and raw observations are
purged at 48 h; `crowd_aggregates` is the only table that grows with venues and time (F-20). The 3–5 GB catalogue
does not grow with users.

### G.2 Stages

| Stage | Infrastructure | Expected bottlenecks | Changes | Keep deferred | Trigger to move on |
|---|---|---|---|---|---|
| **Launch** (≤ 1k DAU) | One VM 2 vCPU / 16 GiB, proxy, 1–2 workers, PostgreSQL, worker, R2, snapshots | Crowd data coverage; cold paid bursts | P0 + P1 list | Redis (unless 2 workers), CDN, replicas, PgBouncer | p95 > 300 ms on common reads at peak for 7 days, or CPU > 70 % peak-hour average for 7 days |
| **Early growth** (≤ 10k DAU) | Same VM, 2 workers + Redis; possibly 4 vCPU | API CPU; Quiet Nearby CPU | Profiling fixes, reference caches, partial results under deadline | Separate DB host | DB and API compete (DB CPU > 50 % while API CPU > 70 %), or refresh affects p95 > 200 ms |
| **Significant growth** (≤ 100k DAU) | Split: DB VM (memory-optimized) + 2 API VMs behind the proxy or a cloud LB; CDN for cells and packages | Per-IP limits at carrier NAT; DB connections | Per-user limits for authenticated routes, CDN for public cacheable reads, PgBouncer when > 1 API host | Read replicas, Kubernetes | DB CPU > 70 % at peak after query fixes; pool wait p95 > 5 ms |
| **Large scale** (≥ 1M DAU) | API autoscaling group, managed or HA PostgreSQL, one read replica for catalogue reads, CDN | DB write rate (presence), catalogue read volume | Partition time-series tables, replica routing for catalogue, multi-AZ | Microservices except a separate AI service if built | SLO misses that scaling up cannot fix |
| **AI / booking** | Separate worker pool for inference jobs; external provider ledger | Token cost, provider latency | Job-based generation, result cache, idempotent booking state machine | Dedicated ML platform | Feature approved and measured demand |

---

## H. Prioritized implementation roadmap

Each task is independent unless a dependency is listed. Effort is engineering time, not calendar time.

### P0 — Critical

| ID | Task | Files / components | Effort | Acceptance criteria | Testing | Rollback |
|---|---|---|---|---|---|---|
| P0-1 | Fix DEF-01: treat an open `reserved` usage row for a venue as cooldown | `crowds/besttime/service.py` (`_billable`, `_backed_off`), `credits.py` | 0.5–1 d | K5 injection: 5 demands → 1 provider call | Regression test with UPDATE-rejecting trigger; full suite | Revert commit |
| P0-2 | Trusted proxy only (DEF-03); never expose uvicorn directly | `Dockerfile` CMD, deployment unit, proxy config | hours | Spoofed `X-Forwarded-For` does not change the limit subject | Existing T-H03 check | Revert config |
| P0-3 | Require sign-in for `fetch=demand` (DEF-02; product decision) | `crowds/router.py` (conditions, quiet-nearby), contract 0.12.0, Android | 0.5 d + Android | Anonymous `fetch=demand` → 401 or downgraded to cache (decide); budget not consumable anonymously | Contract tests, T-E02/T-E03 | Feature flag |
| P0-4 | DB timeouts + single-flight connection release (F-09, F-10, DEF-13) | `core/db.py`, `besttime/service.py:322-358`, DB role settings | 1 d | No idle-in-transaction > 1 s during `empty_cache_qn_100`; stalled DB fails in ≤ 6 s with 503 | K2 failure script; multiworker bench | Revert; timeouts via config |
| P0-5 | Backups and restore drill before any live user data | Host setup, `docs/backend/DATABASE_RESTORE.md` | 1 d | Daily snapshot + logical dump of non-catalogue schemas; restore tested; RPO ≤ 24 h, RTO ≤ 4 h (proposed targets) | Monthly restore drill | — |
| P0-6 | Release-like demo build for measuring lag (F-01; needs ADR-A013 change) | `android/app/build.gradle.kts` | 0.5–1 d | Non-debuggable, minified demo variant restricted to the demo backend | Install on Nothing Phone (3a); Macrobenchmark | Remove build type |

### P1 — High impact

| ID | Task | Files / components | Depends | Effort | Expected impact | Acceptance | Rollback |
|---|---|---|---|---|---|---|---|
| P1-1 | Tab transitions none/short (F-02) | `RovaAppShell.kt` NavHost | — | hours | Tab switch visually complete < 100 ms (target) | FrameTimingMetric P90 frame < 16.7 ms on tab switch (profile build) | Revert |
| P1-2 | Artwork at display size, WebP, Coil async (F-03) | `drawable-nodpi` assets, `Artwork.kt` | — | 1–2 d | No main-thread decode on tab entry | Perfetto: no `BitmapFactory` slice on main thread during tab switch | Revert assets |
| P1-3 | Stale-while-revalidate (F-04) | `core/data/cache/CachedReads.kt`, repositories, UI states | — | 2–3 d | Cached content in < 100 ms; network refresh in background | Unit tests; crowd values keep `as_of` label | Flag per repository |
| P1-4 | Credited photo in `QuietAlternative`; remove detail fan-out (F-05) | `crowds/quiet.py`, `crowds/schemas.py`, contract, `QuietNearbyViewModel.kt` | — | 1.5 d | Requests per cold tab open from up to 13 to 4 (corrected from 33) | Request counter test | Additive field; old clients unaffected |
| P1-5 | Reverse proxy: TLS, gzip > 1 KB, body limit, per-IP limits, per-request balancing (F-15, F-30, F-31) | Deployment config | P0-2 | 1 d | Smaller payloads, abuse limits | Payload size before/after; 413 on oversize | Remove directive |
| P1-6 | Profile and cut Quiet Nearby / explore CPU (F-08, F-18, F-23) | `quiet.py`, `discovery/service.py`, `core/deps.py` | — | 2–4 d | **Measure** (target ≥ 2× req/s per worker on cached mix) | Same responses (contract tests), bench before/after | Revert |
| P1-7 | Two workers + Redis rate limits (F-27) | Deployment, `ROVA_REDIS_URL` | P1-5 | hours | ≈ 2× capacity on 2 vCPU | Limits hold across workers (budget check script) | 1 worker |
| P1-8 | `ETag`/`Cache-Control` on catalogue reads (F-16) | `discovery/router.py` | — | 1 d | 304s on revisits | Header tests | Remove headers |
| P1-9 | Minimum observability + alerts (E.5) | Middleware, exporters, `pg_stat_statements` | — | 2–3 d | p50/p95/p99 visible | Dashboards show per-route latency | Disable endpoint |
| P1-10 | Read-only preference lookup (F-12); `hide_parameters=True` (DEF-09) | `users/service.py`, `core/db.py` | — | hours | One write less per read | Tests | Revert |

### P2 — Growth readiness

| ID | Task | Trigger / reason | Effort |
|---|---|---|---|
| P2-1 | Partial Quiet Nearby results under a server deadline (DEF-05) | Cold burst p95 near client timeout | 1–2 d |
| P2-2 | Visit intention + expected-arrivals + exposure-aware ranking (F-34, F-35, E.6) | Product requirement; needs founder approval and privacy review | 5–8 d |
| P2-3 | Crowd data supply decision (F-36) | DEF-06 | founder decision |
| P2-4 | Last-known/coarse location first, refine later (F-06) | UX | 1 d |
| P2-5 | Job timeouts, dead-job alert and purge (F-25) | Reliability | 0.5 d |
| P2-6 | Search EXPLAIN and tuning (F-17) | Search p95 unknown | 1 d |
| P2-7 | Offline Maps static thumbnails (F-07) | Tab entry jank | 1 d |
| P2-8 | Image supply-chain pinning and secret scanning in CI (F-32) | Security hygiene | 0.5 d |
| P2-9 | Android CI (DEF-16) with lint and unit tests | Regressions | 1 d |

### P3 — Future (only after the trigger fires)

| ID | Task | Trigger |
|---|---|---|
| P3-1 | CDN for geofence cells and map packages | Cell requests > 20 req/s sustained or egress > 100 GB/month |
| P3-2 | Separate DB host | See stage table |
| P3-3 | PgBouncer | > 1 API host or pool wait p95 > 5 ms |
| P3-4 | Partition `crowd_aggregates` | > 20 GB or purge > 60 s |
| P3-5 | Read replica for catalogue reads | DB CPU > 70 % after fixes |
| P3-6 | Routing-based feasibility (OSRM/Valhalla) | Itinerary feature approved |
| P3-7 | AI generation worker pool | Feature approved |

### Implementation order

P0-1 → P0-4 → P0-6 (measure the phone) → P1-1, P1-2, P1-3, P1-4 (client lag) → P1-6 (profile) → deployment bundle
P0-2 + P0-5 + P1-5 + P1-7 + P1-9 at B-07 → P0-3 with the contract 0.12.0 release (together with P1-4) → P2 items.

Parallelizable: Android tasks (P1-1/2/3) and backend tasks (P0-1, P0-4, P1-6) touch disjoint files. P1-4 and P0-3
share the contract and must be released together.

---

## I. Before-and-after comparison

"Measured" means recorded in the repository; everything else is expected and must be re-measured.

| Dimension | Current | Expected after P0–P1 | Basis |
|---|---|---|---|
| Common read latency (server, 1 client) | Cached state p95 6–8 ms; cache-only Quiet Nearby p95 149–167 ms (measured) | Similar or lower; Quiet Nearby lower after profiling | Measure |
| Latency at 10 clients / worker | State p95 184–189 ms; QN p95 283–308 ms (measured) | Unverified for 2 workers: they missed the targets at 10 clients (state 153–175 ms, Quiet Nearby 258–280 ms against 100 / 250 ms). Only 4 workers met them (30–50 / 242–247 ms) | Measured; CPU fixes not yet measured |
| Throughput per VM (2 vCPU) | ≈ 90–100 req/s crowd mix with 1 worker (measured) | ≈ 180–250 req/s with 2 workers + CPU fixes | Estimate |
| Connections during cold bursts | Up to 20 idle in transaction (measured) | Near 0 | Expected from F-09 |
| Requests per cold Quiet Nearby tab open | Up to 13 (inferred from code; corrected from 33) | 4 (explore + 3 pages), to be measured after client integration | Contract change |
| Payload size | Uncompressed except cells | gzip for > 1 KB | Measure |
| Mobile tab switch | Debug build, default fade, main-thread decode | Profile build, instant switch, async images | Measure on device |
| Cloud cost | $0 (nothing deployed) | ≈ $70/month hosting at launch (Plan B), BestTime per decision | Verified prices |
| Reliability | No timeouts, no backups, single process | Bounded failures, daily backups, rolling restarts | Design |
| Operational complexity | Minimal (nothing runs) | One VM, proxy, Redis, exporters | Small increase, no new paid service |
| Maintainability | Good (modular monolith, tests) | Unchanged structure | — |

---

## J. Final architectural verdict

**1. Ten highest-value improvements**
1. Measure lag on a release-like demo build with a baseline profile (P0-6) before any backend tuning for UX.
2. Remove the default tab cross-fade (P1-1).
3. Move tab artwork off the main thread and shrink it (P1-2).
4. Stale-while-revalidate in the Android cache (P1-3).
5. Credited photo in Quiet Nearby alternatives, removing the detail fan-out (P1-4).
6. Fix DEF-01 and release connections during single-flight waits, with DB timeouts (P0-1, P0-4).
7. Reverse proxy with correct client IP, gzip, body and per-IP limits (P0-2, P1-5).
8. Profile and cut Python CPU in Quiet Nearby/explore/detail (P1-6), then 2 workers + Redis (P1-7).
9. Backups with a tested restore before live data (P0-5).
10. Minimum metrics and alerts so the next decisions use p95/p99 instead of estimates (P1-9).

**2. Unnecessary sources of complexity.** The codebase is lean; the items below are complexity risks rather than
current waste.
1. Per-process limit state that silently weakens when workers are added (F-27).
2. Cross-process single-flight by polling PostgreSQL every 0.2 s (F-09); `LISTEN/NOTIFY` or a shorter, transaction-
   free poll is simpler to reason about.
3. Client-side photo enrichment that duplicates server data (F-05).
4. Two deployment plans maintained in parallel before either host exists. Keep the shared codebase; stop expanding
   Plan A templates until credits are confirmed.
5. Writes on read paths (`ensure_preferences`, F-12).

**3. First bottleneck as traffic grows**: API CPU in the single Python process (measured saturation at ≈ 90–100
req/s on the crowd mix), well before the database. For the product itself, the first limit is crowd-data coverage
(DEF-06).

**4. Most cost-effective architecture now**: one 2 vCPU / 16 GiB VM in `ap-south-1` with a reverse proxy, two
uvicorn workers, PostgreSQL/PostGIS, the job worker and Redis for limits; R2 for packages and media; EBS snapshots.
About $70/month at verified prices (Lightsail 8 GB at $44 if the on-host benchmark passes).

**5. Scaling strategy**: optimize code → use all vCPUs on the VM → scale the VM up → split the database onto its own
host → add API hosts behind a balancer and a CDN for public cacheable reads → replicas and partitioning only on
measured database saturation.

**6. Do not do yet**: Kubernetes, microservices, Kafka/RabbitMQ/Celery, Elasticsearch, Redis caching, read
replicas, PgBouncer, WebSockets/SSE, multi-region, managed AI infrastructure, a second API host.

**7. Information and measurements still required**
* A Perfetto trace and Macrobenchmark of tab switches on the Nothing Phone (3a), debug vs profile build.
* Mobile network RTT and payload sizes from India to the chosen region.
* `py-spy` profile of cache-only Quiet Nearby and explore.
* `EXPLAIN (ANALYZE, BUFFERS)` for search with short queries and for nearby at 25–50 km in dense cities.
* B-07 decision (host, region, managed vs self-managed DB) and the RPO/RTO the founder accepts.
* BestTime plan decision and launch venue set.
* Actual exchange rate, GST treatment and any credits.
* Real traffic shape after launch (peak-hour share, holiday multiplier) to replace the assumptions in G.1.

**8. Recommended order**: see section H, "Implementation order".
