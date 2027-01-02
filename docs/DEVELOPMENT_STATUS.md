# Development status

Shared file. Kiro Cloud maintains **Backend**; Kiro Local maintains **Android**. Only verified facts are
recorded here: "implemented and tested" means automated tests executed against real PostgreSQL/PostGIS.

_Last backend update: 2026-12-26, branch `backend/sprint3-geofencing-heartbeat`. Sprint 3 is technically complete; release gates stay open (see the Sprint 3 section). Contract **0.12.0** (Sprint 4.5 DEF-04; see INTEGRATION_MATRIX.md; 0.9.0 was the Sprint 3 freeze). Sprint 1 closure: docs/backend/venues/SPRINT1_CLOSURE.md._

> Owner instruction: test through the **demo** environment and demo APK only. No live-mode testing or production
> deployment until explicitly authorised. PR #1 stays a draft.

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
| Crowds / Quiet Nearby | Contributions from location-authorized users (unified location authorization, ADR-B020) minimised at ingestion; k = 5 suppression; relative levels; authorized-source ingestion; conditions, heatmap, staleness; Quiet Nearby with verified/unverified alternatives and reasons; Plus predictions with hold-out validation and best time; opt-in throttled alerts; retention purge |
| Offline maps / terrain | Region search with boundary preview; versioned PMTiles package registry with computed size + SHA-256; signed resumable downloads (local) and S3/R2 SigV4 presigning; Plus terrain manifests; offline entitlement policy |
| Wishlist / footprints | Wishlist with tombstone sync; location-verified footprints; anonymous community feed (Nearby/Recent/Discoveries), reactions, small-cohort summaries |
| Notifications / support | Inbox, read state, preferences, push token lifecycle (bound to session), FCM HTTP v1 adapter with retries and invalid-token handling, deep-link allow-list; support requests; owner-configured contact addresses (travel agencies by email) |
| Billing / entitlements | Server plan catalogue (INR 499, USD 5, Trip Pass INR 100/day min 3); Google Play verification (subscriptions v2 + one-time products) with account binding, acknowledge/consume, Trip Pass stacking; RTDN webhook with OIDC verification, replay protection and state-based reconciliation; refunds; Ed25519 offline proof + JWKS |
| Creators / referrals / rewards | Applications with audience info and terms version; DB-enforced capacity of 100; complimentary Plus; referral attribution with fraud rules; verified paid conversions; append-only points ledger with reversals; 2,500 active paying subscriber eligibility recorded for review only |
| Internal admin | Creator review, programme terms, reward review, referral abuse report, Local Awareness moderation, Hidden Gem curation, destination integrity, provider health, Play product mapping, billing reconciliation, goodwill grants, data sources, map regions/packages, diagnostics |

### Implemented and tested: demo/live and real-data work (2026-12-17)

| Item | Scope |
|---|---|
| Demo/live separation | `ROVA_MODE`, separate DBs, mode stamp, live leak guard, demo sign-in, simulated payments through the real verification path, `GET /environment`, `X-ROVA-Mode`, leak-check script |
| Demo seed/reset | `python -m app.demo.seed --reset [--with-maps]`: real Goa open data plus simulated users, crowds (68 places, 68 validated prediction models), tips, footprints, notifications, creator referrals and purchases; about 15 s without maps, about 60 s with map build |
| Real Goa data | OSM boundaries (Goa + North Goa, South Goa, Kushavati), 125 Wikidata destinations, 71 licensed Commons photos, verified (GOA_DATA_VALIDATION.md) |
| Real offline maps | Protomaps 2D (z0-15) + Mapterhorn/Copernicus terrain (z0-12) packages per region. Downloaded via the API with Range + SHA-256 and **rendered offline with 0 external requests** (MAPS_PIPELINE.md) |
| Photo uploads | Re-encode (EXIF/GPS removed), private until approved, report-to-hide, moderator API, file deletion with the account |
| Owner decisions applied | Footprint points creators-only; Trip Pass excluded from 2,500; Play multi-quantity verified (TRIP_PASS_PLAY_BILLING.md); creator terms drafted, not published; Local Awareness checked against references (no Plus gate) |
| Credentials guide | docs/backend/CREDENTIALS_SETUP.md (Google OAuth, Play, Pub/Sub RTDN, FCM, R2/S3) |

### Unified location authorization (2026-12-17, owner requirement)

The separate crowd-contribution consent was removed. One disclosed location permission
(`/me/location-authorization`, versioned disclosure) now authorizes nearby discovery and automatic, anonymised
crowd contribution. Revocation stops acceptance and purges retained raw fixes. Migration 0004; contract 0.4.0.
Disclosure text drafted for approval (LOCATION_DISCLOSURE_DRAFT.md); live stays disabled until it is approved.

### Handover

