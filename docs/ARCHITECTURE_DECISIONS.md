# Architecture decisions

Shared file. Kiro Cloud records backend ADRs (`ADR-B*`); Kiro Local records Android ADRs (`ADR-A*`) in its
own section. Append only. To supersede an ADR, add a new one that references it.

## Backend (Kiro Cloud)

### ADR-B001: Modular monolith on FastAPI + PostgreSQL/PostGIS
* **Decision**: One Python 3.12 FastAPI service. Domain packages under `backend/app/domains/` (auth, users,
  discovery, crowds, maps, engagement, notifications, support, billing, creators, admin). One worker process
  shares the code.
* **Why**: Small team and startup cost. Domain boundaries keep a later split possible without paying for
  microservices now.
* **Alternatives**: Microservices (rejected: operational cost); Django (rejected: async geospatial workload
  and Pydantic-first contract).

### ADR-B002: Code-first OpenAPI 3.1 with a committed, hashed contract
* **Decision**: Routes and Pydantic models generate the OpenAPI document. `scripts/export_openapi.py` writes
  `contracts/openapi.yaml` and `contracts/openapi.sha256`. A test fails if the committed contract differs
  from the code. `docs/backend/API_ROUTES.md` is generated the same way.
* **Why**: The contract can never drift from the implementation. Android pins `info.version` plus the hash.
* **Change policy**: Additive changes bump the minor version (`0.x.0`). Breaking changes bump the major version,
  are recorded in INTEGRATION_MATRIX.md, and are announced to Kiro Local before merge.

### ADR-B003: Geography type in metres, GiST indexes, trigram search
* **Decision**: `geography(POINT/POLYGON/MULTIPOLYGON, 4326)`. Radius queries use `ST_DWithin` and `ST_Distance`
  with GiST indexes. Name search uses `pg_trgm` GIN on `lower(name)`.
* **Why**: Correct distances anywhere without per-region projections, and index-backed queries
  (benchmark in TEST_REPORT.md).

### ADR-B004: Crowd data minimisation by construction
* **Decision**: Opted-in fixes are reduced at ingestion to (destination, window, per-day HMAC contributor hash).
  No coordinates or user id are stored. Raw rows live in a separate `sensitive` schema for 48 h. Published
  aggregates require k ≥ 5. Levels are relative to each place's own baseline. `unavailable` is a first-class status.
* **Why**: Privacy and honesty requirements. A sample of app users cannot support visitor counts.
  See CROWD_METHODOLOGY.md.

### ADR-B005: Postgres-backed durable job queue
* **Decision**: A `jobs` table with `FOR UPDATE SKIP LOCKED`, dedupe keys, exponential backoff and dead letters.
* **Why**: Durable and transactional with domain writes (outbox semantics) with no extra infrastructure.
  Revisit if throughput exceeds a few hundred jobs per second.

### ADR-B006: Redis optional
* **Decision**: Redis is used only for shared rate-limit counters when more than one API instance runs.
  Otherwise a bounded in-process store is used.
* **Why**: Avoids a paid dependency at launch. The trade-off is that limits are per process without Redis.

### ADR-B007: Sessions as short JWT + rotating opaque refresh tokens
* **Decision**: 15-min HS256 access JWT bound to a session id that is checked on every request. 60-day opaque
  refresh token, hashed at rest, single use, with reuse detection that revokes the session. Google ID tokens
  are single use.
* **Why**: Immediate logout and revocation, and protection against token replay.

### ADR-B008: Billing is state-based and server-authoritative
* **Decision**: Every client verify call and every RTDN re-fetches purchase state from the Google Play
  Developer API. Webhook message ids are stored once (replay). The obfuscated account id must equal the
  server-issued `billing_account_id`. Purchase tokens and order ids are unique. The billing event ledger is
  append-only.
* **Why**: Out-of-order notifications cannot regress state. Client flags, prices and expiry are never trusted.
  Token sharing between accounts is blocked.

### ADR-B009: Offline Plus proof = Ed25519 JWT
* **Decision**: `/entitlements` returns a JWT signed with EdDSA, valid for at most 7 days and never beyond paid
  access, verified on device with the published JWKS. See OFFLINE_ENTITLEMENTS.md.

