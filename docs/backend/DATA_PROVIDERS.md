# Data providers, licensing and credentials

No provider is silently selected for production. Each row says what is implemented and what the owner must
decide or supply. Paid services are not enabled.

| Domain | Provider / mechanism | Status | Licence / terms | Credentials | Cost / quota |
|---|---|---|---|---|---|
| Identity | Google Sign-In ID tokens + Google JWKS | IMPLEMENTED (tested with locally generated keys; live Google token not yet exercised) | Google APIs ToS | `ROVA_GOOGLE_OAUTH_CLIENT_IDS` (**missing**) | Free |
| Billing | Google Play Developer API v3 (`purchases.subscriptionsv2`, `purchases.products`) + RTDN via Pub/Sub push | IMPLEMENTED (tested against the parser and a test-only client; no live Play calls) | Play Developer Distribution Agreement | `ROVA_GOOGLE_PLAY_PACKAGE_NAME`, `ROVA_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON`, `ROVA_GOOGLE_PUBSUB_PUSH_AUDIENCE`, `ROVA_GOOGLE_PUBSUB_PUSH_SERVICE_ACCOUNT`, Play product/base-plan IDs (**all missing**) | Free API; Play service fee on sales |
| Push | Firebase Cloud Messaging HTTP v1 | IMPLEMENTED (error mapping tested with a test-only sender; no live sends) | Firebase ToS | `ROVA_FCM_PROJECT_ID`, `ROVA_FCM_SERVICE_ACCOUNT_JSON` (**missing**) | Free |
| Destinations | Wikidata (CC0) via WDQS SPARQL `wikibase:box`, direct instances of 31 verified classes (`app/domains/discovery/ingestion.py`); OpenStreetMap is a possible later adapter | IMPLEMENTED and tested (parsers, idempotent upsert, provenance). **Live check executed** 2026-12-17: a 0.03 deg² South Goa box returned 6 items / 4 licensed photos, written to the *test* DB only. **Disabled by default** (`ROVA_WIKIDATA_INGESTION_ENABLED=false`) until the owner approves (B-08); no production data loaded | Wikidata CC0; Commons per file (CC BY / BY-SA etc., attribution mandatory); OSM ODbL (attribution + share-alike for derived DB) | None for Wikidata/Commons/OSM extracts | Free; follow WDQS/Overpass usage policies or use dumps |
| Photos | Wikimedia Commons `imageinfo/extmetadata` for the item's P18 image. Accepted only with a free licence (CC0 / PD / CC BY / CC BY-SA) **and** an author; attribution text = author / licence / Wikimedia Commons. No scraping | IMPLEMENTED and tested; non-free (e.g. fair use) photos rejected | Per photo | — | Free; batches of 50 titles |
| Opening hours | Only verified hours with a source (`CHECK hours_source_id`) | Schema enforced; no data | Depends on source (OSM `opening_hours` is ODbL) | — | — |
| Place boundaries / map regions | Admin import (`POST /internal/admin/maps/regions`) with provenance. Candidates: geoBoundaries (CC BY 4.0) or OSM admin boundaries (ODbL) | Implemented API; **no regions loaded** | as listed | — | Free |
| Offline 2D basemap | PMTiles v3 vector tiles; candidate: Protomaps daily planet build extracted per region with `pmtiles extract` | Delivery + manifest implemented; **no packages built** | OSM-derived ODbL Produced Work, OpenStreetMap attribution required. Public tile servers are **not** used for offline bulk download | — | Self-hosted object storage (see cost notes) |
| 3D terrain (Plus) | raster-dem PMTiles (Terrarium/Mapbox encoding) | Delivery + Plus gating implemented; **DEM source not chosen** | Depends on DEM (e.g. Copernicus GLO-30 has its own licence; AWS Terrain Tiles mixed sources need attribution) | — | Storage/bandwidth |
| Crowd: ROVA contributors | Device fixes from users with the unified location authorization → k-anonymous aggregates | IMPLEMENTED and tested | ROVA privacy policy (owner to publish) | `ROVA_CONTRIBUTOR_HASH_SECRET` (**missing in prod**) | Free |
| Crowd: authorized sources | `POST /ingest/crowd-readings` with scoped service key bound to a `data_sources` row | IMPLEMENTED and tested | Per agreement | Per source service key | — |
| Local Awareness | Community contributions (signed-in, location-verified, voted, flagged, expiring) | IMPLEMENTED and tested | ROVA content terms (owner to publish) | — | — |
| Object storage | Local filesystem (dev) or S3-compatible (AWS S3 / Cloudflare R2 / MinIO) presigned URLs | IMPLEMENTED (local + SigV4 presign tested against the AWS reference vector) | — | `ROVA_S3_*` (**missing**) | R2 has no egress fees; S3 egress is charged |
| Rate limiting | Redis (optional) | IMPLEMENTED; in-memory fallback | — | `ROVA_REDIS_URL` (optional) | Small instance |

## Added 2026-12-17

| Domain | Provider | Status | Licence | Credentials |
|---|---|---|---|---|
| Region boundaries | OSM relations via Nominatim `lookup` (≤ 1 req/s, identifying UA) | IMPLEMENTED; Goa + 3 districts imported | ODbL 1.0 | none |
| 2D basemap | Protomaps daily build + `pmtiles extract` (go-pmtiles 1.31.2) | IMPLEMENTED; real Goa packages built and render-verified | ODbL Produced Work | none |
| 3D terrain | Mapterhorn planet PMTiles (Copernicus GLO-30 in India) | IMPLEMENTED for evaluation; owner confirmation pending (B-11) | Copernicus DEM licence (credit) | none |
| Style / fonts / sprites | @protomaps/basemaps 5.7.2; basemaps-assets@028c18f | IMPLEMENTED | BSD-3 / CC0 style; SIL OFL fonts; MIT-derived sprites | none |