**docs/HANDOVER_KIRO_LOCAL.md** is the single entry point for Android integration: contract 0.3.0 and its hash,
start/reset commands, demo accounts, maps, emulator/device configuration and known limitations.
`scripts/smoke_demo_http.sh` passed 8/8 over real HTTP.

### OpenStreetMap secondary source: merged 2026-12-17 (owner-approved)

`backend/osm-secondary-source` was merged into `backend/initial`: 303 Goa destinations (125 Wikidata + 178 OSM),
13/15 spot checks. Contract 0.3.0 is unchanged. Pre-merge regression: 103 tests passed including the optional
pyosmium tests and the benchmark; the live Wikidata test passed; the demo seed and the HTTP smoke test (8/8)
passed; isolation checks passed 8/8.

**Scope freeze (owner, 2026-12-17):** no further feature expansion. Kiro Cloud handles integration issues only.

### Sprint 1: global venue discovery and boundaries (2026-12-24/25, branch `backend/sprint1-venue-discovery`)

Owner-requested sprint after the 2026-12-17 scope freeze. Implemented and tested against real PostGIS: one
OpenStreetMap pipeline for every country (YAML rules and country registry), Type A/B/C boundaries with geometry
validation, conservative deduplication with stable ids, admin attribution, incremental refreshes, coverage and
cost reporting; `GET /destinations?bbox=` and `GET /destinations/{id}/boundary` (contract **0.5.0**, additive).
Real imports of all 14 target countries into the development database: 1,184,844 venues at the Sprint 1 import. The Sprint 4.5 check (A1) counted 1,199,311 active venues. Tests: 186 passed;
the 4 `test_reward_catalogue.py` failures predate the sprint. Details: docs/backend/venues/SPRINT1_REPORT.md.
Live database untouched.

**Corrections 2026-12-25.** Owner corrections plus fixes from an independent code review of the first correction
commit (e8f7e57; `backend/var/review_e8f7e57.md`). Venue rules version 3: the `heritage=2` rule now comes last
with an any-of `unless` list (wayside objects, plaques, schools, banks, stations, houses and other functional
buildings), the tomb rule needs `wikipedia` or `tourism=attraction`, and statues/sculptures need `wikipedia`.
Offline IANA timezones from timezone-boundary-builder polygons (migration `0009`, additive). The loader refuses
releases with fewer than 300 zones or with ids unknown to `zoneinfo`, and a null result never overwrites a
stored timezone (Wikidata re-ingests keep it too). Locality also comes from OSM place polygons; secondary
locality levels are stored in `places` as kind `area`. A cross-border guard keeps a venue with the country that
already imported it. Re-processing is triggered by a rules-version or configuration-digest change. Re-imported
with rules v3: India 34,455 active venues (run 87; Sprint 1 34,308), Malaysia 8,627 (8,599) and Singapore 1,967
(1,965) (run 88), Great Britain 83,903 (83,111; run 89). Total 1,185,813 (1,184,844). Timezone coverage 100.0 %
(71 Australian venues remain null). Locality: India 36.5 %, Malaysia 32.1 %, Singapore 99.9 %, Great Britain
53.3 %. The other 10 extracts still hold rules v1 data; the next `scheduled` run re-processes them (B-33). Contract
unchanged: 0.5.0, SHA-256 `abafb1a8cdd9369d62a58812b0756e8601720804eb96fb5b8f8fc60c36fac6d7`. Tests: 221 passed,
4 failed (the pre-existing `test_reward_catalogue.py` failures), 2 deselected (live/perf markers); 114 venue tests
(API 19, classification 50, corrections 35, pipeline 10). Open: B-33, B-34, and the limitations listed in
docs/backend/venues/README.md ("Known limitations"). Details: docs/backend/venues/SPRINT1_CORRECTIONS.md.

