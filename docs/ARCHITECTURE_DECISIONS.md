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

### ADR-B004: Crowd data minimisation by construction _(consent rule superseded by ADR-B020)_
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

### ADR-A200: Domain models and interfaces follow canonical contract 0.2.0 (Lane C-contract)
* **Date**: 2026-12-17. Supersedes the draft-based parts of ADR-A006.
* **Decision**: `:core:model` and `:core:data` express the canonical contract faithfully. Types other lanes already use keep their names and gain only defaulted fields: `CrowdLevel`, `CrowdClassification`, `CrowdCondition`, `MapRegion`, `MapRegionManifest`, `OfflinePackage`, `CrowdHeatCell`, `Freshness` and `UserPreferencesRepository`.
* **Replaced**: Where the contract models something different, the types are replaced: Local Awareness tips, footprints, creator drafts and referrals, notification types and preferences. No lane branch used them yet.
* **No invented values**: Fields with no contract source stay null and are documented, for example `occupancyPercent`, `travelMinutes` and `referralLink`.
* **Record**: Every change and its affected lanes are listed in `docs/android/CONTRACT_COORDINATION.md` ("Android interface changes").

### ADR-A201: `verifyContractPin` checks the canonical contract only
* **Decision**: The task in `build-logic` reads `../contracts/openapi.yaml`.
* **Checks**: The pin must name `source=../contracts/openapi.yaml`, and `info.version` and the SHA-256 must match. The hash is computed over CRLF→LF normalised bytes, so `core.autocrlf=true` checkouts match `contracts/openapi.sha256`.
* **Wiring**: The task is part of `check` and runs before every `:core:network` unit test. The Android draft fallback and `android/contract/spectral.yaml` are removed.

### ADR-A202: Retrofit layout: one service per domain, operationId names, absolute paths
* **Services**: 13 interfaces cover the 65 app-facing operations. Function names are the contract `operationId`s.
* **Paths and base URL**: Paths are absolute (`/api/v1/...`) and copied from the contract, so the base URL is the host root. DEMO always uses `https://demo.rova.invalid/`.
* **Calls**: Every method returns `Response<T>` and goes through `safeApiCall`. Optional query parameters are nullable, so null omits them.
* **Not configured**: Without a valid base URL, `RovaRetrofit` returns a proxy that fails with `NotConfigured("api")` before any request.

### ADR-A203: DTO conventions mirror the schema exactly
* **Names**: The class `@SerialName` is the schema name, and property `@SerialName`s are the contract names.
* **Required and nullable**: A required property has no Kotlin default; an optional one has a default. Nullability follows `anyOf [T, null]`.
* **Raw values**: Timestamps stay strings until the mapper parses them. Free-form objects are `JsonObject`.
* **`RovaJson`**: `ignoreUnknownKeys`, `explicitNulls = true`, `encodeDefaults = false` (optional request fields left at their default use the server default), `coerceInputValues = false`.
* **Why**: The conformance test can then compare descriptors with schemas mechanically, and missing required data fails loudly instead of defaulting.

### ADR-A204: Unknown enum values decode to `UNKNOWN`
* **Decision**: Each contract enum is a Kotlin `WireEnum` with a custom string serializer, with no ENUM descriptor, so the library never coerces values. Unknown wire values become `UNKNOWN`, and encoding `UNKNOWN` throws.
* **Mappers**: They neutralise `UNKNOWN`: crowd → unavailable, tier → free, visibility → private, application status → pending, and list items are dropped.
* **Conformance**: A registry lets the conformance test compare every enum's values with the contract.
* **Why**: An additive minor contract version must not break older apps.

### ADR-A205: `@BaseOkHttpClient` with environment interceptors last
* **Base client**: `@BaseOkHttpClient` has the application interceptors User-Agent → X-Request-ID → Idempotency-Key → `@EnvironmentInterceptors`, plus the DEBUG redacting logger as a network interceptor. It carries no token.
* **API client**: Derived with `newBuilder()`. `AuthInterceptor` is inserted before the environment interceptors, and the refresh authenticator is added.
* **Auth client**: Derived as well, with no auth and its own `Dispatcher`.
* **Other modules**: They derive from the base client.
* **Why**: The DEMO backend sees exactly the headers a live server sees, and one connection pool is shared.

### ADR-A206: Single-flight refresh shared by the authenticator and the auth interceptor
* **Decision**: `TokenRefreshCoordinator` serialises 401 handling with a `Mutex`. Requests that waited reuse the new token, so concurrent 401s cause one refresh. This also avoids `refresh_token_reused`.
* **Rules**: Only `token_expired` (or a code-less 401) refreshes. Other codes, a failed refresh or a rejected retry call `onSessionRevoked()` once (AUTHENTICATION.md client rules).
* **DEMO 401s**: The DEMO backend answers in an application interceptor, so OkHttp's `Authenticator` never sees its 401s. `AuthInterceptor` applies the same coordinator to 401s that have no `networkResponse`.

### ADR-A207: Idempotency keys only where the contract declares them
* **Which calls**: `@Idempotent` marks the five operations with an `Idempotency-Key` header parameter. An application interceptor adds a UUID once per logical call, so OkHttp retries and the 401 retry reuse it.
* **Queued mutations**: An explicit key from a pending mutation is never replaced.
* **Other mutations**: They get no key. Wishlist `PUT`/`DELETE` are idempotent by design.

### ADR-A208: Client-sent request IDs
* **Decision**: Each call sends `X-Request-ID` (UUID, shared by its retries), as API_ROUTES.md allows. `RequestIdTracker` records the echoed header for support screens.
* **Errors**: Error results carry `request_id` from the body, with the header as the fallback.

### ADR-A209: Error mapping into the existing `RovaError`
* **Mapping**:
  * 400/409/422 → `Validation`, now with defaulted `code`, `requestId` and `httpStatus`.
  * 401 → `SessionExpired`, except the sign-in `id_token` codes → `Forbidden`.
  * 403 → `Forbidden(code)` and 404 → `NotFound`.
  * 429 → `RateLimited(Retry-After)`.
  * 503 `<dependency>_not_configured` → `NotConfigured("<dependency>")`, and `creator_terms_not_published` → `NotConfigured("creator_terms")`.
  * Other statuses → `Server`.
* **Why no new subtype**: Lane A owns `RovaError` and other lanes may have exhaustive `when`s. Adding defaulted properties is source-compatible; adding a subtype is not.

### ADR-A210: Three-state PATCH fields
* **Context**: The backend applies PATCH bodies with `exclude_unset`, so an explicit `null` clears a value (`travel_theme`, `review`, quiet hours).
* **Decision**: PATCH DTOs use `PatchField` (`Absent`, `Value(null)`, `Value(x)`). Because `RovaJson` does not encode defaults, `Absent` is never sent.

### ADR-A211: Crowd data is mapped without inventing values
* **Decision**: A null crowd object, an `unavailable` status and an unknown status all become `CrowdCondition.Unavailable` with the server's reason, never low. Requested ids missing from `/crowds/conditions` are unavailable.
* **Numbers**: `occupancyPercent` is always null because the contract has no denominator. `estimatedVisitors` is kept for `observed` data only.
* **Quiet Nearby**: Unverified alternatives never carry a "less crowded" reason.

### ADR-A212: Conformance from the YAML; schema-generated samples replace missing examples
* **Conformance**: `ContractConformanceTest` parses the pinned YAML with SnakeYAML. It checks every Retrofit method's verb and path, its path, query and header parameters, its operationId, `@Idempotent`, client choice, and request/response DTOs. For every reachable schema it checks property names, required versus default, nullability, types, `$ref`s and enum values. It also lists any app-facing operation without a method.
* **Examples**: Contract 0.2.0 has no `example`s. `ResponseDecodingTest` decodes any examples the contract gains, plus FULL and MINIMAL instances generated from every response schema, and runs the production mappers on them.

### ADR-A213: Location parameters in requests
* **Discovery queries**: Device coordinates are rounded to 3 decimals (about 110 m). A manual area sends `place_id` where the operation accepts it, otherwise its centre.
* **Verification payloads**: Footprint, tip and crowd observation payloads are sent unrounded because the server verifies presence with them and does not store them. They are never logged.
* **No location**: `AreaSelection.None` sends nothing and returns `location_required`.

