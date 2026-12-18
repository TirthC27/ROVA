# Backend test report

**Run date**: 2026-12-17. **Commit**: see git log on `backend/initial`. **Environment**: Kiro Cloud sandbox
(Linux x86_64, 8 vCPU), Python 3.12.16, PostgreSQL 16.10 + PostGIS 3.4 (conda-forge, real server, not SQLite),
in-process ASGI client (no network hop).

## Commands executed

```bash
scripts/with_local_pg.sh uv run pytest -q -W default -m "perf or not perf"   # 88 passed, 0 warnings
scripts/with_local_pg.sh uv run pytest -q -s -m live tests/test_ingestion.py # 1 passed (real Wikidata + Commons)
uv run ruff check app tests scripts migrations              # All checks passed
uv run python scripts/export_openapi.py --check             # contract up to date
uv run pip-audit -r <uv export> --no-deps --disable-pip     # No known vulnerabilities found (85 pinned packages)
alembic upgrade head && alembic downgrade base && alembic upgrade head && alembic check   # no drift
```

## Results by area (87 tests + 1 benchmark, all passing; plus 1 live test run separately)

| Area | File | What is verified |
|---|---|---|
| Auth / security | `test_auth.py` (17) | Valid Google token → account + session; rejects wrong audience, wrong issuer, expired, foreign signing key, unknown kid, missing `sub`/`iat`, HS256 alg confusion; ID token replay; refresh rotation + reuse detection revokes the session; logout revokes access and refresh; expired/tampered access tokens; no password/registration routes; profile/theme/appearance validation; account deletion cascade + audit + re-signup; data export |
| Contract | `test_contract.py` (5) | Committed `contracts/openapi.yaml` == implementation; valid OpenAPI 3.1; hash matches; unique operationIds; no excluded features in paths, schemas or tables |
| Discovery / geospatial | `test_discovery.py` (11) | PostGIS radius ordering in metres; stable cursor pagination; invalid cursor; Explore never assumes a location; Nearby Favourites require k = 3 distinct users; theme ordering; detail with licensed photo attribution, provenance, related by similarity group, geo URI, no offline routing; trigram search + LIKE-escape; Hidden Gems Plus gate; bbox/radius validation; Local Awareness consent, location verification, coarsening, categories, filter, votes, own-vote block, flag auto-hide, consent revocation removes posts; idempotent post replay / key reuse |
| Crowds | `test_crowds.py` (13) | Consent required; fixes reduced to destination/window/hash with **no coordinate or user columns**; dedupe, stale and unmatched fixes discarded; **k < 5 suppressed → unavailable**; relative level from own baseline; no visitor extrapolation; insufficient history → unavailable; authorized source → observed with count; stale → unavailable; heatmap exposes venue aggregates only; Quiet Nearby verified_quieter vs unverified, never recommends busier places, excludes closed places; alerts consent + throttle + deep link + revocation; 48 h retention purge; predictions Plus-gated, insufficient history → unavailable, strong pattern passes hold-out, noise fails validation |
| Wishlist / footprints / notifications / support | `test_engagement.py` (9) | Wishlist idempotent save, tombstone sync, user scoping; footprint location verification (distance, age), community sharing needs verification + consent, tag whitelist, no stored coordinates; community feed anonymous (no name/user id, date only), discoveries sort, reactions idempotent, own-reaction block, small-cohort summary suppression; footprint IDOR → 404; push outbox: dedupe, send, invalid-token invalidation, read/unread, other user's notification → 404, logout invalidates tokens; push skipped when FCM not configured; deep-link allow-list; preferences validation; support contact returns null when not configured; anonymous support needs email |
| Offline maps | `test_maps.py` (6) | Admin region (GeoJSON validated) + package registration computes size + SHA-256; region search + boundary preview; manifest requires auth; **HTTP Range resumable download reassembles to the published SHA-256**; tampered token 403; expired link 403; path traversal rejected; terrain Plus-only + terrarium encoding + offline proof policy; unpublished package hidden; **S3 SigV4 presign matches the AWS documented signature** |
| Demo / live / media | `test_demo_live.py` (6) | Live disables demo sign-in (404) and demo payments (403); demo+production config rejected; DB mode stamp mismatch refused; live leak guard detects a simulated source; full demo seed → demo sign-in, Explore with real Goa destinations (Cola Beach, Wikidata provenance), simulated crowd basis everywhere, honest unavailable gaps, Local Awareness, wishlist, notifications, creator progress (26 paid monthly; Trip Pass excluded), simulated Trip Pass purchase → Plus with `simulated: true`, declined payment → 422; seed refuses non-demo targets; photo upload strips GPS EXIF, pending photos owner-only, content-sniff rejection, cross-user photo reuse blocked, moderator approval makes it public, `inappropriate_photo` report hides it, account deletion removes rows and files |
| Ingestion | `test_ingestion.py` (4 + 1 live) | SPARQL parse dedupes multi-class items and skips unlabelled items; Commons accepts only free licences with an author (fair use rejected); idempotent upsert with Wikidata provenance, CC0 description attribution and photo attribution visible through the API; 1 deg² cap. **Live**: real WDQS + Commons for bbox 73.90,14.95,74.10,15.10 → 6 items (5 beach, 1 river), 4 licensed photos, test DB only |
| Billing / creators | `test_billing_creators.py` (15) | Plan catalogue prices (INR 49900, USD 500, Trip Pass INR 10000/day, min 3, no max; no INTL Trip Pass); 503 when billing not configured; subscription grant + acknowledge + Ed25519 offline proof verified with published JWKS; idempotent verify replay; pending → no access; trial → access but `is_paid = false`; purchase token cannot move between accounts (obfuscated id mismatch 403, already-linked 409); Trip Pass < 3 days rejected, passes stack without overlap, consumed; webhook rejects missing/forged/wrong-SA/wrong-audience tokens and foreign package; **out-of-order events cannot regress state; replayed message ignored**; append-only triggers on ledger/audit/billing events; invalid reversal rejected; creator terms required; one social required; approval grants complimentary Plus; reviewer gate; **8 concurrent approvals vs capacity 5 → exactly 5**; self-referral, unknown code, double referral blocked; trial does not earn referral points; paid conversion → 10 points once; refund (voided RTDN) → reversal + entitlement refunded; footprint point only for creators, once per destination, reversed on delete; reward eligibility recorded once for review; concurrent duplicate Idempotency-Key → single row |