**Sprint 1 closure 2026-12-25.** Consolidated report: docs/backend/venues/SPRINT1_CLOSURE.md. B-33 done in
development: all 13 extracts on venue rules v3 (runs 90–96, 130, 131, 134), 1,199,403 active venues, timezone
coverage 99.99 % (72 Australian remote-island venues null by design, docs/backend/venues/TIMEZONE_EXCEPTIONS.md).
B-34 closed: the Docker image's tz database (2026f) verified in GitHub Actions run 51778480986. B-32: the refresh
wrapper `backend/scripts/venue_refresh.sh` is validated in the sandbox only; production scheduling is not
operational (no host, B-07). B-31: OSM attribution in contract **0.6.0** and on Android; the ROVA-OpenData export
(docs/backend/venues/OPEN_DATA_EXPORT_PREVIEW.md) is validated but not published, awaiting founder approval and a
contact e-mail; legal sign-off outstanding. Migration `0010` (data-only) removed 224 synthetic `country` places.
The demo reset no longer truncates `reward_catalogue`, so the 4 `test_reward_catalogue.py` failures are fixed.
**Final corrections (2026-12-25, later):** contract 0.7.0 (Quiet Nearby `attributions`); Android venue credit on
Quiet Nearby (server sources) and Hidden Gems; venue rules v4 from the US/France `heritage=2` audit applied without
a re-import (181 venues inactive, 2 reclassified), then rules v5: 10 verified public sites restored, 16 unsuitable
venues excluded, 2 primary-object corrections (1,199,216 active; docs/backend/venues/HERITAGE2_AUDIT.md); Hidden
Gems photo credits;
Pillow exception re-verified, one unrestricted `Image.open` fixed, removal conditions documented; onboarding copy
"Discover hidden gems." approved (A-COPY-02 resolved); ROVA-OpenData export regenerated and validated. Backend
tests 311 passed, 2 deselected.
Storage config fixes F1–F4 for R2 (docs/backend/R2_STORAGE_EVALUATION.md). Tests: 273 passed, 0 failed, 0
skipped, 2 deselected (perf run separately: 1 passed; live not run); Android 761 unit tests, 0 failures, 3
pre-existing skips. Nothing deployed; $0 spent. Live database untouched.

### Sprint 3: geofencing and venue presence (2026-12-26, branch `backend/sprint3-geofencing-heartbeat`)

Specification: `SPEC_V2.md` and the Stage B close-out directive. Contract **0.9.0** is frozen (commit `4d74439`, SHA-256
`55ac846daee17aa99cc46bf7c15447cd394efbbffff9d16a891002a1e964ac28`). Design and documentation:
[backend/geofencing/README.md](backend/geofencing/README.md). Consolidated report:
[backend/geofencing/SPRINT3_REPORT.md](backend/geofencing/SPRINT3_REPORT.md).

**Status by stage**

| Stage | Result |
|---|---|
| A. Audit and catalogue restore | Done. Catalogue `catalogue-2026-12-26` restored, 1,199,311 active venues, no re-import (`restore.md`, not published) |
| B. Contract and review | Done. The first contract review loop stopped after iteration 2 with findings 16–19 open. The close-out step closed them (`contract-review.md`, close-out section) and froze 0.9.0 (`contract-close-review.md`, APPROVED) |
| C. Fixtures, harness, documentation | Done. Fixtures, measurement harness and docs (`7d38998`) |
| C'. Backend implementation | Done (`d6d269d`). Migration `0012`, `GET /geofences`, `POST` and `GET /crowds/presence`, per-account lock, purge changes. Legacy coordinate route off by default |
| C''. Android implementation | Done (`00fc40b`). Geometry, presence engine, cell cache, queue, receivers, Settings row. Fix `da820b9` (final review B1: a failed withdrawal no longer restarts monitoring) |
| D. Integration | Done (`30a380b`, merges `5d2d801` and `62c19ce`). Contract 0.9.0 agreed on both sides |
| E. Final review | Pass 1 CHANGES_REQUESTED (B1). Pass 2 APPROVED on `da820b9` (`final-review.md`) |
| F. Measurements, docs, report | Done on this branch. Measurements are in `TEST_AND_MEASUREMENT.md`, the report in `SPRINT3_REPORT.md` |
| Pull requests | PR #6 merged into `main` at `45f1f3a`. PR #7 synchronized with that `main` at `6f43c55`. PR #7 merge and final CI are recorded in `.kiro/tasks/sprint3-geofencing/merge-results.md` |
| Status | **Technically complete** (2026-12-26). Release gates open, listed below |

**Technical closure (2026-12-26).** Offline withdrawal, secret rotation (migration `0013`), removal of the Android
coordinate upload, compressed and cached geofence cells, and cost projections are integrated. Backend 475 passed, 2
deselected; Android 826 tests, 0 failed, 3 skipped; both debug APKs and app lint pass. Details:
`backend/geofencing/SPRINT3_REPORT.md`, "Technical closure". The figures below are from before the closure.

**Verified (sandbox, not production hardware)**

* Backend full suite: 462 passed, 0 failed, 0 skipped, 2 perf/live deselected (`da820b9`, backend unchanged since `30a380b`).
* Android: 816 unit tests, 0 failed, 3 skipped (`core/maps`). Debug demo and live APKs build. `verifyContractPin`,
  `verifyExcludedFeatures` and `verifyRoborazziDebug` pass.
* Lock ordering for withdrawal and deletion: 4 PostgreSQL tests pass.
* Migration `0012`: upgrade, downgrade, upgrade and `alembic check` pass on a scratch database.
* Fixture checker: 920 checks, 0 failures (Stage C recorded 922; see `TEST_AND_MEASUREMENT.md` §1).

**Not verified**