### ADR-A270: Read-through cache; offline copies are returned as stale `Success`
* **Date**: 2026-12-17 (Lane C-impl).
* **Decision**: Repositories read through `CacheStore` (`CachedReads` in `:core:data`). The response DTO is stored as JSON with the server `as_of` and `stale_after` (or `generated_at + max_age_seconds`) and mapped again on every read, so a mapper fix also applies to cached data.
* **Failures**: `Offline`, HTTP 5xx and `RateLimited` return the cached copy as `DataResult.Success` when one exists. Its `Freshness` keeps the server `as_of` (or the fetch time when the server sent none) and has a `validUntil` no later than the fetch time, so the screen always renders an offline copy as stale with its "as of" time. Without a copy the failure is returned unchanged, so `RovaError.Offline.toUiState()` gives `UiState.Offline()`. `NotFound` and `Forbidden` delete the copy (gone, or no longer entitled). Other failures never use the cache.
* **Flows**: `observeDestination`, `observeAlertSubscriptions` and `observeProfile` emit the cached copy first. When a refresh fails offline they emit the copy again as served-offline, so a ViewModel can keep the data and show `UiState.Offline(cached)`.
* **No new result type**: `DataResult`, `UiState` and `core/ui` `toUiState` already cover both cases (stale content, offline without data). A `CachedResult` type would have needed new methods on every interface.
* **Limits**: A payload that no longer decodes is a miss and is deleted. A DTO holding an `UNKNOWN` enum value cannot be re-encoded and is returned without being cached. Live crowd data (conditions, heatmap, predictions, Quiet Nearby) and signed manifests are never cached.

### ADR-A271: Location-derived results are cached without the device position
* **Decision**: Results for a manual area are keyed by the server place id (`explore/place/<id>`). Results for the device location use the fixed key `device` (`explore/device`). Before caching, the echoed `origin` and every `distance_m` are removed, because distances from several known places would reveal where the user was. Queries keyed only by coordinates (`GET /destinations`, region search by bbox, Quiet Nearby by position) are not cached. Search queries are hashed (SHA-256) into the key.
* **Why**: The cache rule "no device coordinates in any table" (`LOCAL_DATA_AND_CACHING.md`) also covers values derived from them.

### ADR-A272: Single-item reads the contract lacks come from loaded and cached pages
* **Decision**: `LocalAwarenessRepository.tip` (CC-21) and `FootprintRepository.communityFootprint` (CC-22) look in an in-memory index of loaded items (LRU, 500), then in the cached first pages (`CacheStore.entries(prefix)`, new), otherwise return `NotFound`. Expired tips are `NotFound`. Deleting a tip or footprint drops it from the index and the cached feeds.

### ADR-A273: `DataCleanup` for the session cleanup hook
* **Decision**: `:core:data` exposes `DataCleanup` with `suspend fun onSignedOut()` and `suspend fun onAccountDeleted()`. Lane C-session's multibound hook in `:core:session` calls it; the coordinator wires it at integration.
* **Sign-out**: cancels the background sync and clears every cached document, the wishlist, queued mutations, notifications, sync state and in-memory indexes. Preferences and offline map packages stay.
* **Account deletion**: the same, plus `UserPreferencesRepository.clearAll()` and `OfflineRegionManager.delete` for every package.
* **Robustness**: every step runs even if an earlier one fails; the first failure is rethrown at the end.

### ADR-A274: Offline-first wishlist with per-target queued mutations
* **Decision**: `observeWishlist` and `observeIsWishlisted` read `wishlist_items` only. `add` and `remove` update the row and queue one `pending_mutations` row per destination (`wishlist.save` or `wishlist.remove` plus an idempotency key) in one transaction. A changed intent replaces the row with a new key; the same intent keeps its key. Completion is compare-and-set on the key, so the reply to an older intent never clears a newer one.
* **Sync**: `sync()` replays the queue (`PUT` / `DELETE /wishlist/{id}`), then pulls `GET /wishlist?since=<sync_token>` (all pages) and applies saves and tombstones. Rows with a local intent win until they are replayed. Without a token, or when the server rejects the token with a validation error, a full list replaces the synced rows.
* **Failures**: 404 and 400/409/422 drop the intent (a `DELETE` 404 counts as done). Transient failures keep the row and its key and stop the sync. After 10 attempts an `Unknown` or `Forbidden` reply drops the intent so the queue cannot block forever; the next pull restores the server state.
* **Idempotency key**: contract 0.2.0 declares no `Idempotency-Key` on the wishlist operations (ADR-A207), so the key identifies the queued intent locally and is not sent. `PUT` and `DELETE` are idempotent by design.
* **Session**: signed out, `add` and `remove` fail with `SessionExpired` and record nothing, so one account's saves never reach another account.

### ADR-A275: Background sync through WorkManager; no `:core:session` dependency
* **Decision**: `UserDataSyncWorker` (unique work `rova-user-data-sync`, `REPLACE`, `NetworkType.CONNECTED`, exponential backoff from 30 s, at most 8 runs) calls `DataSync.syncNow()`: the wishlist replay and pull, then queued notification read receipts. Dependencies come from a Hilt entry point, as in `:core:maps`.
* **Triggers**: every local wishlist change; `DataSync.start()` (app start: a sync when signed in, then one on every offline-to-online transition), also started the first time the wishlist is observed; `DataSync.onSignedIn()` (session hook). Logout cancels the work.
* **Signed-in check**: `:core:data` asks `AuthTokenSource` (bound by `:core:session`) whether an access token exists. It does not depend on `:core:session`, which may depend on `:core:data`.

### ADR-A276: `rova-cache.db` schema version 2 with a migration
* **Decision**: Version 2 adds wishlist display columns (category, label, country, hidden-gem flag, thumbnail, photo author), rebuilds `pending_mutations` with a unique `target_key`, adds `notifications.payload_json` and a `sync_state` key-value table (wishlist `sync_token`, inbox `unread_count` and fetch time). `MIGRATION_1_2` keeps existing rows; `RovaCacheMigrationTest` checks it with `MigrationTestHelper` and the exported `2.json`.
* **Why not keep version 1**: no release exists, but the demo and live debug APKs built from `android/initial` already create the version 1 schema, and Room refuses to open a changed schema under the same version. A migration costs little and keeps any such install working.

### ADR-A277: Notification inbox in Room with server unread count
* **Decision**: `inbox` replays queued read receipts first, then merges the server page into `notifications`. Offline, the first page comes from Room with a stale `Freshness` (as of the last fetch). `observeUnreadCount` is the server `unread_count` of the latest response minus reads made on the device that the server has not received; before the first response it is the local unread count. `markRead` records the read locally; a transient failure leaves it queued and the call succeeds. `markAllRead` needs the network. Rows older than 90 days are pruned.

### ADR-A278: `:core:data` binds `OfflineManifestSource`
* **Decision**: `ApiOfflineManifestSource` fills `:core:maps`' `@BindsOptionalOf OfflineManifestSource`. Each call requests `GET /maps/regions/{id}/manifest`, so the downloader gets new signed URLs when the old ones expired. Manifests are never cached or logged.
* **Mapping**: `PackageManifestDto` maps directly to `OfflinePackageManifest`. An unknown package kind, tile type or tile encoding fails the call (`RovaError.Unknown`); an unknown entitlement is treated as Plus and an unknown entitlement check as `offline_entitlement_proof`; assets of an unknown role are skipped. `:core:data` gains a `:core:maps` dependency (core to core).

### ADR-A279: Profile from the cached `/me`; consent copy is revoked first
* **Decision**: `observeProfile` reads the cached `/me` (`profile/me`), refreshed by every call that returns `Me`. `syncPreferences` sends `travel_theme` and `appearance` only. For `location_contribution`, a revocation clears the local DataStore flag before the request (privacy first, also offline) and a grant sets it only after the server accepted it. `exportData` is never cached. `deleteAccount` drops the profile copy; the full wipe is `DataCleanup.onAccountDeleted` through the session hook.

### ADR-A280: Purchases never grant locally; inputs are checked before requests
* **Decision**: `PurchaseRepository.verify` returns the server's verification and changes nothing locally; refreshing `PlusGate` is the caller's job. Plans are cached per market for display only. Idempotency keys passed by callers must be 8 to 128 printable ASCII characters (API_ROUTES.md) and are checked before any request, as are referral codes, policy versions, push tokens and the push provider (`fcm` only).

### ADR-A281: Crowd contributions are minimised on the device
* **Decision**: `CrowdContributionRepository.submit` sends nothing without the local `location_contribution` flag or a session. Fixes older than 10 minutes are dropped on the device, and larger sets are split into batches of 20. The receipt's `discarded` counts both the fixes dropped on the device and those the server discarded.