## Performance benchmark (measured, this sandbox)

50,000 synthetic TEST destinations uniformly spread over India's bounding box (about 64 per square degree),
30 % with current conditions. 120 random query points after 20 warm-up calls, through the full FastAPI stack
in-process.

| Measurement | p50 | p95 | max |
|---|---|---|---|
| SQL `ST_DWithin` 25 km + order by distance (EXPLAIN ANALYZE, single run) | 0.25 ms | — | — |
| `GET /destinations` radius 25 km | 5.90 ms | 7.97 ms | — |
| `GET /quiet-nearby` radius 15 km | 5.88 ms | 6.62 ms | — |
| `GET /crowds/conditions` bbox 0.5° | 3.81 ms | 5.78 ms | — |

Run-to-run variance in this sandbox is about ±1 ms (an earlier run measured p50 5.35 / 5.52 / 3.32 ms).
The query plan uses the GiST index `idx_destinations_location`.

These numbers come from a single process at low density, with no network or TLS, and should not be read as
production capacity. Denser cities (thousands of destinations within 15 km) cap Quiet Nearby at 200 candidates.
Load and concurrency testing at production scale has **not** been done.

## Real-data and offline-map verification (2026-12-17, manual runs)

| Check | Command | Result |
|---|---|---|
| Goa import (live APIs) | `scripts/region_data.py import --region goa` | 155 items → 125 in Goa, 71 photos, 4 OSM regions |
| Goa verification | `scripts/region_data.py verify --region goa` | 0 outside boundary; 0 photos missing attribution; 11/15 spot checks present, point features within 250 m of OSM (GOA_DATA_VALIDATION.md) |
| Demo seed | `python -m app.demo.seed --reset --with-maps` (rova_demo) | 125 destinations, 68 simulated places, 68 models ready, 8 published map packages |
| Download through API | `scripts/verify_offline_download.py --region "South Goa" --account plus` | 6/6 assets SHA-256 OK via 1 MiB Range requests (incl. Plus terrain) |
| Offline render | `scripts/render_offline_map.mjs` (headless Chromium, MapLibre GL JS 6.22) | 4 views rendered, **0 external requests, 0 errors**; screenshot `assets/goa-offline-render.png` |

## Unified location authorization, contract 0.4.0 (2026-12-17)