The ingestion toggle (`ROVA_WIKIDATA_INGESTION_ENABLED`) now accepts the owner's approval; enable it in live when
live mode is authorised. Ingestion takes `within_place_id`: items more than 1 km outside the region boundary are
dropped, and each destination is linked to its district.

## OpenStreetMap destinations (secondary source; merged 2026-12-17)

* Input is a Geofabrik `.osm.pbf` extract (daily, ODbL). Bulk Overpass is not used: the public instances were at
  capacity on 2026-12-17, and their usage policy discourages bulk queries.
* `app/domains/discovery/osm_ingestion.py`: a two-pass streaming extractor using pyosmium 4.4.0 (optional
  dependency group `ingest`). Tag and ID filters run in C++ and no node-location index is built. Goa (225 MB
  western-zone extract) takes about 5 s.
* Tags: natural=beach/bay/peak/cave_entrance, waterway=waterfall, tourism=viewpoint/museum, historic=fort/castle,
  leisure=nature_reserve, place=island/islet. Named features only; nodes and ways (relations not imported).
* Rules: 1 km region tolerance; merge by `wikidata=` tag (adds verified hours only); de-duplicate ≤ 300 m with
  similar name or ≤ 150 m with the same category; strict opening_hours subset parser.
* Provenance: `data_sources.key = osm-destinations`, `source_ref = node/<id>` / `way/<id>`, `source_url` links to
  openstreetmap.org. Attribution: "© OpenStreetMap contributors".
* Run: `uv sync --group ingest && uv run --group ingest python scripts/region_data.py import-osm --region goa --pbf <file>`.
  Each processing attempt is capped at 5 minutes with at most 2 retries (operator rule, 2026-12-17).

## Wikidata ingestion details

* One SPARQL query per job, bbox ≤ 1 deg² (`422 bbox_too_large` otherwise), `LIMIT 2000`, identifying User-Agent
  per the Wikimedia User-Agent policy. Trigger: `POST /internal/admin/ingestion/wikidata` (admin; returns 503
  `wikidata_ingestion_not_enabled` until enabled). Runs as job `ingest_wikidata`.
* Mapping: `CLASS_MAP` in `ingestion.py`. QIDs were checked against `wbgetentities`. Items without an English
  label are skipped, never shown as raw IDs. Items with several classes take the first match.
* Upsert key: `(data_source=wikidata, source_ref=QID)`. Re-runs refresh names, descriptions and coordinates.
  Destinations removed upstream are **not** deactivated automatically yet (planned: mark `inactive` after two
  consecutive absences).
* Description attribution is `Data from Wikidata` (CC0). Timezone is set only for single-timezone countries
  (IN, LK, NP, BT, MV), otherwise null.
* No opening hours come from Wikidata, so hours remain `unknown`.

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

## OpenStreetMap venue catalogue (Sprint 1, 2026-12-24/25)

Replaces the Goa-only OSM secondary-source importer above with one country pipeline
(`backend/app/domains/discovery/venues/`, docs/backend/venues/README.md). Source: Geofabrik extracts for the
14 target countries (40.2 GB downloaded, free); OSM API used only for 12 validation lookups. Development
database: 1,184,844 active venues at the Sprint 1 import, 66.3 % with a mapped or associated boundary (COVERAGE_REPORT.md). The Sprint 4.5 check counted 1,199,311 active venues. Same
`osm-destinations` / `osm-boundaries` data sources and attribution. Licence obligations: docs/backend/venues/OSM_LICENSING.md.

## Timezone boundaries (Sprint 1 corrections, 2026-12-25)

| Domain | Provider | Status | Licence | Credentials | Cost |
|---|---|---|---|---|---|
| Venue timezones | [timezone-boundary-builder](https://github.com/evansiroky/timezone-boundary-builder) release `2026f`, `timezones.geojson.zip` (land polygons, 52,008,272 bytes) loaded into `timezone_areas` with `scripts/venue_ingest.py timezones` | IMPLEMENTED; 419 zones loaded in development; all destinations backfilled | ODbL 1.0 (derived from OpenStreetMap) | none | Free; no API, lookups run offline in PostGIS |

Used only internally to compute an IANA id per venue (`destinations.timezone`); the polygons are not served.
New releases appear every few months and are loaded by hand. Details: docs/backend/venues/README.md (Timezones),
ADR-B025.

## BestTime.app crowd data (Sprint 2, 2026-12-26)

| Domain | Provider | Status | Licence / terms | Credentials | Cost |
|---|---|---|---|---|---|
| Crowd: typical week + live (relative busyness) | BestTime.app API, server-side adapter `app/domains/crowds/besttime/` | IMPLEMENTED; real requests verified within the founder allowance (72 credits); `ROVA_BESTTIME_ENABLED=false` by default | BestTime Terms § 5: in-app display only, no redistribution; caching/retention/attribution pending written clarification | `ROVA_BESTTIME_API_KEY_PRIVATE`, `ROVA_BESTTIME_API_KEY_PUBLIC` (set in the Kiro environment; never in code) | Free credits (9,929 F / 9,999 Q left); paid plans not started |

Details, costs and caching rules: docs/backend/besttime/README.md. Never included in ROVA-OpenData.