* Any Android behaviour on a physical device or emulator: geofence callbacks, background jobs, Doze, GPS accuracy,
  battery use. Not performed (B-35).
* Google Play background-location requirements (B-36), the age wording and the disclosure text (B-29, B-37).
* A secret rotation against a real deployment. The procedure (`backend/geofencing/SECRET_ROTATION.md`) is tested with
  synthetic secrets only.
* Infrastructure cost policy: merged with PR #6's documentation on this branch (`docs: reconcile PR #6 catalogue backup docs and cost policy`). Either PR can merge first; see `.kiro/tasks/sprint3-geofencing/closure/pr6-reconciliation.md`.

**Documentation updated in this step (2026-12-26):** `backend/geofencing/` (architecture, Android behaviour, heartbeat,
privacy, physical-device checklist, tests and measurements, report), `backend/INFRASTRUCTURE_COST_POLICY.md` (§9, §11,
§12, §13.1, §14, §16.3), `backend/DATABASE_SCHEMA.md` (migration 0012 implemented). Blockers and approvals are listed below.

#### Sprint 3 release gates (open)

Sprint 3 is recorded as technically complete. Each gate below stays open. None is closed by the code, the tests or
the sandbox measurements. Sprint 4 (below) does not close them. Nothing is deployed or publicly released.

| Gate | Blocker | Owner | Status |
|---|---|---|---|
| 1. Physical-device verification (all scenarios in `PHYSICAL_DEVICE_CHECKLIST.md`) | B-35 | Owner, Kiro Local | Open. Not performed. Test prompt: `backend/geofencing/KIRO_LOCAL_DEVICE_TEST_PROMPT.md` |
| 2. Google Play background-location declaration | B-36 | Founder | Open. Draft only (`backend/geofencing/PLAY_DECLARATIONS_DRAFT.md`) |
| 3. Data safety review | B-36 | Founder | Open. Draft only |
| 4. Privacy disclosure approval and legal review | B-29, B-13 | Owner, counsel | Open |
| 5. Adults-only contribution eligibility and age-assurance review | B-37 | Founder, counsel | Open |
| 6. Production background-monitoring authorization | B-38 | Founder | Open |
| 7. Hosting selection | B-07 | Founder | Open. No production host exists |
| 8. Credential rotation before production | none yet (this list) | Owner | Open. Procedure in `backend/geofencing/SECRET_ROTATION.md`; tested with synthetic secrets only |

**Age policy.** The general application age range is 13 or over. Automatic background contributions are restricted to
adults (`age_18_or_over` set through the API, which yields `adult_confirmed`). The self-declaration is not age
verification. This policy is pending final release approval (gate 5). Users aged 13 to 17 need counsel's review under
India's DPDP Act before any background contribution is offered to them.

#### External blockers and approvals

These are not technical implementation tasks. None is closed by this branch. Each needs an owner, lawyer, Google Play
or a physical device.

| ID | Item | Owner | Blocks |
|---|---|---|---|
| B-35 | Physical-device validation of every item in SPEC_V2 §25 (`backend/geofencing/PHYSICAL_DEVICE_CHECKLIST.md`). Not performed. Needs a device and Kiro Local time | Owner, Kiro Local | Any claim about background behaviour, GPS accuracy, battery use or Doze delays |
| B-36 | Google Play background-location requirements: permission declaration for `ACCESS_BACKGROUND_LOCATION`, the prominent in-app disclosure review, and the Data safety update | Founder | Any release that requests background location |
| B-29 / B-13 | Disclosure text approval and legal review, including the visit-based draft (`docs/LOCATION_DISCLOSURE_DRAFT.md`) and the `ROVA_LOCATION_DISCLOSURE_VERSION` id | Owner, counsel | Any live location authorization or presence contribution |
| B-37 | Age rule, decided in principle 2026-12-26 (ADR-B033): intended general range 13 or over; background contribution for confirmed adults only (`age_18_or_over`). The self-declaration is not age verification. Open: final wording, adult threshold per jurisdiction, users aged 13 to 17 under India's DPDP Act (§9) | Founder, counsel | Live presence contribution and background contribution |
| B-38 | Founder approval to reverse the foreground-only decision (ADR-A307, replaced by ADR-A410) and to keep associated boundaries off until outline screening exists | Founder | Background release; enabling Type B |
| B-07 | Plan A (AWS credits, not assumed) or Plan B hosting, which fixes the priced rows of the cost projection | Founder | Final infrastructure projections at 10,000 and 100,000 users |

The development database was upgraded to `0013` in the final verification, and the demo smoke script passed 10 of 10
(with a synthetic map package). PR #6 is already merged (`45f1f3a`).

### Implemented but not integrated