### ADR-B010: PMTiles v3 packages delivered by signed, Range-capable URLs
* **Decision**: Offline packages are PMTiles v3 archives (MapLibre Android ≥ 11.8 reads `pmtiles://`), plus
  style, glyphs and sprites as separate assets with SHA-256 checksums. Storage is the local filesystem (dev)
  or S3-compatible presigned URLs (SigV4 implemented without boto3).
* **Why**: One file per region, resumable downloads, no tile server, and no public tile servers that forbid
  bulk offline use.

### ADR-B011: Local Awareness = community-contributed, place-scoped tips
* **Decision**: Scope taken from `ROVA_UI/local awareness/*`: categories Transport / Expenses / Food; title,
  body, location label, relative time, contributor avatar/name, photo, up/down votes; filtered by area. Posts
  need consent and a device fix within 5 km of the subject. They expire after 30 days and are hidden after
  3 flags.
* **Why**: The approved reference shows user-generated tips, not an official feed. The API labels coverage as
  `community_reports` and makes no live or official claim.

### ADR-B012: Business invariants enforced in the database
* **Decision**: Creator capacity (trigger with row lock), self-referral (trigger), append-only ledgers
  (trigger), points reversal must negate the original (trigger), and uniqueness for idempotency, referrals,
  purchases, webhook events and push deliveries.
* **Why**: Correct under concurrency and when data is written outside the API. Tested with 8 concurrent
  approvals against a capacity of 5.

### ADR-B013: Points ledger is per user; footprint points scope is configurable
* **Decision**: The ledger is keyed by user. Referral points go to the creator's user. Footprint points
  (1 per first location-verified footprint per destination, capped at 20 per day) go to active creators only
  by default (`ROVA_FOOTPRINT_POINTS_SCOPE=creators_only`).
* **Why**: The spec places points under the Creator Programme, while the FP Wallet mockup suggests every user
  earns them. Owner decision pending (BLOCKERS.md B-14). Switching scope needs no schema change.

### ADR-B014: Sandbox runtime without Docker
* **Decision**: The Kiro Cloud sandbox has no working Docker, so PostgreSQL 16 + PostGIS 3.4 are installed from
  conda-forge with micromamba and run by `scripts/with_local_pg.sh`. Docker Compose files are maintained for
  everyone else.
* **Why**: The requirement is real PostGIS tests, never SQLite.

## Android (Kiro Local)

Branch `android/initial`. Android ADRs are numbered `ADR-A*`. Lanes append within their number ranges:
A001–A099 platform, A100–A199 design/brand, A200–A299 contract/data, A300–A399 maps, A400–A499 demo, A500+ features.

### ADR-A001: Multi-module Gradle project with convention plugins
* **Decision**: `android/` = `app` + `core/*` + `feature/*` modules. Shared build logic lives in `build-logic`, which provides the
  convention plugins `rova.android.application`, `.library`, `.compose`, `.hilt`, `.feature` and `rova.root`.
* **Enforced at configuration time**:
  * A feature never depends on another feature.
  * `:core:testing` is only allowed in debug or test configurations.
  * `:core:demo` is only allowed in demo-flavour or test configurations (ADR-A013).
* **Why**: Lanes work in parallel with isolated module ownership.

### ADR-A002: AGP 9.5.3, Gradle 9.6.0, built-in Kotlin
* **Decision**: Use the latest stable AGP with built-in Kotlin.
* **How**: Build logic compiles only against the AGP API and applies the Kotlin, KSP and Hilt plugins by ID. Gradle 9.6 embeds Kotlin 2.3.21, which cannot read newer Kotlin plugin metadata.

### ADR-A003: compileSdk 37.2, targetSdk 36, minSdk 26
* **Context**: compileSdk/targetSdk 36 were approved "subject to compatibility verification".
* **Finding**: The current releases of Compose UI 1.13.1, lifecycle 2.11.1 and OkHttp 5.5.1 require compileSdk 37 or 37.1. `checkDebugAarMetadata` failed in 74 places.
* **Decision**: compileSdk 37, minor 2 (`android-37.2`, installed). targetSdk stays at the approved 36, so runtime behaviour is unchanged. minSdk is 26.

