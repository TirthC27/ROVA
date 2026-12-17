# Development status

Shared file. Kiro Cloud maintains **Backend**; Kiro Local maintains **Android**. Only verified facts are
recorded here: "implemented and tested" means automated tests executed against real PostgreSQL/PostGIS.

_Last backend update: 2026-12-17, branch `backend/initial`._

## Repository layout

| Path | Owner | Content |
|---|---|---|
| `ROVA_UI/` | Owner (read-only) | Approved design references. Not modified |
| `backend/` | Kiro Cloud | FastAPI modular monolith, migrations, tests, Docker Compose |
| `contracts/openapi.yaml` | Kiro Cloud (publisher) | Canonical OpenAPI 3.1 contract + `openapi.sha256` |
| `docs/backend/` | Kiro Cloud | Backend documentation |
| `android/`, `docs/android/` | Kiro Local | Android app and its docs (not present on this branch) |
| `docs/*.md` | Shared | Status, integration matrix, blockers, ADRs |

## Backend

### Implemented and tested

| Module | Scope |
|---|---|
| Core | Config (all secrets from env), structured JSON logs without query strings, request IDs, standard error envelope, cursor pagination, freshness metadata, idempotency keys, rate limiting (Redis or in-memory), audit log, scoped service keys, durable Postgres job queue + scheduler + worker |
| Auth / users / privacy | Google-only sign-in with full ID-token verification and one-time use; rotating refresh tokens with reuse detection; logout; profile and name setup; theme + appearance preferences; optional revocable consents with immediate effects; data export; account deletion |
| Destinations / search | PostGIS radius and bbox queries, nearest-first keyset pagination, trigram search over places and destinations, details with licensed photo attribution, provenance, verified hours, related destinations and a navigation hand-off URI; Explore (Nearby Favourites with k-anonymity, theme-aware discovery, no assumed location); Hidden Gems (Plus) |
| Local Awareness | Community tips by area with Transport/Expenses/Food filter; consent + location-verified posting; coarsened location; votes; flags with auto-hide; 30-day validity; moderation API |
| Crowds / Quiet Nearby | Opted-in contributions minimised at ingestion; k = 5 suppression; relative levels; authorized-source ingestion; conditions, heatmap, staleness; Quiet Nearby with verified/unverified alternatives and reasons; Plus predictions with hold-out validation and best time; opt-in throttled alerts; retention purge |
| Offline maps / terrain | Region search with boundary preview; versioned PMTiles package registry with computed size + SHA-256; signed resumable downloads (local) and S3/R2 SigV4 presigning; Plus terrain manifests; offline entitlement policy |
| Wishlist / footprints | Wishlist with tombstone sync; location-verified footprints; anonymous community feed (Nearby/Recent/Discoveries), reactions, small-cohort summaries |
| Notifications / support | Inbox, read state, preferences, push token lifecycle (bound to session), FCM HTTP v1 adapter with retries and invalid-token handling, deep-link allow-list; support requests; owner-configured contact addresses (travel agencies by email) |
| Billing / entitlements | Server plan catalogue (INR 499, USD 5, Trip Pass INR 100/day min 3); Google Play verification (subscriptions v2 + one-time products) with account binding, acknowledge/consume, Trip Pass stacking; RTDN webhook with OIDC verification, replay protection and state-based reconciliation; refunds; Ed25519 offline proof + JWKS |
| Creators / referrals / rewards | Applications with audience info and terms version; DB-enforced capacity of 100; complimentary Plus; referral attribution with fraud rules; verified paid conversions; append-only points ledger with reversals; 2,500 active paying subscriber eligibility recorded for review only |
| Internal admin | Creator review, programme terms, reward review, referral abuse report, Local Awareness moderation, Hidden Gem curation, destination integrity, provider health, Play product mapping, billing reconciliation, goodwill grants, data sources, map regions/packages, diagnostics |

### Implemented but not integrated

The whole API is in this state: **no Android client has called it yet** (B-25). Provider adapters for Google
JWKS, Google Play, Pub/Sub and FCM are implemented, but have only been exercised with locally generated keys
and test-only clients (B-01 to B-04).

### Externally blocked

* No destination, photo, place, boundary, map or terrain **data** is loaded, pending source approvals
  (B-08 to B-11). Discovery endpoints return honest empty or unavailable states.