The Sprint 1–2 API is in this state: **no Android client has called it yet** (B-25). The Sprint 3 presence endpoints
(`GET /geofences`, `POST` and `GET /crowds/presence`) are called by the Android code. No live Android-to-backend run has
happened (`INTEGRATION_MATRIX.md`). Provider adapters for Google
JWKS, Google Play, Pub/Sub and FCM are implemented, but have only been exercised with locally generated keys
and test-only clients (B-01 to B-04).

### Externally blocked

* **Live** database: no data loaded and no live testing, by instruction. The demo database holds the real Goa
  data.
* Live creator applications return 503 until the drafted terms are approved and published (B-17).
* On-device MapLibre Native rendering and the demo APK are Kiro Local scope (B-28).

### Implemented, disabled pending owner approval

* Wikidata + Wikimedia Commons destination/photo ingestion. Tested, including one live run against the real
  APIs into the test database. Enable with `ROVA_WIKIDATA_INGESTION_ENABLED=true` after B-08 is approved.

### Not started (backend)

* Basemap/terrain build tooling, waiting on B-10 and B-11.
* OSM adapter for opening hours (ODbL), pending B-08.

### CI

`.github/workflows/backend.yml` runs on GitHub Actions with the `postgis/postgis:16-3.4` service: lint, contract/doc drift, migrations up/down/up + drift, tests, pip-audit. The first green run was 50057690020 (76 passed).

### Contract

`contracts/openapi.yaml` is **0.9.0** (frozen 2026-12-26 on `backend/sprint3-geofencing-heartbeat`; additive over 0.8.0:
venue presence, see the Sprint 3 section). Earlier: 0.7.0 added `attributions` on `QuietNearbyResponse`, and 0.6.0 added
the other data attributions (B-31). Current SHA-256 `55ac846daee17aa99cc46bf7c15447cd394efbbffff9d16a891002a1e964ac28`.
The 0.7.0 hash was `5746842f02369be199a5dab9004163f526600ff83e1c387a1a1abddcbed05429`
(`contracts/openapi.sha256`), generated from code; `export_openapi.py --check` and `gen_api_docs.py --check` up to
date (2026-12-26). Android pins 0.9.0 in `android/contract/CONTRACT_PIN`.

### Sprint 4: crowd intelligence (technically complete, merged into `main` as `4162975`, 2026-12-27)

Full report: `docs/backend/crowd-intelligence/SPRINT4_REPORT.md`. PR #8 merged `backend/sprint4-crowd-intelligence` into `main` (merge commit `4162975`, parents `0a09253` and `7947ffa`). All commits are pushed. Pull request and final CI are in that report, section 18.

| Area | State |
|---|---|
| Stage A audit and Stage B contract freeze | Done. Contract **0.10.0** (additive): `CrowdCondition.typical`, `typically_closed`, `fetch` on `/quiet-nearby`. Closure: **0.11.0** (that `fetch` defaults to `cache`, so older development builds cannot spend credits). No migration, head `0013` |
| Source selection, typical fallback, live backoff, 12-credit guard, cache-first Quiet Nearby | Implemented and integrated. Rules: SPRINT4_REPORT §3 to §5 |
| Android states and fetch boundaries | Implemented and integrated. 833 Android unit tests pass; debug APKs build. No emulator, device or visual check |
| Cost model, Scenarios A, B, C | Simulated. Output `cost_projection_sprint4.json`; results `COST_RESULTS_SPRINT4.md`; policy §14.4 and §16.5 |
| Benchmarks | Measured with a mock provider in the sandbox: `BENCHMARK_RESULTS.md`. Multi-client targets missed from 10 clients in one process |
| Backend tests | Full suite: 518 passed, 0 failed, 2 skipped, 2 deselected (CI at `7947ffa` and `4162975`; 512 at Stage F, `7d6176d`). Sprint 4 regressions: 31 tests in `tests/test_sprint4_regressions.py` (31 collected at Sprint 4.5; 26 was an earlier count) |
| BestTime calls during Sprint 4 | Zero. Mocks and synthetic responses only |
| Decision S4-D1 | Approved by the founder on 2026-12-27 (ADR-B034, `docs/ARCHITECTURE_DECISIONS.md`; SPRINT4_REPORT §18). The frozen Quiet Nearby slot rule stays. Costs more than Sprint 2 in 14 of 16 simulated rows |
| Release gates | Unchanged and open (B-35 to B-38; BLOCKERS.md, Sprint 4 section). Sprint 4 closes none |

## Android

_Maintained by Kiro Local on branch `android/initial` (local, not pushed). Code is in `android/`, docs in `docs/android/`. Last update: 2026-12-17._

**Contract consumed:** `contracts/openapi.yaml` **0.2.0**, SHA-256 `dbd8af62170e78a4be09e28af11a08a2df9034ccba2f8602fa0393f15750f640`, pinned in `android/contract/CONTRACT_PIN` (ADR-A012). Android has not yet called the backend, and no integration test has run.