### ADR-A004: Kotlin 2.4.21, not 2.5.0
* **Finding**: Hilt 2.61 reads Kotlin metadata only up to 2.4 (`hiltJavaCompileDebug` failed on 2.5.0).
* **Decision**: Pin KGP, the Compose compiler and the serialization plugin to 2.4.21. Revisit when Dagger ships kotlin-metadata 2.5 support.

### ADR-A005: Build outputs outside OneDrive
* **Decision**: When the checkout path contains `OneDrive`, `rova.root` redirects build dirs to
  `%LOCALAPPDATA%\rova-android-build\<checkout-hash>\…`. Override with `-Prova.buildRoot`.

### ADR-A006: Domain models and repository interfaces published first
* **Decision**: `:core:model` holds domain types and `:core:data` holds repository interfaces. Session, entitlements, location and maps
  interfaces live in their core modules. Feature lanes build UI, state and tests against these immediately. Interfaces
  evolve with the canonical contract (ADR-A012).

### ADR-A007: Interim typography (PENDING_OWNER_APPROVAL)
* **Decision**: Font families are configurable. The interim choice is platform sans-serif plus platform monospace. No unapproved font is bundled.

### ADR-A008: Hand-written typed client verified against the pinned contract
* **Decision**: `:core:network` uses Retrofit services and kotlinx.serialization DTOs that mirror the pinned OpenAPI document.
* **Conformance tests**:
  * A JVM test parses the pinned YAML.
  * It fails if any service method, path or DTO property is missing from the contract.
* **Why not openapi-generator**: Its Kotlin 3.1 support is partial and its supporting files conflict with Retrofit 3 and kotlinx.serialization.

### ADR-A009: Offline map packages in a separate Room database owned by `:core:maps`

### ADR-A010: Brand and illustration placeholders are visible in debug and fail release checks
* **Decision**: Until approved masters exist (A-BRAND-01, A-ART-01/02), the app shows labelled placeholders.
* **Enforcement**: The release brand check fails while any placeholder is still in use.
* **Constraint**: No logo is traced, typed or generated.

### ADR-A011: Interim application ID `com.rova.app` (PENDING_OWNER_APPROVAL, A-RELEASE-01)

### ADR-A012: Canonical contract 0.2.0 replaces any Android draft
* **Date**: 2026-12-17.
* **Decision**: Android consumes `contracts/openapi.yaml` from Kiro Cloud only. The canonical version is 0.2.0, SHA-256
  `dbd8af62170e78a4be09e28af11a08a2df9034ccba2f8602fa0393f15750f640`, published on `backend/initial` and merged read-only into
  `android/initial`.
* **Pin**: The version and hash are pinned in `android/contract/CONTRACT_PIN`. `verifyContractPin` fails on any mismatch.
* **Draft**: The temporary Android draft planned before publication is discarded. It was never published, and no Android code depends on it.
* **Ownership**: Android never edits `contracts/`, `backend/` or `docs/backend/`.

### ADR-A013: Strictly separated DEMO and LIVE modes
* **Context**: The owner wants to test the complete product through a demo APK before any live testing. The two modes must use identical API contracts, separate databases and no demo leakage into release builds.
* **Decision**: The app module has product-flavour dimension `mode` with two flavours.
  * `demo` (default):
    * `applicationIdSuffix .demo`, launcher label "ROVA Demo".
    * Only the `debug` build type is allowed. `demoStaging` and `demoRelease` are disabled.
  * `live`:
    * Real implementations only.
    * Builds as `liveDebug`, `liveStaging` and `liveRelease`.
* **Identical contract**:
  * Demo mode runs the same Retrofit client, DTOs, repositories, caches and UI as live.
  * Only the transport differs. An in-app **demo backend**, an OkHttp interceptor in `:core:demo`, answers requests to the reserved host `https://demo.rova.invalid`. It returns responses that conform to the canonical contract, backed by a seeded demo database.
  * Demo responses are validated against the contract schemas in tests.
  * If the interceptor were absent, the `.invalid` host can never resolve, so demo traffic can never reach a real server.
* **Environment-specific bindings**:
  * These live only in `app/src/demo` and `app/src/live` Hilt modules:
    * API base URL
    * environment interceptors
    * Google ID-token provider (Credential Manager in live, demo test accounts in demo)
    * billing channel (Google Play in live, a clearly labelled simulated purchase in demo)
    * location provider (device location in live; in demo, a simulated Goa location that can be switched to device location)
    * demo controls (reset)
  * Shared code sees only interfaces.