### ADR-A100: Proposed palettes come from a token file; Beach light is compiled in
* **Date**: 2026-12-17 (Lane B).
* **Context**: Beach light is approved. Mountain (Misty Pine) and both dark palettes are proposals pending the owner (A-BRAND-02), so changing them must not need a code change.
* **Decision**:
  * `core/designsystem/src/main/assets/theme/tokens.json` (schema version 1) holds `beach_dark`, `mountain_light` and `mountain_dark` with an `approval` field (`PROPOSED_PENDING_APPROVAL`, or `APPROVED` only together with `approvedBy` and `approvedOn`) and a `source`.
  * `RovaTokenParser` validates every role and colour format, rejects a palette that fails the contrast rules (ADR-A101) and keeps the fallback for anything invalid, with a warning. `RovaTokenSource` reads the asset once per process; `rememberRovaThemeTokens()` feeds `RovaTheme(tokens = ...)`.
  * The fallback constants in `RovaPalettes` equal the shipped file (a unit test fails on drift).
  * Beach light is never read from the file; an entry for it is ignored with a warning.
  * The app can override the file by shipping its own `assets/theme/tokens.json` (app assets win the merge).
  * The debug catalog shows each palette's approval, source and origin (file or built-in).
* **Why**: Owner approval becomes a reviewed one-file change; an invalid or unreadable file can never ship unreadable text.

### ADR-A101: Contrast verified for all four palettes; Beach body accent text routes to #A9433E
* **Decision**: `RovaContrastRules` encodes the requirements and `ContrastTest` checks them for all four palettes: text roles (`textPrimary`, `textSecondary`, `textAccent`) ≥ 4.5:1 on every surface; `onPrimary` on `primaryStrong` ≥ 4.5:1; `primary`/`primaryStrong` and the semantic colours ≥ 3:1; text on the photo scrim ≥ 4.5:1 over a white photo.
* **Finding**: Approved Burnt Terracotta #BD623E is 3.82:1 on Warm Ivory #FAF3E7 and white on it is 4.22:1, so it fails body text. The approved value is unchanged; it stays the colour for the brand symbol, icons, large text and graphics. Body-size accent text uses `textAccent` = deep terracotta #A9433E (5.35:1), and filled buttons use `primaryStrong` = #A9433E with white text (5.90:1).
* **Proposed tokens**: All three proposed palettes passed as drafted; no adjustment was needed.
* **Semantic colours**: One light and one dark set, selected by appearance only, identical for Beach and Mountain. Always paired with text or an icon.

### ADR-A102: Roborazzi screenshot goldens are committed
* **Decision**: Robolectric (native graphics, SDK 36, 360 dp mdpi) plus Roborazzi. Goldens live in `core/designsystem/src/test/screenshots` (Beach/Mountain × light/dark × font scale 1.0 and 2.0, four component groups each) and `core/brand/src/test/screenshots` (four palettes).
* **Commands**: record with `:core:<module>:recordRoborazziDebug`, check with `:core:<module>:verifyRoborazziDebug`. Goldens use reduced motion so they are deterministic.
* **Placement**: The design-system screenshot test renders the debug catalog, so it lives in `src/testDebug`.

### ADR-A103: One-file drop-in for brand geometry
* **Decision**: `RovaBrandPaths.kt` is the only place that holds brand geometry, and it is replaced as a whole file when the masters arrive: viewport and path data copied verbatim from the approved SVGs, plus optional lockup spacing and clear-space ratios. `RovaBrandGeometry.toImageVector()` builds an `ImageVector` with the master viewport, an aspect-preserving default size and no auto-mirroring; components draw it with `ContentScale.Fit` at `height × aspectRatio`.
* **Until then**: `symbol` and `wordmark` are null and every component renders a labelled placeholder in a reserved box (1:1 symbol, 4:1 wordmark; layout reservations, not geometry). Nothing is typed, traced or guessed.
* **Treatments**: Auto (light: `primary` symbol, `textPrimary` wordmark, which is terracotta + espresso on Beach; dark: reversed in `textPrimary`) and Reversed (`onScrim`) for photos and dark artwork. Geometry never changes.
* **Layout**: Clear space (interim ¼ of the height) is reserved inside the component. When the wordmark or lockup does not fit, the symbol is shown instead of squeezing it.
* **Accessibility**: Decorative by default. `decorative = false` gives one image node labelled "ROVA" (or "ROVA Plus"). The "Plus" label is sized from the lockup height because it is part of the logotype; the accessible name carries the text.

### ADR-A104: Release gate for brand placeholders
* **Decision**: `:core:brand:verifyBrandAssets` (task class in `build-logic/.../brand/`) fails, with a message naming A-BRAND-01 and the fix, while any of these hold: `core/brand/brand-masters.properties` is missing or not `approved=true` with `approvedBy`, `approvedOn` and `source`; `RovaBrandPaths.kt` still contains the placeholder marker; `app/src/*/res/drawable*/ic_launcher_placeholder*` exists; or an adaptive launcher icon references it.
* **Wiring**: `:core:brand:preReleaseBuild` depends on it, so every release compile of the brand module fails. Debug variants never run it.
* **Consequence**: `liveStaging` consumes release library variants (`matchingFallbacks`), so staging app builds are blocked too until A-BRAND-01 is resolved.
* **Testing**: The rules are a JDK-only file (`BrandAssetRules.kt`) compiled into build-logic and into the `:core:brand` unit tests, so the tested logic is the gating logic.

### ADR-A105: Points badge uses the semantic success colour
* **Decision**: `RovaPointsBadge` ("+1", "+10") uses `semantic.success` with `onSuccess` text, the same in both themes, matching the green badge in the Explore reference. It shows only the server-reported value, with the sign and number as text and an accessible "N points" description.

### ADR-A106: Reduced motion follows the system animator duration scale
* **Decision**: `rememberReducedMotion()` is true when `Settings.Global.ANIMATOR_DURATION_SCALE` is 0 ("Remove animations") and observes changes while the app runs. `RovaTheme` uses it by default; `RovaMotion.spec()` returns `snap()` and `durationMillis()` returns 0 under reduced motion. Design-system components use these, the skeleton pulse does not start, and `RovaStateView` shows a static icon instead of a spinner. Feature animations (onboarding scenes, logo fades) must use `RovaTheme.motion` too.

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

### ADR-A400: The demo backend is an in-process interceptor that serves every app-facing operation
* **Date**: 2026-12-17 (Lane Demo, D1).
* **Decision**: `:core:demo` contributes `DemoBackendInterceptor` with `@Binds @IntoSet @EnvironmentInterceptors`.
  * It answers every request to `demo.rova.invalid` in-process and passes other hosts through.
  * It implements all app-facing operations of contract 0.2.0 (every `/api/v1/**` except `/internal/**`, `/billing/webhooks/**` and `/ingest/**`), plus static `/demo-assets/**`.
* **Why**: Demo and live run the same Retrofit client, DTOs, caches and UI. Only the transport differs (ADR-A013). The reserved `.invalid` host can never leak demo traffic to a real server.
* **Alternatives**:
  * A local HTTP server (MockWebServer) on device: rejected because of the extra port, lifecycle and cleartext configuration.
  * Fake repositories: rejected because they bypass the network layer and the contract.

### ADR-A401: Router, one handler per contract tag, explicit-null wire models
* **Decision**: A route table maps (method, path template) to handlers: auth, profile, explore, local-awareness, crowds, offline-maps, wishlist-footprints, notifications, support, subscriptions, creators, and demo assets.
  * Responses are kotlinx.serialization data classes with `JsonNamingStrategy.SnakeCase`, `explicitNulls` and `encodeDefaults`, so absent data is `null` and never omitted.
  * Requests are parsed as `JsonObject` with a validator that reproduces the backend's 422 `validation_failed` and `field_errors`, including presence-sensitive PATCH semantics.
  * The error envelope, `X-Request-ID`, opaque cursors, freshness and `Idempotency-Key` replay follow `backend/app/core`.
  * Business rules are ported from the backend modules: Quiet Nearby ranking, entitlement view and Trip Pass stacking, referral conversion, footprint points, consent side effects and account deletion.
  * API calls get a deterministic 80–250 ms latency (`DemoBackendConfig`); tests switch it off.
  * All API calls run under one lock. Static assets and map files are streamed outside it.

