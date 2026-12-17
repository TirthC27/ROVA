# Backend test report

**Run date**: 2026-12-17. **Commit**: see git log on `backend/initial`. **Environment**: Kiro Cloud sandbox
(Linux x86_64, 8 vCPU), Python 3.12.16, PostgreSQL 16.10 + PostGIS 3.4 (conda-forge, real server, not SQLite),
in-process ASGI client (no network hop).

## Commands executed

```bash
scripts/with_local_pg.sh uv run pytest -q -W default -m "perf or not perf"   # 81 passed, 0 warnings
scripts/with_local_pg.sh uv run pytest -q -s -m live tests/test_ingestion.py # 1 passed (real Wikidata + Commons)
uv run ruff check app tests scripts migrations              # All checks passed
uv run python scripts/export_openapi.py --check             # contract up to date
uv run pip-audit -r <uv export> --no-deps --disable-pip     # No known vulnerabilities found (85 pinned packages)
alembic upgrade head && alembic downgrade base && alembic upgrade head && alembic check   # no drift
```

## Results by area (80 tests + 1 benchmark + 1 live, all passing)

| Area | File | What is verified |
|---|---|---|
| Auth / security | `test_auth.py` (17) | Valid Google token → account + session; rejects wrong audience, wrong issuer, expired, foreign signing key, unknown kid, missing `sub`/`iat`, HS256 alg confusion; ID token replay; refresh rotation + reuse detection revokes the session; logout revokes access and refresh; expired/tampered access tokens; no password/registration routes; profile/theme/appearance validation; account deletion cascade + audit + re-signup; data export |
| Contract | `test_contract.py` (5) | Committed `contracts/openapi.yaml` == implementation; valid OpenAPI 3.1; hash matches; unique operationIds; no excluded features in paths, schemas or tables |
| Discovery / geospatial | `test_discovery.py` (11) | PostGIS radius ordering in metres; stable cursor pagination; invalid cursor; Explore never assumes a location; Nearby Favourites require k = 3 distinct users; theme ordering; detail with licensed photo attribution, provenance, related by similarity group, geo URI, no offline routing; trigram search + LIKE-escape; Hidden Gems Plus gate; bbox/radius validation; Local Awareness consent, location verification, coarsening, categories, filter, votes, own-vote block, flag auto-hide, consent revocation removes posts; idempotent post replay / key reuse |
| Crowds | `test_crowds.py` (13) | Consent required; fixes reduced to destination/window/hash with **no coordinate or user columns**; dedupe, stale and unmatched fixes discarded; **k < 5 suppressed → unavailable**; relative level from own baseline; no visitor extrapolation; insufficient history → unavailable; authorized source → observed with count; stale → unavailable; heatmap exposes venue aggregates only; Quiet Nearby verified_quieter vs unverified, never recommends busier places, excludes closed places; alerts consent + throttle + deep link + revocation; 48 h retention purge; predictions Plus-gated, insufficient history → unavailable, strong pattern passes hold-out, noise fails validation |
| Wishlist / footprints / notifications / support | `test_engagement.py` (9) | Wishlist idempotent save, tombstone sync, user scoping; footprint location verification (distance, age), community sharing needs verification + consent, tag whitelist, no stored coordinates; community feed anonymous (no name/user id, date only), discoveries sort, reactions idempotent, own-reaction block, small-cohort summary suppression; footprint IDOR → 404; push outbox: dedupe, send, invalid-token invalidation, read/unread, other user's notification → 404, logout invalidates tokens; push skipped when FCM not configured; deep-link allow-list; preferences validation; support contact returns null when not configured; anonymous support needs email |
| Offline maps | `test_maps.py` (6) | Admin region (GeoJSON validated) + package registration computes size + SHA-256; region search + boundary preview; manifest requires auth; **HTTP Range resumable download reassembles to the published SHA-256**; tampered token 403; expired link 403; path traversal rejected; terrain Plus-only + terrarium encoding + offline proof policy; unpublished package hidden; **S3 SigV4 presign matches the AWS documented signature** |
| Ingestion | `test_ingestion.py` (4 + 1 live) | SPARQL parse dedupes multi-class items and skips unlabelled items; Commons accepts only free licences with an author (fair use rejected); idempotent upsert with Wikidata provenance, CC0 description attribution and photo attribution visible through the API; 1 deg² cap. **Live**: real WDQS + Commons for bbox 73.90,14.95,74.10,15.10 → 6 items (5 beach, 1 river), 4 licensed photos, test DB only |
| Billing / creators | `test_billing_creators.py` (15) | Plan catalogue prices (INR 49900, USD 500, Trip Pass INR 10000/day, min 3, no max; no INTL Trip Pass); 503 when billing not configured; subscription grant + acknowledge + Ed25519 offline proof verified with published JWKS; idempotent verify replay; pending → no access; trial → access but `is_paid = false`; purchase token cannot move between accounts (obfuscated id mismatch 403, already-linked 409); Trip Pass < 3 days rejected, passes stack without overlap, consumed; webhook rejects missing/forged/wrong-SA/wrong-audience tokens and foreign package; **out-of-order events cannot regress state; replayed message ignored**; append-only triggers on ledger/audit/billing events; invalid reversal rejected; creator terms required; one social required; approval grants complimentary Plus; reviewer gate; **8 concurrent approvals vs capacity 5 → exactly 5**; self-referral, unknown code, double referral blocked; trial does not earn referral points; paid conversion → 10 points once; refund (voided RTDN) → reversal + entitlement refunded; footprint point only for creators, once per destination, reversed on delete; reward eligibility recorded once for review; concurrent duplicate Idempotency-Key → single row |

## Performance benchmark (measured, this sandbox)

50,000 synthetic TEST destinations uniformly spread over India's bounding box (about 64 per square degree),
30 % with current conditions. 120 random query points after 20 warm-up calls, through the full FastAPI stack
in-process.

| Measurement | p50 | p95 | max |
|---|---|---|---|
| SQL `ST_DWithin` 25 km + order by distance (EXPLAIN ANALYZE, single run) | 0.26 ms | — | — |
| `GET /destinations` radius 25 km | 5.84 ms | 7.37 ms | 7.72 ms |
| `GET /quiet-nearby` radius 15 km | 5.76 ms | 6.56 ms | 6.91 ms |
| `GET /crowds/conditions` bbox 0.5° | 3.66 ms | 5.17 ms | 7.14 ms |

Run-to-run variance in this sandbox is about ±1 ms (an earlier run measured p50 5.35 / 5.52 / 3.32 ms).
The query plan uses the GiST index `idx_destinations_location`.

These numbers come from a single process at low density, with no network or TLS, and should not be read as
production capacity. Denser cities (thousands of destinations within 15 km) cap Quiet Nearby at 200 candidates.
Load and concurrency testing at production scale has **not** been done.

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
* Docker Compose stack: Docker is unavailable in the sandbox (ADR-B014). The Compose file has **not been run**.

## Warnings

None. Three SQLAlchemy 2.1 deprecations (`distinct(expr)`, `ARRAY.any()`) were found during this run and fixed
(`postgresql.distinct_on`, `any_()`).