* **Separate databases**:
  * Demo and live have different application IDs, so their app databases, preferences, tokens and offline packages live in separate Android sandboxes.
  * The demo backend has its own seeded database, `rova-demo-backend.db`.
* **Release safety**:
  * No `demo*Release` variant exists.
  * `:core:demo` can only be added to demo configurations, enforced by the module-graph rule.
  * A release APK scan fails if demo classes or demo seed assets are present.
* **Visibility**: The demo UI permanently shows "DEMO · simulated data". Simulated purchases say no payment is taken.

### ADR-A014: Demo map packages are real PMTiles extracts
* **Decision**: Demo offline regions use real Protomaps (OSM, ODbL) PMTiles extracts produced by `android/devtools/maps`. They are bundled uncompressed into the demo APK and served by the demo backend through the contract's
  `GET /api/v1/maps/regions/{id}/manifest` and Range-capable `GET /api/v1/maps/files/{token}`.
* **Real code paths**: The downloader, resume, SHA-256 verification, atomic install and offline rendering are the real code, unchanged.
* **Optional network source**: Setting `rova.demo.mapServerUrl` makes demo manifests point at the local dev map server, so downloads cross the network.

### ADR-A300: Offline packages are PMTiles v3 rendered with `pmtiles://file://`
* **Date**: 2026-12-17. Lane D.
* **Decision**: An installed package is `files/offline_maps/<regionId>/<version>/tiles.pmtiles`. RovaMap renders it with a generated style whose vector source URL is `pmtiles://file://<absolute path>`. MapLibre's own offline database (`OfflineManager`) is not used.
* **Verified**: MapLibre Android documents `pmtiles://https://`, `pmtiles://file://` and (13.7.1+) `pmtiles://asset://` for any source type; the 13.8.0 AAR contains `PMTilesFileSource`, and `HttpRequestImpl` sends `Range` headers, so remote archives also work over HTTP(S) through OkHttp (`docs/android/research/TERRAIN_RENDERER.md`).
* **Why**: Matches ADR-B010 (one file per region, no tile server), keeps the verified file byte-identical to the server's SHA-256, and renders with no network request.

### ADR-A301: Contract manifests in `core/maps`; offline style rewrite
* **Decision**: `OfflinePackageManifest` (in `core/maps`) mirrors contract 0.2.0 `PackageManifest`: package kind, integer version, format `pmtiles` v3, min client schema, total size, attribution and licence, offline policy and every asset (`tiles`, `style`, `glyphs`, `sprite`) with URL, expiry, size, SHA-256 and `details.path`. `ContractManifestJson` maps the wire JSON; `ManifestValidation` rejects unsupported formats, missing or duplicate tiles, bad checksums, size mismatches, non-HTTP(S) URLs and unsafe paths before anything is stored.
* **Style**: `OfflineStyleWriter` rewrites the package's `style.json` if present, otherwise the bundled ROVA template: tile sources → the local archive, glyphs/sprite → package files or the APK's bundled glyph subset and sprite, remote sources dropped, attribution set from the manifest. Without any glyphs, text layers are removed instead of failing (A-MAP-03).
* **Why**: `core/model` `MapRegionManifest` has a single URL and cannot express the contract (A-MAP-02).

### ADR-A302: Download engine
* **Decision**: One WorkManager unique job per region (`offline-map-<regionId>`, `ExistingWorkPolicy.KEEP`, network + storage-not-low constraints, exponential backoff, at most 6 attempts) runs `PackageDownloader` as a foreground `dataSync` job. Files stream into `.staging/<regionId>/<version>/*.part` with `Range: bytes=<n>-` resume; SHA-256 is computed while writing (existing partial bytes are hashed once on resume); after every asset matches, the staging directory is renamed to the install directory in one step. A per-package mutex keeps a cancelled worker and its replacement apart. Recovery on start re-enqueues interrupted rows and sweeps orphaned directories.
* **States**: QUEUED → DOWNLOADING → VERIFYING → INSTALLED; PAUSED, FAILED (`checksum_mismatch`, `insufficient_storage`, `url_expired`, `manifest_refresh_unavailable`, `manifest_changed`, `not_found`, `server_<code>`), UPDATE_AVAILABLE. Transitions are conditional SQL updates, so a pause is never overwritten by a failing transfer.
* **Why**: Survives process death, never installs unverified bytes and reports only real bytes.

