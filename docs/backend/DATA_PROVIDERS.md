# Data providers, licensing and credentials

No provider is silently selected for production. Each row says what is implemented and what the owner must
decide or supply. Paid services are not enabled.

| Domain | Provider / mechanism | Status | Licence / terms | Credentials | Cost / quota |
|---|---|---|---|---|---|
| Identity | Google Sign-In ID tokens + Google JWKS | IMPLEMENTED (tested with locally generated keys; live Google token not yet exercised) | Google APIs ToS | `ROVA_GOOGLE_OAUTH_CLIENT_IDS` (**missing**) | Free |
| Billing | Google Play Developer API v3 (`purchases.subscriptionsv2`, `purchases.products`) + RTDN via Pub/Sub push | IMPLEMENTED (tested against the parser and a test-only client; no live Play calls) | Play Developer Distribution Agreement | `ROVA_GOOGLE_PLAY_PACKAGE_NAME`, `ROVA_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON`, `ROVA_GOOGLE_PUBSUB_PUSH_AUDIENCE`, `ROVA_GOOGLE_PUBSUB_PUSH_SERVICE_ACCOUNT`, Play product/base-plan IDs (**all missing**) | Free API; Play service fee on sales |
| Push | Firebase Cloud Messaging HTTP v1 | IMPLEMENTED (error mapping tested with a test-only sender; no live sends) | Firebase ToS | `ROVA_FCM_PROJECT_ID`, `ROVA_FCM_SERVICE_ACCOUNT_JSON` (**missing**) | Free |
| Destinations | Ingestion abstraction (`data_sources` provenance on every row). Candidate: Wikidata (CC0) + Wikimedia Commons photos (per-file licence) and/or OpenStreetMap (ODbL) | Schema + provenance enforced. **Adapter not yet implemented; no destination data loaded** | Wikidata CC0; Commons per file (CC BY / BY-SA etc., attribution mandatory); OSM ODbL (attribution + share-alike for derived DB) | None for Wikidata/Commons/OSM extracts | Free; follow WDQS/Overpass usage policies or use dumps |
| Photos | Only licensed photos with author + licence + source page (DB NOT NULL). No scraping | Schema enforced; no photos loaded | Per photo | — | — |
| Opening hours | Only verified hours with a source (`CHECK hours_source_id`) | Schema enforced; no data | Depends on source (OSM `opening_hours` is ODbL) | — | — |
| Place boundaries / map regions | Admin import (`POST /internal/admin/maps/regions`) with provenance. Candidates: geoBoundaries (CC BY 4.0) or OSM admin boundaries (ODbL) | Implemented API; **no regions loaded** | as listed | — | Free |
| Offline 2D basemap | PMTiles v3 vector tiles; candidate: Protomaps daily planet build extracted per region with `pmtiles extract` | Delivery + manifest implemented; **no packages built** | OSM-derived ODbL Produced Work, OpenStreetMap attribution required. Public tile servers are **not** used for offline bulk download | — | Self-hosted object storage (see cost notes) |
| 3D terrain (Plus) | raster-dem PMTiles (Terrarium/Mapbox encoding) | Delivery + Plus gating implemented; **DEM source not chosen** | Depends on DEM (e.g. Copernicus GLO-30 has its own licence; AWS Terrain Tiles mixed sources need attribution) | — | Storage/bandwidth |
| Crowd: ROVA contributors | Opted-in device fixes → k-anonymous aggregates | IMPLEMENTED and tested | ROVA privacy policy (owner to publish) | `ROVA_CONTRIBUTOR_HASH_SECRET` (**missing in prod**) | Free |
| Crowd: authorized sources | `POST /ingest/crowd-readings` with scoped service key bound to a `data_sources` row | IMPLEMENTED and tested | Per agreement | Per source service key | — |
| Local Awareness | Community contributions (signed-in, location-verified, voted, flagged, expiring) | IMPLEMENTED and tested | ROVA content terms (owner to publish) | — | — |
| Object storage | Local filesystem (dev) or S3-compatible (AWS S3 / Cloudflare R2 / MinIO) presigned URLs | IMPLEMENTED (local + SigV4 presign tested against the AWS reference vector) | — | `ROVA_S3_*` (**missing**) | R2 has no egress fees; S3 egress is charged |
| Rate limiting | Redis (optional) | IMPLEMENTED; in-memory fallback | — | `ROVA_REDIS_URL` (optional) | Small instance |

## Attribution rules surfaced by the API

* Destination `provenance` and `photos[].attribution` carry `source_name`, `license_name`, `license_url`, `text`
  and `source_url`. Android must display attribution wherever the content appears.
* Map manifests carry `attribution.text`. MapLibre must show it, e.g. `© OpenStreetMap contributors`.

## Storage and bandwidth cost assumptions (estimates, not measurements)

| Item | Assumption | Estimate |
|---|---|---|
| 2D vector package, Indian district (e.g. South Goa), z0-z15 | Protomaps extract sizes scale with OSM density; a whole country can be hundreds of MB (a public write-up cut Hungary at ~500 MB) | ~20-80 MB per district, to be **measured** when the first package is built |
| Terrain raster-dem, district, z0-z12 | WebP terrarium tiles | ~10-60 MB per district, to be measured |
| 1,000 downloads/month of a 50 MB package | 50 GB egress | R2: storage only (~USD 0.015/GB-month); S3: ~USD 4.5 egress at USD 0.09/GB |
| API + worker | 1 small container each + managed Postgres with PostGIS | Lowest tier of any managed Postgres that supports PostGIS |

Prices change. Confirm them with the chosen provider before committing.