### ADR-A402: Separate seeded Room database with versioned, relative-time seeds
* **Decision**: The demo backend owns `rova-demo-backend.db` (31 tables).
  * It is seeded on first use from `assets/demo/seed/*.json` (`seed_version`). It reseeds when the version changes: all tables and AUTOINCREMENT counters are cleared.
  * IDs are fixed UUIDs. Times are relative to the seeding instant, so seeding twice with one clock is byte-identical.
  * No migrations: the schema uses destructive fallback because the content is reproducible.
  * Reset is `ActivityManager.clearApplicationUserData()`, which wipes the whole demo sandbox. The next launch reseeds.
* **Why**: The owner needs mutations that really persist, plus a reproducible starting point. Relative times keep "2 days ago" and 30-day validity coherent on any date.

### ADR-A403: Generated map assets with real checksums; one style source per package
* **Decision**: The Gradle task `prepareDemoMapAssets`, registered through `androidComponents.onVariants { it.sources.assets?.addGeneratedSourceDirectory(...) }`, copies the gitignored Goa extracts, glyphs and sprites.
  * It writes `demo/maps/packages.json` with the files' real size and SHA-256, and renders `demo/maps/style.json` from a copy of Lane D's light template.
  * Each template layer is emitted once per package source (`south-goa`, `north-goa`), because the extents do not overlap and a combined archive would add about 12 MB.
  * The build fails with the exact `pmtiles extract` commands when data is missing.
  * Manifests list a single `tiles` asset; glyphs and sprites for offline rendering are Lane D's app assets.
  * North Goa was extracted from the same Protomaps build `20261217` (bbox 73.70,15.45,74.00,15.80, z15, 7,341,151 bytes).
  * The dev map server is optional: `@DemoMapServerUrl String`, bound by the app from `rova.demo.mapServerUrl`.
* **Why**: The downloader, checksum, install and offline renderer are exercised with real bytes. Checksums can never drift from the bundled files.
* **Follow-up**: After Lane D merges, read the style template from `core/maps` instead of the copy.

### ADR-A404: Deterministic, labelled crowd simulation
* **Decision**: `score = popularity × hourCurve(profile, IST hour) × dayFactor × season × holiday + hash noise`, with contract levels low / moderate / high.
  * Below a simulated sample threshold the condition is `unavailable` / `insufficient_sample`, never quiet.
  * Conditions use `status = estimated`, `basis = rova_contributor_sample`, `estimated_visitors = null` and `reason = demo_simulation`.
  * Predictions use `method = demo_simulation_v1`, `holdout_accuracy = null` and a "Simulated demo forecast" disclaimer.
  * Quiet Nearby uses the backend ranking unchanged.
* **Why**: The contract has no "demo" basis value. `rova_contributor_sample` makes the UI render exactly what live estimated data looks like, while the free-text `reason` and the disclaimer label the data. Determinism makes the busy Palolem → quieter Cola/Butterfly/Talpona journey reproducible.

### ADR-A405: Demo test accounts sign in through the real sign-in contract
* **Decision**: `DemoAccountDirectory` lists three fictional accounts. `idTokenFor(id)` returns `demo-id-token:<id>`, which only the demo backend accepts at `POST /auth/google`. `GoogleIdTokenProvider` returns `NotConfigured` in demo builds.
  * Demo tokens are reusable. The backend's one-time ID-token rule is not simulated.
  * A deleted demo account signs up again as a new, empty user.
  * Sessions follow ADR-B007: opaque access tokens (15 min) and single-use refresh tokens (60 days) with reuse detection. Both are stored hashed.

### ADR-A406: Simulated billing verifies through a simulated store
* **Decision**: `SimulatedBillingChannel` (kind `SIMULATED`) offers the server catalogue's products (`demo_rova_plus_monthly_in`, `demo_rova_plus_monthly_intl`, `demo_rova_trip_pass_in_day`) with store-formatted prices.
  * `launchPurchase` shows an `AlertDialog` titled "Simulated purchase. No payment is taken.". Confirm records the purchase in the `store_purchases` table, which stands in for the Google Play Developer API, and emits `Purchased` with a `demo-purchase-<uuid>` token and the quantity.
  * Only `POST /billing/verify` grants entitlements, using the backend rules:
    * 422 `trip_pass_duration_invalid` below 3 days, with no entitlement (B-16),
    * passes stack,
    * 409 when a token belongs to another account,
    * a referral converts on a paid purchase.
* **Simulated, not real**: There is no obfuscated account id check, because the simulated store does not know the signed-in user. A token binds to the first account that verifies it.
* **Offline proof**: The Ed25519 JWT and JWKS are real (Tink `subtle.Ed25519Sign`, pure Java). The key is derived from `SHA-256("rova-demo-entitlement-key:v<seed_version>")`. It is deterministic per seed and is not a secret.

### ADR-A407: Demo location and controls
* **Decision**: `DemoLocationProvider` binds the unqualified `LocationProvider`.
  * Simulation is on by default and returns a fixed fix at Palolem Beach (the P625 point of Q2048357, 12 m accuracy).
  * When simulation is off, it delegates to `@DeviceLocation LocationProvider` through a `@BindsOptionalOf` declared in `:core:demo`. If that binding is absent, it returns `LocationFix.Unavailable`.
  * `DemoControlsImpl` persists the toggle in SharedPreferences, labels the dataset "Goa demo dataset v1", and resets with `clearApplicationUserData()`.

### ADR-A408: Contract conformance test validates real responses against the contract
* **Decision**: The conformance test finds `contracts/openapi.yaml` by walking up from the module directory and executes representative requests for every app-facing operation through the real interceptor, Room database and assets (Robolectric, SDK 36).
  * Each body is validated with `com.networknt:json-schema-validator` 2.0.8 (draft 2020-12, format assertions on).
  * Every response schema is copied under `x-demo-responses/<key>` in an in-memory copy of the contract, so inline schemas and `#/components/schemas` `$ref`s resolve without escaping path templates in JSON pointers.
  * The test fails on an unhandled operation, an undocumented status or a schema violation. A sanity test proves that nested `$ref`, format, enum and explicit-null violations are rejected.
* **Constraint found**: The development JDK (Oracle JDK 21) enforces JCE provider signing. `javax.crypto.Mac` fails inside Robolectric's sandbox, so HMAC-SHA256 for download links is implemented on `MessageDigest` (RFC 2104).

### ADR-A409: Demo dataset provenance policy
* **Decision**:
  * Destinations are real places with coordinates from Wikidata P625 (CC0). OpenStreetMap is used only where no Wikidata item exists, and the reference is recorded (Butterfly Beach, Talpona Beach, Anjuna Flea Market, and Ashwem Beach from the Ashvem village node).
  * Photos are only the item's P18 file with a free licence and an author, from the Commons `imageinfo`/`extmetadata`; otherwise there is no photo (Colva's file has no author).
  * Descriptions are short factual texts written for the dataset.
  * Community content comes from fictional contributors with "(demo)" names and is never attributed to real organisations.
  * Contact addresses use the reserved `.invalid` domain.
  * The creator terms are a labelled placeholder page, because the owner has not published terms (B-17).

### ADR-B015: Strictly separated demo and live environments (supersedes nothing)
* **Decision**: One codebase and one OpenAPI contract. `ROVA_MODE=demo|live` (default live) with separate
  databases. Each database is stamped with its mode; the API refuses a mismatch and refuses live start-up if any
  demo artefact exists. Demo-only operations (`POST /auth/demo`, `provider: "demo"`) exist in the contract but are
  rejected in live. The simulated payment provider implements the real `PlayClient` interface. Simulated crowds
  enter as contributor observations, so the production engine computes levels, alerts and predictions.
* **Why**: The owner needs a complete product demo without credentials, with no risk of demo data or demo
  shortcuts reaching live, and without duplicating business logic.

### ADR-B016: Demo seed from committed real-data snapshots
* **Decision**: Real open data (OSM boundaries, Wikidata destinations, Commons photo metadata) is snapshotted to
  `backend/app/demo/data/*.json` by `scripts/region_data.py snapshot`. The demo seed loads the snapshot, plus
  deterministic simulated activity (fixed random seed).
* **Why**: Reproducible resets with no dependence on live API availability at seed time.

### ADR-B017: Map packages = Protomaps + Mapterhorn PMTiles, clipped per OSM region
* **Decision**: See MAPS_PIPELINE.md. Shared style, glyph and sprite assets are pinned to a basemaps-assets
  commit and downloaded once per device.