**Modes:** DEMO (default, used for owner product testing) and LIVE (real services only). They are strictly separated (ADR-A013). The owner has not authorized live-mode testing yet.

| Task | Lane | Description | Status | Notes |
|---|---|---|---|---|
| 1 | A | Environment and scaffold | IMPLEMENTED | `docs/android/ENVIRONMENT_SETUP.md`. compileSdk 37.2 (ADR-A003) |
| 2 | A | Modules, architecture rules, published interfaces | IMPLEMENTED | 37 modules; module-graph rules enforced |
| 2b | A | Demo/Live flavours and environment bindings | IMPLEMENTED | Flavours, `:core:demo` isolation and `verify-no-demo.ps1`. `app/src/live/.../LiveBindingsModule.kt` binds `LocationProvider` to `@DeviceLocation`, `BillingChannel` to `LiveUnconfiguredBillingChannel` (kind NONE, NotConfigured until B-02) and `GoogleIdTokenProvider` to `CredentialManagerGoogleIdTokenProvider` (feature/auth). `:app:compileLiveDebugKotlin` passes. verify-no-demo not re-run by Agent 1. |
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
| 12 | A | App shell and navigation | IMPLEMENTED | Bottom navigation and NavHost. Routes updated to the inventory proposals (`placeId`, `reportId`, optional `OfflineRegionRoute.regionId`, `SubscriptionRoute`; `RewardsRoute` and `HiddenGemDetailRoute` removed). Deep links now match the backend allow-list. Agent 1 (2026-12-18): `StartRoute` gate (`AppShellViewModel` + `StartGate`, splash kept until decided), persisted VisualTheme/Appearance applied live, `RovaDemoRibbon` (demo build or `simulatedData`), `RovaNavigationBar` on tab roots only, session-expired message + `replaceAll(SignInRoute)`, global offline banner, `rova://` intent filter with a pending deep link applied after the gate, `MapLibreSetup.ensureInitialized()` in `Application.onCreate` (no HiltWorkerFactory needed). Not run on a device. |
| 13–15 | E (Agent 1) | Onboarding, sign-in, setup | IMPLEMENTED | Intro (`IntroRoute`) and sign-in (`SignInRoute`) from Agent 1 batch 1. Batch 2 (2026-12-18): `feature/setup` registers `SetupNameRoute`, `SetupThemeRoute`, `SetupPermissionsRoute` through a Hilt `FeatureEntry`, so the gate and sign-in no longer crash with "destination not found". Name: pre-fill from the cached profile (refresh fallback), trimmed 1–60 chars, `updateDisplayName` → `markNameConfirmed` → theme; saving, 422 field error, offline/failure with retry, session expired → sign-in. Theme: Beach/Mountain `RovaChoiceCard`s, current theme preselected and applied on tap (`setVisualTheme`), Continue → `syncPreferences` best effort (5 s cap) → `markThemeChosen` → permissions. Permissions: location (`LocationPermissions.FOREGROUND` via `rememberLauncherForActivityResult`, results to `LocationPermissionController`), notifications on API 33+ (`POST_NOTIFICATIONS` declared in `feature/setup`), denied/permanently denied rows link to system settings; separate crowd-contribution switch off by default → `setConsent(LOCATION_CONTRIBUTION, …, PENDING_POLICY_VERSION)` (pending B-13), interim disclosure copy A-COPY-04; finish → `markPermissionsExplained` → `completeOnboarding()` best effort → `replaceAll(ExploreRoute)`. Back on step 1 exits the app. Illustrations are decorative placeholders (A-INV-04). 27 ViewModel tests pass. `:app:assembleDemoDebug` fails on `android/initial` in `:feature:destination` until `android/lane-features` (c40bf71) is merged; with that file it builds after the demo-only `@BindsOptionalOf @DeviceLocation LocationProvider` fix in `app/src/demo` (TEST_REPORT.md, Agent 1 batch 2). Not run on a device. |
| 16–19 | F | Explore, search, Local Awareness, footprints | NOT_STARTED | |
| 20–22 | G | Destination, Quiet Nearby, map discovery | NOT_STARTED | |
| 16 | F (Agent 2, `android/lane-features`) | Explore tab root (`ExploreRoute`) | IMPLEMENTED | `feature/explore`: `MainTabHeader`, deletion-only subtitle (A-COPY-01), Hidden Gems hero via `PlusGate` (Plus → `HiddenGemsRoute` with the first `GET /explore/hidden-gems` item; free/signed-out → blank teaser and `PlusUpgradeRoute("HIDDEN_GEMS")`, CC-14), Local Awareness / Community Footprints (+1) / Refer a Friend (+10) cards, server sections with photo attribution or `PhotoUnavailable`, area handling (`areaSelection` → `LocationProvider` fix → "Choose area" CTA, never assumed), pull-to-refresh and `UiStateContent`. 9 ViewModel tests pass. Not built into `:app`, not run on a device. Nearby Favourites/Discover sections are shown under server titles although the spec keeps them off Explore pending A-INV-08 |
| 17 | F (Agent 2) | Search (`SearchRoute`) | IMPLEMENTED | `feature/search`: 300 ms debounce, `collectLatest` cancellation, cursor pagination, `type=destination` → `DestinationRoute`, `type=place` → `setManualArea` + back. Never sends a location. 7 ViewModel tests pass. Interim layout and copy (A-INV-09, A-COPY-06) |
| 18 | F (Agent 1 batch 4) | Local Awareness | IMPLEMENTED | 2026-12-18, `android/initial`. `feature/localawareness`: `LocalAwarenessRoute(placeId)` feed scoped to the route place, else the saved area, else the current device fix (no area: "Choose area" → `SearchRoute(AREA)`, no request); server category labels in a single-select filter menu (selecting again clears); cursor pagination on scroll with retry; empty, filtered-empty (clear filter), offline, stale (cached copy with as-of banner), session expired and error states via `UiStateContent`; expired tips (`valid_until`) dropped; community disclosure ("not an official or live feed"); demo simulated location labelled. Votes up/down with remove (same value again), optimistic with revert, own tip disabled, signed out → `SignInRoute`. `LocalAwarenessDetailRoute(reportId)` polaroid full-screen dialog: category, title, location label, relative posted time, body, contributor display name or "Your tip", location-verified line, valid-until, vote counts, votes, report with a reason (`TipFlagReason`), delete own tip (confirmed); not-in-cache deep link shows not found (CC-21). Post a tip (sheet): sign-in prompt, `community_sharing` consent prompt → `setConsent(COMMUNITY_SHARING, true, "pending-b13")`, server categories, title 3–60, body 3–280, location label 2–80, current fix + accuracy (≤ 500 m) as both subject and verification location, idempotency key per draft, `location_not_verified` / `consent_required` / rate limit / offline shown honestly. No item limit, refresh gate or Plus gate (A-LA-01). Photos not attached (see row 19 note). 24 ViewModel tests pass. Not run on a device. |
| 19 | F (Agent 1 batch 4) | Footprints | NOT_STARTED | |
| 20 | G (Agent 2) | Destination details (`DestinationRoute`) | IMPLEMENTED | `feature/destination`: photo pager with attribution or `PhotoUnavailable`, description (hidden when null) with attribution, provenance credit, opening hours ("unknown" unless verified), crowd card (unavailable never shown as a level, `SIMULATED` basis labelled, stale as-of), related destinations, optimistic wishlist with rollback and signed-out sign-in prompt, Navigate (`navigation.geo_uri`, `geo:` only), View on map, Leave a footprint, Crowd insights. Compiles; 7 ViewModel tests pass (2026-12-18, batch 2; one compile fix: error colour is `RovaTheme.semantic.error`). Not built into `:app`, not run on a device |
| 21 | G (Agent 2) | Quiet Nearby tab (`QuietNearbyRoute`) and crowd insights (`CrowdInsightsRoute`) | IMPLEMENTED | `feature/quietnearby` replaces the NOT_CONFIGURED scaffold. Tab: `MainTabHeader`; area from `areaSelection`, then a `LocationProvider` fix (demo fix labelled "Simulated demo location"), otherwise a "Choose area" prompt → `SearchRoute("area")`; hero = first Nearby Favourite (interim, A-INV-12) in `RovaOrganicImageCard` with credited photo or `PhotoUnavailable`, bookmark (optimistic, rollback, sign-in prompt), crowd summary (level via `CrowdBadge`, "Simulated" for `basis = simulated`, confidence, as-of/stale, "Crowd data unavailable" + reason, never a level), distance only when the server sends it, Navigate (`geo:`), crowd map → `MapDiscoveryRoute(focusDestinationId)`, Crowd insights; alternatives from `/quiet-nearby` labelled by `verification` (only `verified_quieter` is "Quieter Alternative" and may show the `less_crowded` reason), server `reasons[].text`, no percentages or travel minutes (CC-11), photo only with credit or from the destination detail (CC-20); Nearby Favourites + "View on Map" → `MapDiscoveryRoute()`; "Tell me when it becomes quiet" alert toggle (signed in only, `trigger_level = low`, `consent_required` surfaced). Insights: dialog destination drawn as a bottom sheet; current crowd free; Today/Tomorrow forecast bars (height by level only), best time and footnote behind `PlusGate(CROWD_PREDICTIONS)`; locked → compact prompt → `PlusUpgradeRoute("CROWD_PREDICTIONS")`; server `403 plus_required` locks even when the gate says Granted; `unavailable` reason shown. Mountain uses the same layout via theme tokens. 20 ViewModel tests pass (13 tab, 7 insights). Not built into `:app`, not run on a device; no Compose UI tests. No reference draws the alert control (A-INV-13); built because the lane prompt asked for it |
| 22 | G | Map discovery (`MapDiscoveryRoute`) | NOT_STARTED | Not in this lane batch; Quiet Nearby navigates to it |
| 23–25 | D | Offline Maps, offline viewer, 3D terrain | NOT_STARTED | Terrain: MapLibre Native Android 13.8.0 has no 3D terrain (style spec ❌ #252, AAR checked). Recommended: MapLibre GL JS in a WebView with local assets (`docs/android/research/TERRAIN_RENDERER.md`, ADR-A308) |
| 26–28 | H (Agent 2 batch 3) | Profile, wishlist, settings, support, notifications | IMPLEMENTED | 2026-12-18, `android/lane-features`. `feature/profile`: `ProfileRoute` (initials avatar, name/email, footprint count only when the first page is complete, saved-place count from Room, Plus banner → `PlusPlansRoute`, menu rows to real routes incl. `MyFootprintsRoute` owned by feature/footprints, sign out → `logout` → `replaceAll(SignInRoute)`), `EditProfileRoute` (display name 1–60, 422 field errors, no photo per B-18). `feature/wishlist`: `WishlistRoute` grid from Room, sync, search, undo, pending-sync markers. `feature/notifications`: inbox (read/unread, mark all, cursor paging, tap → mark read → `DeepLinks.parse` route or stay), `NotificationPreferencesRoute` (full-state PATCH, crowd alert list), permission denied/disabled banner. `feature/settings`: `SettingsRoute` (theme/appearance, links, replay intro, version, demo-only section, sign out), `PrivacyRoute` (consents, export + share, confirmed deletion). `feature/support`: `HelpSupportRoute` (server topics, configured emails or not-configured, `POST /support` form). 65 ViewModel tests pass (TEST_REPORT.md). Not run on a device; `:app` not built in this lane. |
| 29–31 | I (Agent 2 batch 4) | Plus/billing, Hidden Gems, creator | IMPLEMENTED | 2026-12-18, `android/lane-features`. `feature/plus`: dialog destinations `PlusUpgradeRoute(feature)` (contextual line per Plus feature, that feature first, "See plans" / "Trip pass", sign-in when signed out), `PlusPlansRoute` (Monthly and Trip pass cards from `GET /plans`, market chosen by the server, prices formatted from minor units, product ID from `provider_products` for the channel: SIMULATED → `demo`, PLAY → `google_play`; restore purchase), `TripPassRoute` (stepper from `min_units` (fallback 3), no maximum unless the server sends one, total = server per-day price × days, local validation plus server `422 trip_pass_duration_invalid`). `PurchaseCoordinator`: `launchPurchase` through the Activity from `LocalContext` → `purchaseEvents` → `POST /billing/verify` (provider demo or google_play, fresh idempotency key per purchase, same key on a transient retry) → `PlusGate.refresh()`; popups for success (`plus_until` from entitlements, simulated label), pending, "Payment unsuccessful", not configured (LIVE channel NONE) and session expired. A store event alone never unlocks. `feature/billing`: `SubscriptionRoute` dialog (status, plan line from `plan_code`, next billing or until date, simulated label; Play management links only for Play purchases). `feature/hiddengems`: `HiddenGemsRoute` list behind `PlusGate` (Locked opens the upgrade popup once; server `403 plus_required` re-locks, clears gems, refreshes entitlements), gems open `DestinationRoute`. `feature/creator`: programme page with status states and withdraw, application dialog form, dashboard. 46 ViewModel tests pass (TEST_REPORT). Not built: Hidden Gems swipe stack and Save/Unsave, referral activity list, Play Billing channel. No market switch (spec has none). |
| D1 | Demo | Demo backend, Goa seed, test accounts, simulated billing | IMPLEMENTED | `:core:demo`: in-app backend for all 65 app-facing operations of contract 0.2.0, conformance-tested against the contract schemas; 30 real Goa places (26 Wikidata, 4 OSM, 18 Commons photos); deterministic crowd simulation; real South/North Goa PMTiles with Range downloads; 34 unit tests pass. Not yet wired into the app shell (demo account picker, Settings → Demo) and not built in `:app` by this lane. ADR-A400–A409 |
| 32–34 | J | Security, contract compatibility, quality | IN_PROGRESS | |
| 35 | All | Verification and deliverables | NOT_STARTED | |

Integration build on `android/initial` (2026-12-17): every lane is merged. `:app:assembleDemoDebug` and `:app:assembleLiveDebug` pass, and 375 host tests pass across 12 core modules with tests (1 skipped). No feature is end-to-end verified against the backend.
