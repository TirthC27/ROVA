# ROVA backend

FastAPI + PostgreSQL/PostGIS modular monolith for ROVA (offline-first travel discovery with Quiet Nearby).

* API contract: [`../contracts/openapi.yaml`](../contracts/openapi.yaml), generated from this code.
* Routes and error codes: [`../docs/backend/API_ROUTES.md`](../docs/backend/API_ROUTES.md)
* Setup and run: [`../docs/backend/ENVIRONMENT_SETUP.md`](../docs/backend/ENVIRONMENT_SETUP.md)
* Schema: [`../docs/backend/DATABASE_SCHEMA.md`](../docs/backend/DATABASE_SCHEMA.md)
* Venue catalogue (OpenStreetMap, 14 countries): [`../docs/backend/venues/README.md`](../docs/backend/venues/README.md), Sprint 1 report [`../docs/backend/venues/SPRINT1_REPORT.md`](../docs/backend/venues/SPRINT1_REPORT.md)
* Status and blockers: [`../docs/DEVELOPMENT_STATUS.md`](../docs/DEVELOPMENT_STATUS.md), [`../docs/BLOCKERS.md`](../docs/BLOCKERS.md)
* Crowd intelligence (Sprint 4, implemented, not merged): [`../docs/backend/crowd-intelligence/SPRINT4_REPORT.md`](../docs/backend/crowd-intelligence/SPRINT4_REPORT.md); BestTime cost model `scripts/besttime_cost_projection.py`; benchmark `scripts/crowd_benchmark.py` (run only on a scratch database clone; results in `../docs/backend/crowd-intelligence/BENCHMARK_RESULTS.md`)

```
app/
  core/        config, db, errors, security, deps (auth levels), idempotency, rate limits, geo, storage, jobs, audit
  domains/
    auth/          Google ID token verification, sessions          users/      profile, preferences, consents, deletion
    discovery/     destinations, search, explore, Local Awareness   crowds/     ingestion, aggregation, Quiet Nearby, predictions, alerts
      venues/      OpenStreetMap venue pipeline, rule set, country registry, reports
    maps/          regions, packages, manifests, downloads          engagement/ wishlist, footprints, community
    notifications/ inbox, push (FCM)                                support/    support requests, contacts
    billing/       plans, Google Play, entitlements, webhooks       creators/   applications, referrals, points, rewards
    admin/         internal admin API
  workers/     scheduler + job handlers
migrations/    Alembic (0001 schema, 0002 triggers + reference data)
scripts/       export_openapi.py, gen_api_docs.py, with_local_pg.sh, venue_ingest.py, venue_validate.py
tests/         PostGIS integration, contract, security, concurrency, performance (-m perf)
```

Quick start (Docker):

```bash
cp .env.example .env && docker compose up -d db && docker compose run --rm migrate && docker compose up api worker
```

Without Docker: `uv sync && uv run alembic upgrade head && uv run uvicorn app.main:app`.

Request bodies: JSON routes accept at most `ROVA_API_MAX_BODY_BYTES` (1 MiB); the photo upload accepts `ROVA_MEDIA_MAX_BYTES` (10 MB) plus a multipart allowance; larger bodies get 413 `payload_too_large`. Database timeouts: `ROVA_DB_STATEMENT_TIMEOUT_MS` (20 s) and `ROVA_DB_COMMAND_TIMEOUT_SECONDS` (25 s). A database outage returns 503 `database_unavailable` with `Retry-After: 5` and `Connection: close`. Quiet Nearby protected allocation: `ROVA_BESTTIME_QUIET_NEARBY_PROTECTED_SHARE` (0 by default, not activated; see the Sprint 4.5 final report).

Behind a reverse proxy, start uvicorn with `--forwarded-allow-ips <proxy address>` (or set `FORWARDED_ALLOW_IPS`). Without it uvicorn trusts forwarded headers only from 127.0.0.1, and the container image trusts no proxy, so every client shares the per-IP limit of the proxy (Sprint 4.5 DEF-03).
Tests: `uv run pytest` (needs PostGIS at `ROVA_TEST_DATABASE_URL`).