### ADR-B018: Photos are re-encoded and moderated
* **Decision**: Uploads are decoded and re-encoded as JPEG from pixels only (strips EXIF/GPS/XMP/ICC). They are
  private to the uploader until approved (auto-approve only in demo). Reports with `inappropriate_photo` hide
  the photo immediately.

### ADR-B019: Crowd baseline excludes suppressed windows (amends ADR-B004)
* **Decision**: Relative levels rank the current count among the place's own publishable (≥ k) windows.
  Counting suppressed windows as zero pushed almost every visible window into "high". Found while validating the
  demo simulation.

### ADR-B013 update (2026-12-17)
Owner decision: footprint points are exclusive to approved creators. The `ROVA_FOOTPRINT_POINTS_SCOPE` switch
was removed.

### ADR-A410: Background venue monitoring (reverses the background part of ADR-A307)
* **Status**: Architecture approved 2026-12-26 (founder directive, Sprint 3 closure, section 1; see ADR-B033). The release
  is still gated: the Google Play background-location declaration and prominent disclosure review (B-36), the founder
  approval of background contribution and of associated boundaries staying off (B-38), and the age rule (B-37). Until
  those close, LIVE stays foreground only and nothing requests `ACCESS_BACKGROUND_LOCATION`.
* **Decision**: Android may request `ACCESS_BACKGROUND_LOCATION` after the disclosure, and only with fine location, server
  authorization `granted` and the adult self-declaration (`age_18_or_over`, ADR-B033). Native circular geofences are wake-up signals only. Each wake-up
  takes one bounded fix, checked locally against the venue polygon. No foreground service, no exact alarms, no periodic
  location updates, and no FCM-triggered location checks.
* **Consequences**: ADR-A307's foreground-only rule is superseded for venue monitoring. The permission state machine and
  `AndroidLocationPermissionController` states are unchanged. The manifest gains `RECEIVE_BOOT_COMPLETED` and the
  geofence and boot receivers. Details: docs/backend/geofencing/ANDROID.md.

### ADR-A415: The demo flavour uses Kiro Cloud's demo backend; the in-app demo backend is retired
* **Date**: 2026-12-18.
* **Context**: Kiro Cloud has published contract 0.3.0 and a runnable demo environment (`docs/HANDOVER_KIRO_LOCAL.md`). It provides real Goa data (303 places), simulated crowds, demo sign-in (`POST /auth/demo`), simulated payments (`provider: demo`) and real map packages. The owner asked us to connect the demo APK to it and not to duplicate backends.
* **Decision**:
  * The `demo` flavour's API base URL is `rova.api.baseUrl.demo`. The default `http://127.0.0.1:8000` works with `adb reverse`.
  * The earlier in-app backend in `:core:demo` is removed from the build: handlers, seed data and bundled PMTiles. It is preserved at git tag `android/embedded-demo-backend-0.2.0`.
  * `:core:demo` keeps only the demo-only providers:
    * `ServerDemoAccountDirectory`, which reads accounts from `GET /environment`
    * `SimulatedBillingChannel`, which issues demo purchase tokens in the backend's format
    * `DemoLocationProvider`
    * `DemoControlsImpl`
  * Demo sign-in goes through `SessionRepository.signInWithDemoAccount`. It is guarded by `AppConfig.isDemo`, and a live backend also refuses it.
* **Consequence**: The demo APK needs the demo backend to be reachable, either through `adb reverse` or over the LAN. Without it, the app shows honest offline and error states.

### ADR-A416: Demo-only cleartext network security config
* **Decision**: The main `network_security_config.xml` is HTTPS only and trusts system CAs only. The demo flavour gets a generated config (`generateDemoNetworkSecurityConfig`) that allows cleartext only to `127.0.0.1`, `localhost`, `10.0.2.2` and the host of `rova.api.baseUrl.demo`. Live variants never receive it.
### ADR-B020: Unified location authorization drives crowd contribution (supersedes the consent part of ADR-B004)
* **Status**: Accepted 2026-12-17 (owner requirement). **Supersedes** the "only opted-in contributors" rule of
  ADR-B004 and the separate `location_contribution` consent. All other ADR-B004 protections stay in force:
  minimisation, per-day HMAC, 48 h retention, k = 5 suppression, relative levels.
* **Decision**: A single disclosed location permission covers nearby discovery and anonymised crowd intelligence.
  The server stores the grant with its disclosure version and accepts observations only for the currently
  required version, so a permission given under an older or general-purpose disclosure is never reused for a
  newly disclosed purpose. Revocation refuses new fixes and deletes retained raw fixes. No contribution toggle exists.
* **Contract**: 0.4.0 (breaking, see INTEGRATION_MATRIX.md).
* **Risk accepted by owner, pending legal review**: bundled purposes (DPDP/GDPR specificity). The app must stay
  usable without location. See LOCATION_DISCLOSURE_DRAFT.md.

### ADR-B021: One OpenStreetMap venue pipeline (pyosmium + PostGIS staging) for every country
* **Status**: Accepted 2026-12-24 (Sprint 1). **Supersedes** the Goa-only two-pass extractor in
  `osm_ingestion.py` (its strict `opening_hours` parser and `OSM_SOURCE` remain).
* **Decision**: Geofabrik extract → pyosmium C++ tag filters (4 streaming passes into small filtered PBFs, kept as
  checkpoints) → pyosmium area assembly on the filtered files only → batched COPY into per-run UNLOGGED PostGIS
  staging tables → validation, admin attribution, dedup and boundary association in SQL → batched upserts into
  `destinations`. Categories, rules and countries are YAML configuration. A separate CLI process with an advisory
  lock per extract; not the job queue (runs exceed its 10-minute lock timeout).
* **Why**: pyosmium was already the pinned optional dependency; osm2pgsql would add a second toolchain and a
  large flex schema; Overpass forbids bulk use. SQL in PostGIS keeps Python memory flat (2.7 GB peak for the US).
* **Alternatives**: osm2pgsql flex output (rejected: second pipeline, larger permanent tables); in-Python
  geometry with shapely (rejected: memory and speed at country scale).

### ADR-B022: Venues extend `destinations`; stable ids through an OSM alias table
* **Decision**: Venue fields and the boundary (`geography(MULTIPOLYGON)`, `boundary_type` mapped/associated/none,
  confidence, provenance, flags) are columns of `destinations`. `destination_osm_refs(osm_type, osm_id)` maps every
  OSM object, including merged duplicates, to the destination uuid. Rows are never deleted by imports, only marked
  `inactive` with `inactive_reason`.
* **Why**: one destination model for crowds, wishlists and footprints (their foreign keys cascade on delete). The
  alias table keeps ids stable across renames, merges and point-to-polygon changes.

### ADR-B023: Updates refresh whole extracts, gated by the Geofabrik replication sequence
* **Decision**: `scheduled` refreshes an extract when its `refresh_days` (India 7, others 14) have elapsed and its
  `state.txt` sequence advanced; unchanged venues are detected by content hash. Removed venues become inactive
  after a complete run, with a 10 % mass-deactivation guard.
* **Why**: `.osc` diffs would need a persistent node-location store and polygon re-assembly per change, i.e. a
  second ingestion path. Measured full refreshes take 1–25 minutes per country (see SPRINT1_REPORT.md).
* **Trade-off**: source changes appear with up to 7–14 days delay.

### ADR-B024: Boundaries are mapped data, never fabricated; polygons only on request
* **Decision**: No circles or estimated shapes are stored. Point venues without reliable evidence stay `none`.
  List endpoints never load polygons (`defer`); `GET /destinations/{id}/boundary` returns simplified (default
  5 m) or full GeoJSON. Repairs that change area by more than 10 %, degenerate and oversized polygons are rejected.
* **Why**: sprint rule. A wrong boundary is worse than none for later geofencing, and mobile responses stay small.

### ADR-B025: Offline IANA timezones from timezone-boundary-builder polygons in PostGIS
* **Status**: Accepted 2026-12-25 (Sprint 1 corrections; amended the same day after the code review of e8f7e57).
* **Decision**: `destinations.timezone` is computed from the venue's coordinate against timezone-boundary-builder
  land polygons (ODbL, derived from OSM), loaded into `timezone_areas` (migration `0009`) and split with
  `ST_Subdivide` under a GiST index. Lookup: containing polygon, else the nearest polygon within 25 km (the
  index pre-filter is 25 km converted to degrees, `TZ_NEAREST_M / DEG_M`, valid up to about 75° latitude). The
  per-country `timezone` in `countries.yaml` is only a fallback when no release is loaded or no polygon is near.
  Only the IANA id is stored; DST is applied at read time by Python `zoneinfo`. A new release is loaded with
  `venue_ingest.py timezones`, which also recomputes every destination's timezone without re-downloading OSM data.