* Creator applications return 503 until terms are published (B-17).
* User photo uploads are not built (B-18).

### Implemented, disabled pending owner approval

* Wikidata + Wikimedia Commons destination/photo ingestion. Tested, including one live run against the real
  APIs into the test database. Enable with `ROVA_WIKIDATA_INGESTION_ENABLED=true` after B-08 is approved.

### Not started (backend)

* Basemap/terrain build tooling, waiting on B-10 and B-11.
* OSM adapter for opening hours (ODbL), pending B-08.

### CI

`.github/workflows/backend.yml` runs on GitHub Actions with the `postgis/postgis:16-3.4` service: lint, contract/doc drift, migrations up/down/up + drift, tests, pip-audit. The first green run was 50057690020 (76 passed).

### Contract

`contracts/openapi.yaml` **0.2.0**, 77 paths, generated from code. Hash: see `contracts/openapi.sha256`.

## Android

_Maintained by Kiro Local on branch `android/initial` (local, not pushed). Code is in `android/`, docs in `docs/android/`. Last update: 2026-12-17._

**Contract consumed:** `contracts/openapi.yaml` **0.2.0**, SHA-256 `dbd8af62170e78a4be09e28af11a08a2df9034ccba2f8602fa0393f15750f640`, pinned in `android/contract/CONTRACT_PIN` (ADR-A012). Android has not yet called the backend, and no integration test has run.

**Modes:** DEMO (default, used for owner product testing) and LIVE (real services only). They are strictly separated (ADR-A013). The owner has not authorized live-mode testing yet.