### ADR-A303: Expired signed URLs go through an injected manifest source
* **Decision**: `PackageDownloader` refreshes URLs through `OfflineManifestSource` (optional Hilt binding, implemented by the data layer) when `url_expires_at` has passed or the server answers 401/403/410. It keeps the byte offset and matches assets by SHA-256 and install path; a different package version fails with `manifest_changed`. `core/maps` never calls Retrofit.

### ADR-A304: One maps OkHttpClient with environment interceptors last
* **Decision**: `@MapsHttpClient OkHttpClient` = timeouts + `User-Agent: ROVA-Android/<version>` + every `@EnvironmentInterceptors` interceptor added last. The package downloader uses it, and `MapLibreSetup` installs it with `HttpRequestUtil.setOkHttpClient(Call.Factory)` (present in the 13.8.0 AAR) before the first MapView. In DEMO the demo interceptor answers `https://demo.rova.invalid/...` styles, PMTiles range reads, glyphs and package files; in LIVE the set is empty.
* **Follow-up**: Switch to Lane C's `@BaseOkHttpClient` when it lands (TODO in `MapsHttp.kt`).

### ADR-A305: RovaMap hosts one MapView in TextureView mode behind a test seam
* **Decision**: `RovaMap` creates the MapLibre `MapView` once inside `AndroidView` and forwards the lifecycle (start/resume/pause/stop, destroy on release, low memory). Style, content and clip changes are applied to the same view; states are drawn on top. TextureView mode makes Compose clipping (the organic outline) and overlays apply to the map. The built-in attribution button is replaced by always-visible attribution text. A `MapHostFactory` seam lets Robolectric tests replace the native map.
* **Trade-off**: TextureView costs some performance compared with SurfaceView; accepted for correct clipping.

### ADR-A306: LIVE has no implicit development style
* **Decision**: `MapSource.ConfiguredOnline` uses only `AppConfig.mapStyleUrl` (DEMO: `DemoEnvironment.MAP_STYLE_URL`; LIVE: `rova.maps.styleUrl`). Without it RovaMap shows "Map not configured". The dev map server is used only when configured explicitly (`rova.maps.styleUrl` or `rova.demo.mapServerUrl`).

### ADR-A307: Device location and permission state machine
* **Decision**: `:core:location` binds only `@DeviceLocation LocationProvider` = `DeviceLocationProvider`: fused location first (at most 60 % of the timeout), then the platform LocationManager (GPS, then network) within the same overall timeout; `SecurityException` maps to `PermissionMissing`. Foreground only: no background location, no device scanning, coordinates never logged. `AndroidLocationPermissionController` derives NotAsked, Granted(precise), Denied, PermanentlyDenied and Revoked from the system grant plus four persisted flags (`rova_location_permission`); the first denial without rationale is treated as a dismissed dialog, a repeated one as permanent.
* **Wiring**: LIVE binds the unqualified `LocationProvider` to `@DeviceLocation` in `app/src/live`; DEMO binds it in `:core:demo`.

### ADR-A308: 3D terrain is not available in MapLibre Native 13.8.0
* **Finding**: The style spec marks `terrain` unsupported on MapLibre Native Android (#252, open); the 13.8.0 AAR has no terrain API (javap + native string scan).
* **Recommendation for Task 25**: MapLibre GL JS (BSD-3-Clause) in a WebView with bundled assets and a Range-capable `WebViewAssetLoader` path handler for installed terrain packages; native hillshade as the labelled fallback. Mapbox v11 and ArcGIS are proprietary and paid and would need owner approval. Not implemented.

### ADR-A309: Development map stack from open data, gitignored
* **Decision**: `android/devtools/maps` downloads pinned tools and assets, extracts real regional PMTiles from a pinned Protomaps daily build (`pmtiles extract`, permitted by Protomaps' download documentation), generates contract 0.2.0 region, detail and manifest responses with real sizes and SHA-256, and serves them with Range and expiring URLs. All outputs stay in gitignored `devtools/maps/data` and `devtools/maps/tools`. Debug builds of `:core:maps` bundle the generated glyph subset and sprite as assets.