* **Safety rules** (`timezones.py`, `upsert.py`, `ingestion.py`):
  * The loader refuses a file with fewer than 300 zones or with a zone id that the local `zoneinfo` database
    does not know. It rolls back, so the previously loaded release stays in place.
  * A null result never overwrites a stored timezone. The venue upsert writes `coalesce(new, existing)`, the
    enrichment of linked Wikidata destinations `coalesce(polygon, existing)`, and the backfill writes only
    resolved values.
  * The Wikidata ingester keeps an existing timezone on re-ingest and fills it only when missing.
* **Why**: multi-zone countries (US, CA, AU) had null timezones, so `open_now` was unknown there. The lookup runs
  in the same PostGIS staging step as the admin attribution, offline and free. The safety rules close gaps the
  review found: an empty or wrong release file emptied the table, and an import without polygons or a Wikidata
  re-ingest reset polygon timezones to the fallback or null.
* **Alternatives**: the `timezonefinder` Python package (rejected: an extra per-row Python pass over every venue
  and another copy of the same data); paid timezone APIs (rejected: cost, network dependency, per-venue calls).
* **Consequence**: the API image (for `open_now`) and the worker host running the importer (for the load
  validation) must contain the system tz database; not yet verified for `python:3.12-slim` (B-34). Venues near
  borders take the zone of their coordinate, which can differ from the country's main zone. A non-null country
  fallback can still replace a stored value when no release is loaded, so polygons are loaded before importing.
* **Trade-offs accepted**: the loader parses the GeoJSON in one piece (about 1.5 GB of memory for the 173 MB
  2026f release); where polygons overlap, the alphabetically first `tzid` wins.

### ADR-B026: Locality from admin boundaries and OSM place polygons, containment only
* **Status**: Accepted 2026-12-25 (Sprint 1 corrections; amended the same day after the code review of e8f7e57).
* **Decision**: locality = the first configured `admin.locality` level, in the listed order of preference, with a
  containing boundary (India `[8, 10, 9]`, Malaysia `[7, 8]`), else a named OSM place polygon (`locality_places`,
  default city, town, village, municipality) that contains the venue, else `addr:city`. Ties within a level go
  to the smallest area, then the lowest OSM id. In `places`, the first `admin.locality` level is stored as kind
  `city` and further levels as kind `area` (villages and wards are not cities). Place polygons do not set
  `locality_ref`, so `place_id` still points to an imported admin area.
* **Cross-border venues**: area venues whose point lies outside every configured country but with at least 25 %
  of their area in a target country are kept for that country, with the point moved into that part and the flag
  `cross_border`. The step never applies when the point lies in another configured country
  (`configured=list(reg.countries)` from `pipeline.run`), nor to an OSM object that is already an active
  destination of a country outside the run's targets (via `destination_osm_refs`). The second guard covers
  neighbours whose national boundary the extract cannot assemble, such as US/Canada border lakes.
* **Why**: India locality coverage was 30.4 % (now 36.5 %); Malaysia 17.8 % (now 32.1 %). Pangong Tso and the
  Sunderbans were missing from India. Without the guards a border venue could be claimed by two extracts and
  change country on every run.
* **Alternatives**: nearest `place=*` node (rejected: a guess; India has 197,222 village nodes but only 3,851
  village polygons, so most matches would be unverified). A lower cross-border share (rejected: slivers from
  imprecise borders would import venues of neighbouring countries).
* **Trade-off**: many rural Indian venues keep a null locality until OSM maps the areas.

### ADR-B027: Rule-set versioning forces re-processing; rule changes need an independent review and a second-country dry run
* **Status**: Accepted 2026-12-25 (Sprint 1 corrections; extended the same day after the code review of e8f7e57).
* **Decision**: `venue_rules.yaml` carries a `version` (now 3), stored per run in
  `venue_ingestion_runs.rules_version`. Each run also stores `rules_digest` in its statistics: a SHA-256 over
  both configuration files (`venue_rules.yaml`, `countries.yaml`), first 12 hex digits. A version or digest
  different from the last successful run makes `--update` re-process the extract even when the Geofabrik
  sequence is unchanged, and makes `scheduled` treat the extract as due. Runs without a stored digest count as
  matching.
* **Process**: before a rule change is released, it gets (1) an independent code review of the rule file and the
  matching code, which checks rule order, since the first match wins, and signals that can never match; and
  (2) a dry run with spot checks on India and at least one other country (Great Britain so far). Both results are
  recorded in the venue docs.
* **Why**: a rule change otherwise reached a country only after its next source change, and a configuration
  edit without a version bump was skipped. The Great Britain check cut the version 2 draft from 3,046 to 868
  added venues (`wikidata` alone and `wikimedia_commons` admitted listed buildings, small memorials and parish
  churches). The review of version 2 (`backend/var/review_e8f7e57.md`) found what the dry run missed: the
  `heritage=2` rule pre-empted the museum, memorial, park and lighthouse rules and removed the `sensitive` flag
  from listed war memorials. Version 3 moved it to the end with an any-of `unless` list; re-processing Great
  Britain with version 3 deactivated 75 `heritage_site` venues that version 2 had added.
* **Trade-off**: until each country is refreshed, countries carry data from different rule versions (version 3
  for India, Malaysia/Singapore and Great Britain after the corrections; version 1 for the other 10 extracts,
  B-33).

### ADR-B029: Two deployment strategies, one codebase; cost policy mandatory
* **Status**: Accepted 2026-12-25 (founder decision).
* **Decision**: ROVA keeps two deployment strategies on one backend, schema, ingestion pipeline, API contract,
  test suite and security/privacy model. **Plan A** (only if AWS startup credits are approved): EventBridge
  Scheduler starts a temporary EC2 instance (8 GiB, Graviton `m7g.large` by default, subject to a benchmark)
  for each scheduled venue refresh; it runs `backend/scripts/venue_refresh.sh` and terminates itself
  (templates in `deploy/aws/`, NOT DEPLOYED). **Plan B** (otherwise): the most economical reliable option, in
  order: the existing worker host once chosen, an authorized developer machine with the systemd timer from
  `deploy/venue-refresh/`, then a temporary low-cost VM only for refresh windows. Today only the existing Kiro
  sandbox is approved, with no expenses; production is not operational (B-07, B-32).
* **Cost policy**: `docs/backend/INFRASTRUCTURE_COST_POLICY.md` is authoritative and is read at every sprint
  start and updated at every sprint end (`.kiro/steering/rova-backend-rules.md`). Any new external service
  first passes the 9-point framework (why needed, existing infrastructure, free alternatives, free-tier limits,
  cost with and without credits, lock-in, migration/fallback, security/reliability/performance) and needs
  founder approval. Free tiers are never assumed unlimited; every price carries its source URL and fetch date.
* **Why**: the refresh needs about 6–7 compute-hours per month (measured on 8 vCPU), so permanent compute for
  it is waste. Verified 2026-12-25 prices put the Plan A refresh at about $0.7–2.1/month in ap-south-1 and
  $0.9–2.8/month in us-east-1 for 10–30 instance-hours. One entry point keeps the two plans interchangeable:
  moving between them changes the trigger and the host, not the code.
* **Alternatives**: GitHub Actions (rejected: private-repository runners have 14 GB SSD, the US extract needs
  about 18 GB free, and minutes are billed); a permanent refresh VM (rejected: pays about 730 hours for
  6–30 hours of work); Terraform/CDK for the adapter (rejected: new tooling for about ten resources; plain JSON
  plus the AWS CLI); burstable `t3`/`t4g` as the default (rejected: sustained CPU incurs surplus charges).
* **Consequences**: the production database location (B-07) decides the refresh region and network path
  (same VPC, no NAT gateway). Credit expiry dates must be tracked, and Plan B must stay runnable at all times.

### ADR-B030: Narrowing-only rule changes may be applied without a re-import; `"!*"` in `unless`
* **Status**: Accepted 2026-12-25 (rules v4, `heritage=2` audit of the US and France).
* **Decision**: A rule change that only **narrows** one rule (a stricter `unless`) can change only the venues that
  rule matches today. Such a change may be applied to an existing catalogue by classifying exactly those venues
  (and their merged OSM refs) from their current OSM tags, then updating them in one guarded transaction.
  Excluded venues become `inactive` / `source_removed`, as a re-import would write. Groups whose primary object
  changes are left to the next scheduled refresh. Any other change (new rules, wider matches, notability,
  dedup) still needs the re-processing of ADR-B027. The rules version and digest are bumped in every case, so
  the scheduler re-processes each extract on its next run anyway.
