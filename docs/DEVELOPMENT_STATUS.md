# Development status

Shared file. Kiro Cloud maintains **Backend**; Kiro Local maintains **Android**. Only verified facts are
recorded here: "implemented and tested" means automated tests executed against real PostgreSQL/PostGIS.

_Last backend update: 2026-12-17, branch `backend/initial`, contract **0.4.0** (breaking; see INTEGRATION_MATRIX.md)._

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

### Implemented but not integrated

The whole API is in this state: **no Android client has called it yet** (B-25). Provider adapters for Google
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

`contracts/openapi.yaml` **0.4.0**, 88 paths, generated from code. Hash: see `contracts/openapi.sha256`.

## Android

_Maintained by Kiro Local (`android/initial`). Nothing reported on this branch yet._
