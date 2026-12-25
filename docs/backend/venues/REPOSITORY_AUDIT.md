# Sprint 1 repository audit (venue discovery and boundaries)

Date: 2026-12-24. Audited `TirthC27/ROVA` at `main` (`87d76dc`). Branch for this sprint:
`backend/sprint1-venue-discovery`.

The session was opened on `TirthC27/ROVA_`, which contains only the Next.js marketing website (no FastAPI,
PostgreSQL, Redis or Android code). The backend and Android app described in the sprint brief live in
`TirthC27/ROVA`, so all sprint work happens there. `ROVA_` was not modified.

## What already exists

| Area | Existing implementation | Reuse decision |
|---|---|---|
| Stack | FastAPI 0.168 modular monolith (ADR-B001), SQLAlchemy 2 async + asyncpg, Alembic, GeoAlchemy2, pydantic-settings, Python 3.12, `uv` lockfile | Reused unchanged |
| Database | PostgreSQL 16 + PostGIS 3.4 + `pg_trgm`, enabled in migration `0001` | No new extension needed |
| Geography | `geography(…, 4326)` everywhere, GiST indexes, `ST_DWithin`/`ST_Distance` (ADR-B003); helpers in `app/core/geo.py` (`parse_bbox`, `validate_radius`, max radius 50 km, max bbox 4 deg²) | Reused for all new queries |
| Venue model | `destinations` (UUID id, name, category FK, point `location`, `place_id`, `country_code`, verified `opening_hours`, `status` active/inactive, `source_id` + `source_ref` unique, `source_url`, trigram index). Referenced by crowd, wishlist and footprint tables with `ON DELETE CASCADE` | **Extended** (no parallel venue table). Rows are never deleted by the importer, only marked inactive, so the cascades never fire |
| Categories | `destination_categories` (22 codes, `theme`, `similarity_group`), validated by `GET /destinations?category=` | Extended with new codes by migration |
| Admin areas | `places` (country/state/district/city/town/area, point + optional multipolygon boundary, unique source ref, trigram index). Goa + 3 districts were imported via Nominatim | Reused for OSM admin boundaries; existing Goa rows keep their ids because the importer uses the same `osm-boundaries` source key and `relation/<id>` refs |
| Provenance | `data_sources` with licence and attribution; `osm-destinations` already registered by `osm_ingestion.py` | Reused; same source key and `node/<id>`, `way/<id>` refs so existing OSM rows keep their ids |
| OSM ingestion | `app/domains/discovery/osm_ingestion.py`: pyosmium 4.4.0 (dependency group `ingest`), two streaming passes over a Geofabrik PBF, 10 tags, nodes and ways only (way location = mean of node coordinates), no polygons, no relations, bbox limited to Goa, row-by-row upsert, hard-coded `IN`/`Asia/Kolkata` | **Superseded by one country pipeline** built on the same library (pyosmium). The strict `opening_hours` parser is reused. `region_data.py import-osm` now delegates to the new pipeline, so there is still only one OSM ingestion path |
| Wikidata ingestion | `ingestion.py`, disabled by default, bbox ≤ 1 deg² | Not modified. OSM venues carrying a `wikidata=` tag link to an existing Wikidata destination instead of duplicating it |
| Discovery API | `GET /destinations` (radius, categories, cursor paging, limit ≤ 50), `GET /destinations/{id}`, `GET /search`, `GET /explore`, `GET /explore/hidden-gems`, `GET /quiet-nearby`, `GET /crowds/conditions?bbox=` | Extended additively (see API changes). No new parallel `/venues` namespace |
| Contract | Code-first OpenAPI 3.1, committed `contracts/openapi.yaml` + sha256, CI check (ADR-B002); version 0.4.0; Android decodes with `ignoreUnknownKeys` and maps unknown enums to `UNKNOWN` (ADR-A203/A204) | Additive change → **0.5.0** |
| Jobs | Postgres queue (`jobs`, SKIP LOCKED, 10-minute lock timeout) and scheduler | Not used for country imports: a country import runs longer than the 10-minute lock timeout and would be re-claimed as crashed. The importer is a separate CLI process with its own run table and lock |
| Redis | Optional, rate limiting only (ADR-B006) | Not used: no measurable benefit for this sprint |
| Tests | pytest against real PostGIS (never SQLite), truncation between tests, `perf` marker for benchmarks | Extended |
| Sandbox runtime | ADR-B014: PostGIS from conda-forge via micromamba; Docker unavailable | Same approach used here (see Sprint report for the exact environment) |

## Baseline test run before changes

`pytest -q` on `main`: **110 passed, 4 failed, 2 deselected**. The four failures are in
`tests/test_reward_catalogue.py` and depend on test order: the same file passes alone (`4 passed`). They are
unrelated to discovery and were not changed in this sprint.

## Gaps against the sprint brief

| Requirement | Gap |
|---|---|
| 14-country coverage | Only a Goa bbox; country and timezone hard-coded |
| Classification | 10 tags in code; no eligibility or exclusion rules; no subcategories; no sensitivity flag |
| Boundaries | No venue polygons at all; relations ignored; no Type A/B/C classification, confidence or provenance |
| Geometry validation | None |
| Deduplication | Cross-source radius rule only; the "≤ 150 m with the same category" rule would merge distinct churches or temples on the same street; no polygon/point merge; no alias table |
| Admin attribution | Nearest Goa place only |
| Idempotency/updates | Upsert by ref exists; no run log, no source version, no removal detection, no restart handling |
| APIs | No bbox viewport on `/destinations`, no boundary endpoint, no boundary metadata |
| Reporting | Manual JSON only; no storage/cost measurement |

## Decisions taken from the audit

1. One pipeline, pyosmium only (already pinned). No osm2pgsql, no Overpass, no second toolchain.
2. Extend `destinations`; add only two support tables: `destination_osm_refs` (stable-ID alias map) and
   `venue_ingestion_runs` (run log, source version, statistics). Staging tables are per-run and dropped.
3. Rules and countries are YAML configuration (`app/domains/discovery/venues/config/`), not code.
4. Country imports run as a CLI process, outside the API and the job queue.