* **Rule language**: inside a rule's `unless` entries, `"!*"` means "key absent". It is rejected in `match`
  (the C++ pre-filter needs present keys), in lists, in exclusions, and in an entry without a present key.
* **Why**: v4 removed 181 venues across 6 countries. Re-importing those countries would have meant downloading
  24.5 GB of extracts (last run sizes) and re-processing about 745,000 venues. The narrowing-only argument and
  the per-row reclassification give the same result for the affected rows, with 27 OSM API reads.
* **Evidence**: docs/backend/venues/HERITAGE2_AUDIT.md, `heritage2_correction.json`, tests in
  `backend/tests/test_venue_corrections.py`.
* **Addendum (rules v5, same day)**: curated, evidence-backed lists are allowed as a last resort when tags cannot
  separate good from bad objects: keyed by Wikidata id (or `wikipedia` when OSM has no `wikidata`), limited to the
  tag class they correct (`heritage=2`), each id documented with its official source in HERITAGE2_AUDIT.md. They
  never replace a general rule. v5 restored 10 verified public sites and excluded 16 unsuitable ones; the impact
  check on all 8,322 fetched objects showed exactly those 26 changes.

### ADR-B031: BestTime as the external crowd provider, demand-driven, PostgreSQL ledger and shared cache
* **Decision** (Sprint 2, 2026-12-25; founder-approved provider): one BestTime adapter in
  `app/domains/crowds/besttime/`. Paid requests only for explicit single-venue demand (`fetch=demand`, typical-week
  demand, Quiet Nearby with at most 3 enrichments); every list, map and search path is cache-only. The ROVA venue id
  stays authoritative; a BestTime id is stored only after validation (distance, names, type, commercial namesake,
  country). Shared cache, single-flight markers and the credit ledger live in PostgreSQL (advisory-lock
  reservations before every call); Redis is not required. Live is cached until the end of the venue's local clock
  hour; typical weeks refresh on demand after 14 days. Provider data stays in `besttime_*` tables, outside the
  OpenData export, with restrictive retention until BestTime confirms caching and retention rights.
* **Why**: 1.2 M venues cannot be enriched; credits are scarce; the cache must be shared across users and
  processes without new infrastructure; provider levels are venue-relative and must not be shown as counts or
  compared across venues.
* **Consequences**: contract 0.8.0 (additive). Proactive polling exists but is off. Circuit breaker and concurrency
  limit are per process. Details: docs/backend/besttime/README.md.

### ADR-B032: Venue presence is one current record per account; the server stores a client claim
* **Decision**: Presence is stored in `sensitive.venue_presence` with the keyed hash of the account as primary key, so each
  account has at most one current venue. Event hashes are kept for 48 hours in `sensitive.presence_events`. Heartbeats
  update the record and never add a visitor. Ingestion, consent withdrawal and account deletion share one per-account
  transaction-level advisory lock taken before authorization. Public display is off by default. The server does not
  verify physical location.
* **Why**: The window table `sensitive.crowd_observations` counts one row per window and cannot be refreshed by a
  heartbeat (audit §14.3). SPEC_V2 §16 requires one current record per contributor and venue. The database lock avoids
  Redis and a distributed lock (directive §1, finding 16).
* **Consequences**: Additive migration 0012 (contract §8). `POST /crowds/observations` (coordinate matching) is disabled
  unless `LEGACY_COORDINATE_OBSERVATIONS_ENABLED=true`. Threshold for any published community figure is 10 distinct
  contributors (`CROWD_MIN_COHORT`). Presence never writes aggregates or conditions. Details: docs/backend/geofencing/.

### ADR-B033: Sprint 3 closure approvals and age policy (2026-12-26)
* **Status**: Accepted 2026-12-26 (founder directive, Sprint 3 final closure, section 1). It approves architecture only. The
  release gates B-29, B-36, B-37 and B-38 stay **OPEN**. Nothing here is a legal or Google Play approval.
* **Decision**:
  * Consent-based background geofence monitoring is approved (ADR-A410). Regional geofence registration stays automatic
    when a user travels between cities.
  * Architecture kept as approved: best-effort 30-minute heartbeat; 45-minute presence expiry; one active venue presence
    per account (ADR-B032); no continuous GPS; no server-initiated device polling; no raw coordinates in crowd
    contributions; no ROVA crowd predictions; both deployment plans (ADR-B029).
  * Venue boundaries for automatic contributions: mapped, eligible venue boundaries are enabled. Associated boundaries
    stay disabled. Point-only venues are excluded from automatic contributions. Every legitimate venue stays discoverable,
    whatever its contribution eligibility.
  * Age: the intended general application age range is 13 or over. Automatic background contributions stay restricted to
    users with a confirmed adult declaration (`age_18_or_over`, stored as `adult_confirmed`, contract 0.9.0), pending final
    founder and legal approval (B-37). The existing self-declaration is **not** verified age assurance. Store listings,
    disclosures and in-app copy must not describe it as verification.
* **Assumptions**: "Adult" keeps the threshold of 18 or over used in contract 0.9.0. Counsel must confirm that threshold per
  jurisdiction. The Indian DPDP Act (`PRIVACY.md` §8) defines a child as a person under 18. Contract 0.9.0 §7 keeps users under 18
  on every feature except background detection and contribution, including foreground location for nearby discovery.
  Counsel must review that handling before launch in the 13 or over range.
* **Consequences**: No code or contract change. Blocker wording is updated in `BLOCKERS.md` (B-36, B-37, B-38). The
  background release cannot happen until founder and counsel sign off, and nothing in this ADR is a release approval.

### ADR-B034: Sprint 4 crowd-source precedence, typical fallback and cache-first Quiet Nearby
* **Status**: Accepted and implemented (2026-12-26, branch `backend/sprint4-crowd-intelligence`, not merged). **S4-D1 approved by the founder (2026-12-27)**: the frozen Quiet Nearby candidate-selection rule stays, and Sprint 2 is not restored. The extra credit use is accepted within the existing hard budget controls. Production credit limits are unchanged. Efficiency work must not reduce recommendation quality (BLOCKERS.md, S4-D1).
* **Decision**: One selector (`conditions_for`) applies the precedence in `crowd-intelligence/SPRINT4_REPORT.md` section 3. A fresh provider live reading
  outranks a stored ROVA contributor row. A usable cached typical week for the local hour is attached as `typical` inside an
  `unavailable` condition, so an older client cannot show it as live. A closed state derived from the cached week gives
  `typically_closed` and yields to any unexpired provider reading. Live failures are backed off for 30 minutes. Unsupported
  venues are retried only when their query changes or an operator resets them. Quiet Nearby is cache-first, makes at most
  three paid enrichment slots and 12 credits per request, makes one provider run per origin per local hour, and offers
  `fetch=cache` for carousel and swipe pages. Contract 0.10.0 is additive. Contract 0.11.0 (closure, 2026-12-27) makes `cache` the
  Quiet Nearby default, so only an explicit `fetch=demand` can spend. No migration.
* **Why**: Task sections 7 to 11 and 13. A typical value shown as live, a failed request shown as zero, and a closed venue
  offered as quiet are the three correctness failures the brief rules out. The Sprint 2 Android carousel spent credits on
  every favourite. The cache must be shared across users, and the existing PostgreSQL mechanisms already provide it.
* **Trade-off**: Under the frozen slot rule (a candidate with no possible live call uses no slot), Quiet Nearby spends more
  credits than Sprint 2 in 14 of 16 simulated rows (up to 16 %), while it finds a low alternative more often in concentrated
  traffic (57 % against 11 % at 1,000 MAU). Counting skipped candidates as slots would restore Sprint 2's spend and lose
  that gain. The founder approved keeping the rule (S4-D1, 2026-12-27). Numbers: INFRASTRUCTURE_COST_POLICY.md § 14.4 and
  `crowd-intelligence/COST_RESULTS_SPRINT4.md` section 3b (recommendation efficiency).
* **Consequences**: Android sends `fetch=demand` for one destination when Crowd Insights opens and for the Quiet Nearby hero only.
  Typical week stays free and predictions stay Plus. Negative-cache and live-backoff rules reuse existing columns and tables.
  Provider data retention is unchanged, and the 30-day typical-week figure is a planning target only.