| Check | Result |
|---|---|
| Full suite (incl. optional `ingest` group + benchmark) | **110 passed**, 0 warnings (final run, after the live-guard addition). The commit message of 85fe5cb says 111; 110 is correct |
| GitHub CI (run 50306774487) | 107 passed, 1 skipped (optional pyosmium test), pip-audit clean, contract hash `fc58bc96…1c4a` |
| `test_location_authorization.py` (6) | Location grant alone enables contribution (no other consent); no consent purpose `location_contribution` or `location` and none in the contract; outdated disclosure → 422, unconfigured → 503; disclosure change → `reauthorization_required` and observations refused until re-granted; revocation refuses new fixes, purges only that user's retained raw rows and is audited; dedup, no-coordinate storage and k = 5 suppression unchanged |
| Contract test | `location_contribution` absent; consent enum = community_sharing, crowd_alerts, push_notifications; `/me/location-authorization` GET+PUT; `Me.location_authorization` required |
| Demo test | Seeded traveller authorized under demo disclosure and can submit a fixed test coordinate; newcomer `not_granted` → 403 |
| Live guard | `ROVA_MODE=live` + `DEMO…` disclosure rejected at config; leak check counts demo-version location grants |
| Migration 0004 | up/down/up + `alembic check` clean; legacy `location_contribution` row deleted, `crowd_alerts` row kept |
| Demo seed | 31 s; `location` grants under `DEMO-LOCATION-DISCLOSURE-v1` for 64 users (newcomer excluded) |
| HTTP smoke | 10/10 (adds: traveller location `granted`, crowd observation 200) |
| Isolation | 8/8 |

## Pre-merge regression: OpenStreetMap source → backend/initial (2026-12-17)

| Check | Result |
|---|---|
| Contract | `contracts/` unchanged; served/committed hash `58e4fbb9…5b62`; route docs drift check passes |
| Full suite with optional `ingest` group + benchmark | **103 passed**, 0 warnings |
| Default suite (sandbox) | 101 passed (osmium was present in the sandbox environment) |
| GitHub CI on the branch (fresh environment, no `ingest` group) | 100 passed, **1 skipped** (the pyosmium extractor test; skipped by design when the optional group is absent) |
| Live Wikidata/Commons test | 1 passed |
| Migrations | upgrade → downgrade → upgrade, `alembic check`: no drift |
| Demo seed (`--reset --with-maps`, rova_demo) | 29 s; 303 destinations (125 Wikidata + 178 OSM), 5 with hours, 8 published packages, 136 simulated places (124 estimated / 12 unavailable) |
| HTTP smoke (`scripts/smoke_demo_http.sh`) | 8/8 |
| Isolation (`scripts/verify_isolation.sh`) | 8/8: leak check flags demo DB; fresh live DB stamps `live` and is clean; live start-up refuses demo DB; demo start-up refuses live DB; seed refuses live-named DB and `ROVA_MODE=live`; live DB still clean afterwards |

## HTTP smoke test (2026-12-17)

`scripts/smoke_demo_http.sh` starts uvicorn against `rova_demo`. It checks readiness (mode demo), the
environment flag, that the served OpenAPI equals the committed 0.3.0 hash, demo sign-in, Trip Pass 0 and 2 days
→ 422, 14 days → 200, and a ranged map download (206). **8/8 passed.** The first run found that a demo Trip Pass
with quantity 0 returned 500 (DB check constraint). It now returns 422 `trip_pass_duration_invalid`, and a test
was added.

## CI (GitHub Actions, `.github/workflows/backend.yml`)

| Run | Result | Notes |
|---|---|---|
| 50057690020 | **success**: 76 passed, lint, contract/docs check, migrations + drift, pip-audit | First green run on GitHub's `postgis/postgis:16-3.4` service |
| 50057307300 | failure at "Migrations upgrade/downgrade and drift" | The `postgis/postgis` image pre-installs the tiger geocoder and topology tables, which `alembic check` reported as drift. Fixed by comparing only ROVA-owned tables (`migrations/env.py`). The fix was verified locally on a database with `postgis_topology` + `postgis_tiger_geocoder` installed |

## Not verified (externally blocked)

* Real Google ID tokens against Google's JWKS (B-01).
* Real Google Play Developer API calls, Pub/Sub push delivery and Play test purchases (B-02, B-03).
* Real FCM delivery (B-04).
* S3/R2 downloads against a real bucket (B-07). Signing is verified against the AWS reference vector only.
* Android ↔ backend integration (B-25). No Android client has called this API yet.
* Docker Compose stacks (demo and live): Docker is unavailable in the sandbox (ADR-B014). The Compose files have **not been run**.
* MapLibre **Native** (Android) rendering of the packages: verified only with MapLibre GL JS in Chromium.
* Any live-mode run: not performed, by owner instruction.

## Warnings

None. Three SQLAlchemy 2.1 deprecations (`distinct(expr)`, `ARRAY.any()`) were found during this run and fixed
(`postgresql.distinct_on`, `any_()`).
