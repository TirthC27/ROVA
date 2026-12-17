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

### Not started (backend)

* Destination ingestion adapter (Wikidata/Commons or OSM), waiting on B-08.
* Basemap/terrain build tooling, waiting on B-10 and B-11.
* CI execution on GitHub: the workflow `.github/workflows/backend.yml` is committed but has not run yet.

### Contract

`contracts/openapi.yaml` **0.1.0**, 76 paths, generated from code. Hash: see `contracts/openapi.sha256`.

## Android

_Maintained by Kiro Local (`android/initial`). Nothing reported on this branch yet._