#### ADR-B034 amendment A1: publication gate before the candidate cap (T03, decision P13)
* **Status**: Implemented behind `ROVA_PUBLICATION_FILTER_ENABLED` (off by default, migration `rd01`). **Needs product
  owner approval before the filter is enabled in production.** With the filter off, the approved rule is unchanged.
* **Change while the filter is on**: Quiet Nearby candidates are the nearest 200 *published* active destinations in the
  radius, not the nearest 200 active ones, and the origin must be published. Ranking, slot and credit rules (S4-D1) are
  unchanged. Provider demand, enrichment and proactive refresh accept published destinations only.
* **Why**: gating after the cap would let unpublished rows fill it and leave no alternatives in dense areas.
* **Effect**: with 54 or 113 published records the cap does not bind (QA-08). Fewer candidates exist, so more requests
  can answer `no_candidates` or `unverified_only`, and paid enrichment can only reach published venues.
* **Also while the filter is on**: every public read of a destination uses the same gate
  (`backend/app/domains/discovery/publication.py`), and destination detail, boundary and geofence cells are sent with
  `no-cache` so that clients revalidate them.

### ADR-B035: Connection lifecycle limits; application pooling stays, no PgBouncer
* **Status**: Accepted and implemented (2026-12-29, branch `backend/p0-connection-lifecycle`, stacked on PR #11, not merged).
* **Decision**: Keep SQLAlchemy's per-process pool (10 + 10). Bound it instead of growing it: `pool_timeout` 10 s with a
  retryable `503 service_busy`, `idle_in_transaction_session_timeout` 90 s on API sessions, and the statement and command
  timeouts from PR #11. Code that waits (single-flight followers, provider calls) holds no open transaction. Code that needs
  a counter write while it owns a connection uses that connection, never a second pooled one. Operator CLI paths that scan
  the whole catalogue lift the API timeouts on their own connection (`db.lift_timeouts`).
* **Why**: Measured on the restored catalogue (`docs/backend/performance/P0_BATCH_2026-12-29.md`): a cross-process
  follower held one connection idle in a transaction for its whole wait (up to 25 s). Steady connection demand is a few
  per worker by Little's law; the pool is sized for burst concurrency. A second checkout while holding one starved the pool
  at 50 and 100 concurrent cold requests in tests. PgBouncer solves cross-host connection multiplication, which ROVA does
  not have.
* **Trade-off**: Under overload, clients receive 503 after 10 s instead of waiting up to 30 s. The idle timeout terminates a
  session that pauses inside a transaction for more than 90 s.
* **Revisit**: more than one API host, or pool checkout wait p95 above 5 ms in production metrics.

### ADR-B036: Paid-provider trigger allowances are counted in PostgreSQL
* **Status**: Accepted and implemented (2026-12-29, migration `0015`, same branch).
* **Decision**: The per-account (12 per day) and per-address (30 per hour) BestTime trigger allowances are fixed-window rows
  in `trigger_counters`, keyed by an HMAC of the subject. They are written only when a paid call may follow. A trigger that
  cannot be counted is not paid for. General request limits (sign-in, geofence cells) stay in memory or Redis.
* **Why**: In memory, N API processes allowed N times the allowance and a restart reset it (DEF-02 residual in PR #11). The
  write volume is that of paid calls (bounded by the credit budget), so PostgreSQL handles it without Redis.
* **Trade-off**: Three statements per paid call (savepoint, one upsert for both subjects, release). The 30-per-hour address
  limit stores a keyed hash of the address for at most one window plus one housekeeping hour.

### ADR-B037: Derived current-hour array for cached typical weeks; the source JSON stays
* **Status**: Accepted and implemented (2026-12-29, migration `0016`, branch `backend/perf-batch2`, not merged).
* **Decision**: `besttime_venues.week_hours smallint[168]` is written only by a trigger from `week` through the IMMUTABLE
  function `besttime_week_hours(jsonb)`; hot reads project it and never decode `week`. `week` is unchanged and remains
  the source for prediction and itinerary work. A Python twin is kept identical by tests.
* **Rejected**: a STORED generated column (table rewrite under ACCESS EXCLUSIVE, about 40 s at 50,000 rows); decoding
  in an in-process cache (memory per venue and still one decode per process); reading the current hour with JSON
  path expressions in every query (timezone logic in SQL, harder to test).
* **Measured**: JSONB decoding 10.8 % → 0.9 % of API CPU; online migration with reads unblocked (worst 1.6 ms).

### ADR-B038: Process-local reference-data snapshot instead of Redis
* **Status**: Accepted and implemented (2026-12-29).
* **Decision**: categories and data sources are cached per process as frozen dataclasses (TTL 60 s, reload on unknown
  id, throttled reload on unknown key, admin invalidation). Cross-process staleness of up to the TTL is accepted.
* **Why not Redis**: tens of rows, read-only on the request path; a network cache would add latency and a service.

### ADR-B039: Prefix-only search below 3 characters
* **Status**: Accepted and implemented (2026-12-29). Search semantics change, approved by the founder with safeguards.
* **Decision and evidence**: `docs/backend/performance/BATCH2_2026-12-29.md` § 6. Fuzzy matching stays from 3
  characters. Rejected: word-prefix matching, higher similarity thresholds, a 3-character minimum, Elasticsearch.
* **Revisit**: search mean time above 100 ms in `pg_stat_statements`, which is expected for 3+ characters at scale.

### ADR-B040: Provider limits shared through the PostgreSQL ledger
* **Status**: Accepted and implemented (2026-12-29).
* **Decision**: the circuit breaker also reads the last completed ledger rows of every process; a global cap on calls
  in flight is counted under the existing ledger lock. Idempotent mutations end the authentication read before taking
  the key's connection. No Redis, broker or lease service.
* **Trade-off**: one or two indexed reads per paid call; callers at the cap wait until their deadline and then answer
  from the cache.

### ADR-B041: Observability through interval log lines and a database view
* **Status**: Accepted and implemented (2026-12-29). `docs/backend/OBSERVABILITY.md`.
* **Decision**: per-process `metrics` log line every 60 s (route templates, bounded cardinality) and
  `GET /internal/admin/metrics` reading PostgreSQL. No Prometheus server, agent or paid APM.
* **Why**: per-process memory makes a scraped endpoint misleading behind several workers; log tools aggregate lines.
* **Revisit**: more than one API host, or alerting needs that a log tool cannot meet.

### ADR-B042: Search ranking with GiST KNN in PostgreSQL; no search service
* **Status**: Accepted and implemented (2026-12-30, migration `0017`, branch `backend/perf-batch3`, not merged).
* **Decision**: 3-5 character fuzzy queries read the nearest names from a GiST trigram index (`siglen=32`, expression
  `lower(name) || ' '`) and rank a 4n window by (similarity, id); longer queries use the GIN bitmap unless a planner
  estimate predicts ≥ 2,000 candidates; 2-character queries stay prefix-only (ADR-B039). A process-local ranking cache
  (10 min) serves repeated queries.
* **Evidence**: `docs/backend/performance/BATCH3_2026-12-30.md` § 3 (300 full-catalogue searches: 264 identical, 36 tie-only
  differences; database time −47 %).
* **Rejected**: narrow name table (−36 %, more write amplification), exact `ORDER BY distance, id` (full sort),
  Elasticsearch/OpenSearch (not needed at this cost).
* **Revisit**: search mean time above 100 ms in `pg_stat_statements` at peak, or search above 10 % of requests.

### ADR-B043: JSON gzip level 1 and bounded HTTP validators in the application
* **Status**: Accepted and implemented (2026-12-30, contract 0.14.0).
* **Decision**: one ASGI middleware compresses JSON ≥ 1 KB at level 1 and adds weak ETags (304) to routes that set
  `Cache-Control`. Destination detail is `private`, max-age bounded by crowd validity; boundary is `public, max-age=3600`.
* **Why**: level 1 keeps 90 % of level 9's saving at a quarter of the CPU; application-level compression works with or
  without a reverse proxy. If a proxy later compresses, keep only one of the two.
* **Rejected**: Brotli (extra dependencies on both sides), caching location-keyed lists, a CDN (no shared-cache need).

### ADR-B044: Crashed-worker provider slots expire with the flight TTL
* **Status**: Accepted (2026-12-30), no code change.
* **Decision**: keep the 85 s TTL. Shorter would let a crashed call and a new call for the same venue overlap.
* **Revisit**: `besttime_provider_busy` log lines at normal load.