| Task | Lane | Description | Status | Notes |
|---|---|---|---|---|
| 1 | A | Environment and scaffold | IMPLEMENTED | `docs/android/ENVIRONMENT_SETUP.md`. compileSdk 37.2 (ADR-A003) |
| 2 | A | Modules, architecture rules, published interfaces | IMPLEMENTED | 37 modules; module-graph rules enforced |
| 2b | A | Demo/Live flavours and environment bindings | IN_PROGRESS | Flavours, `:core:demo` isolation and `verify-no-demo.ps1` (PASS on the integrated tree). Live bindings in `app/src/live` and the demo sign-in/settings wiring are pending (Task 12). |
| 3 | B | Screen inventory | IMPLEMENTED | `docs/android/SCREEN_INVENTORY.md`: 55 rows, all 41 reference PNGs covered; 12 specs in `screen-specs/` aligned to contract 0.2.0 |
| 4 | C | Pin the canonical contract | IMPLEMENTED | 0.2.0 pinned in `android/contract/CONTRACT_PIN`. `:core:network:verifyContractPin` checks the canonical `../contracts/openapi.yaml` only (LF-normalised SHA-256, version, source), runs before every `:core:network` unit test and fails on a mismatch (checked 2026-12-17). The Android draft and its Spectral ruleset are deleted |
| 5 | B | Design system | IMPLEMENTED | `docs/android/COMPONENT_REGISTRY.md`. 79 JVM tests and 32 screenshot goldens pass (Robolectric/Roborazzi); not yet checked on a device. Beach light approved; Mountain and both dark palettes are proposed tokens from `tokens.json` (A-BRAND-02); interim fonts (A-BRAND-03). ADR-A100–A102, A105, A106 |
| 6 | B | Brand components | IMPLEMENTED | Components render labelled placeholders until the masters exist (A-BRAND-01, `docs/android/BRAND_PROVENANCE.md`). `verifyBrandAssets` fails release builds by design; debug builds unaffected. 31 JVM tests and 4 goldens pass. ADR-A103, A104 |
| 7 | C | Typed network client (canonical 0.2.0) | IMPLEMENTED | All 65 app-facing operations in 13 Retrofit services, with hand-written DTOs, domain mappers, the OkHttp stack (`@BaseOkHttpClient`, auth, single-flight refresh, idempotency, request IDs, redacting logger) and the Hilt module. 48 JVM tests pass: YAML conformance, decoding, MockWebServer. Not integrated: no screen uses it, `AuthTokenSource` is not bound yet (Task 11) and no backend call has run. `core/model` and `core/data` interfaces updated to the contract (`docs/android/CONTRACT_COORDINATION.md`) |
| 8 | C | Database, preferences, secure storage | IMPLEMENTED | Lane C-impl: `rova-cache.db` schema **v2** with `MIGRATION_1_2` (wishlist display columns, per-target `pending_mutations`, notification payload, `sync_state`; ADR-A276), `CacheStore.entries(prefix)`; 61 `:core:database` and 11 `:core:datastore` host tests pass, including the 1→2 migration test. Preferences DataStore unchanged. Secure storage (`core/security`, Tink token store) came with the Lane C-data WIP and is owned by Lane C-session (Task 11); not re-tested here. Not run on a device |
| C2 | C-impl | Repository implementations | IMPLEMENTED | All 16 remaining `Repositories.kt` interfaces implemented and bound with Hilt in `:core:data`, plus `OfflineManifestSource` for `:core:maps`. Read-through `CacheStore` caching with server freshness and stale offline copies (ADR-A270, A271); offline-first wishlist with queued per-target mutations, `since` delta sync and tombstones (A274); WorkManager sync (A275); notification inbox with server unread count (A277); `DataCleanup` for the session hook (A273). 61 `:core:data` host tests pass (MockWebServer with the production client, in-memory Room, Hilt graph). Not wired: `DataSync.start()` / `onSignedIn()` and `DataCleanup` need the coordinator (Lane A, Lane C-session). No screen uses the repositories yet; no backend call |
| 9 | D | Location and permissions | IMPLEMENTED | `@DeviceLocation` fused + platform GPS fallback, permission state machine (ADR-A307). 22 host tests pass. Not run on a device. Lane A must bind the LIVE `LocationProvider` |
| 10 | D | Maps core and open-data dev map stack | IMPLEMENTED | RovaMap, offline package manager (WorkManager, Range resume, SHA-256, atomic install), contract 0.2.0 manifests, maps OkHttp with environment interceptors (ADR-A300–A306, A309). 70 host tests pass; instrumented offline-render test compiles, NOT RUN. Dev map stack serves real Protomaps extracts (South Goa 4.8 MB, Tirthan Valley 2.3 MB, z15) in the contract shape |
| 11 | C | Session and entitlements | NOT_STARTED | |
| 12 | A | App shell and navigation | IN_PROGRESS | Bottom navigation and NavHost. Routes updated to the inventory proposals (`placeId`, `reportId`, optional `OfflineRegionRoute.regionId`, `SubscriptionRoute`; `RewardsRoute` and `HiddenGemDetailRoute` removed). Deep links now match the backend allow-list. Start gate pending. |
| 13–15 | E | Onboarding, sign-in, setup | NOT_STARTED | |
| 16–19 | F | Explore, search, Local Awareness, footprints | NOT_STARTED | |
| 20–22 | G | Destination, Quiet Nearby, map discovery | NOT_STARTED | |
| 23–25 | D | Offline Maps, offline viewer, 3D terrain | NOT_STARTED | Terrain: MapLibre Native Android 13.8.0 has no 3D terrain (style spec ❌ #252, AAR checked). Recommended: MapLibre GL JS in a WebView with local assets (`docs/android/research/TERRAIN_RENDERER.md`, ADR-A308) |
| 26–28 | H | Profile, wishlist, settings, support, notifications | NOT_STARTED | |
| 29–31 | I | Plus/billing, Hidden Gems, creator | NOT_STARTED | Trip Pass research in progress |
| D1 | Demo | Demo backend, Goa seed, test accounts, simulated billing | IMPLEMENTED | `:core:demo`: in-app backend for all 65 app-facing operations of contract 0.2.0, conformance-tested against the contract schemas; 30 real Goa places (26 Wikidata, 4 OSM, 18 Commons photos); deterministic crowd simulation; real South/North Goa PMTiles with Range downloads; 34 unit tests pass. Not yet wired into the app shell (demo account picker, Settings → Demo) and not built in `:app` by this lane. ADR-A400–A409 |
| 32–34 | J | Security, contract compatibility, quality | IN_PROGRESS | |
| 35 | All | Verification and deliverables | NOT_STARTED | |

Integration build on `android/initial` (2026-12-17): every lane is merged. `:app:assembleDemoDebug` and `:app:assembleLiveDebug` pass, and 375 host tests pass across 12 core modules with tests (1 skipped). No feature is end-to-end verified against the backend.
