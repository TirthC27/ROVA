# Backend external dependencies (Agent B)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. No external provider was called. "Status" is what the repository records (`docs/BLOCKERS.md`); no environment or production value was read.

## Runtime services

| ID | Dependency | Used by | Configuration (names only) | Cost | If missing | Status |
|---|---|---|---|---|---|---|
| DEP-1000 | PostgreSQL 16 + PostGIS 3.4 (with `pg_trgm`) | everything, including job queue, BestTime ledger, idempotency | `ROVA_DATABASE_URL` | hosting | API unusable; `/readyz` 503 | Production host open (B-07) |
| DEP-1001 | Google JWKS | sign-in, Pub/Sub token check | `ROVA_GOOGLE_OAUTH_CLIENT_IDS`, `ROVA_JWT_SIGNING_KEY` | free | `503 google_sign_in_not_configured`; stale keys reused if the fetch fails | Client ID open (B-01) |
| DEP-1002 | Google Play Developer API | `/billing/verify`, reconcile job | package name, service account | Play fees | `503 billing_provider_not_configured`; plans `purchasable:false` | Open (B-02) |
| DEP-1003 | Google Pub/Sub push (RTDN) | `/billing/webhooks/google_play` | audience, push service account | low | `503 billing_webhook_not_configured`; 6-hourly reconcile is the fallback | Open (B-03) |
| DEP-1004 | Firebase Cloud Messaging | `push_send` job | project id, service account | free tier | deliveries marked `skipped: push_not_configured`; inbox works | Open (B-04) |
| DEP-1005 | BestTime | crowd live and typical week on demand | `ROVA_BESTTIME_ENABLED` (default false), two keys, credit limits | **paid credits**, capped by ledger (default 200/month) | `provider_disabled` / `unavailable` | Off by default (FINDING-1002) |
| DEP-1006 | S3-compatible storage (R2 preferred) | map package downloads only | `ROVA_STORAGE_BACKEND=s3` and bucket settings | storage and operations | local backend serves signed `/maps/files/{token}` | Not provisioned (B-07) |
| DEP-1007 | API server local disk | user photos (always), local map packages | `ROVA_LOCAL_STORAGE_DIR` | disk | uploads fail; data lost if not persistent | No durable volume defined (FINDING-1016) |
| DEP-1008 | Redis | shared rate limiting | `ROVA_REDIS_URL` | optional | in-process limits, correct for one process only | Not required |

## Operator and import tools (not called by API requests)

| ID | Dependency | Used by | Notes |
|---|---|---|---|
| DEP-1009 | Wikidata SPARQL | `ingest_wikidata` job (admin-triggered) | disabled unless `ROVA_WIKIDATA_INGESTION_ENABLED` |
| DEP-1010 | Wikimedia Commons | photo metadata in the same job; photo URLs are hot-linked by clients | licence and author stored per photo |
| DEP-1011 | OSM Nominatim | region boundary import script | usage policy: about 1 request/s |
| DEP-1012 | Geofabrik OSM extracts | venue pipeline (`scripts/venue_ingest.py`) | ODbL; `ROVA_OPEN_DATA_URL` unset (B-31) |
| DEP-1013 | timezone-boundary-builder | `venue_ingest.py timezones` | ODbL |
| DEP-1014 | Protomaps daily builds + `pmtiles` CLI | map package build | CLI is in the Dockerfile |
| DEP-1015 | Mapterhorn (Copernicus DEM) | terrain packages | choice awaiting owner confirmation (B-11) |

## Failure behaviour summary

| Dependency failure | Response to the client |
|---|---|
| Not configured | 503 `<name>_not_configured` |
| Google Play unreachable | 503 `billing_provider_unavailable` |
| Google JWKS unreachable with no cached key | 503 `identity_provider_unavailable` |
| BestTime error, timeout or circuit open | 200 with `unavailable` and a reason code; cached data kept; timeout default 40 s, so a `fetch=demand` request can take that long |
| Database down | 500 on API routes, 503 on `/readyz` |

The client timeout for `fetch=demand` calls should be compared with `besttime_timeout_seconds` = 40 and `besttime_singleflight_wait_seconds` = 25 (for Agents E and H).

## What was not verified

Real behaviour of every provider above, R2/S3 presigned downloads against a bucket, Redis rate limiting, and any deployed environment (TEST-1030, BLOCKED).
