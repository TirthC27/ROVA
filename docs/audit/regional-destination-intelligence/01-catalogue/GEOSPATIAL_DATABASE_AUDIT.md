# Geospatial database audit

Agent A. `main` at `63bcb0e`. No PostgreSQL restore was performed: the audit forbids database population and no
server is installed here. Index use and timings below are DOCUMENTED from the repository, not re-measured. Paths are
relative to `backend/`.

## Verdict

PostGIS modelling is adequate for an MH and BLR launch. No schema or index change blocks it. The gaps are in what
the queries do with dense city data and in default geofence radii.

## 1. Types, reference system, units

| Item | Implementation | Evidence |
|---|---|---|
| Destination and place points | `geography(Point, 4326)` | `app/domains/discovery/models.py:42,74` |
| Boundaries | `geography(MultiPolygon, 4326)` | `models.py:43,101` |
| Timezone areas | `geometry`, 4326 | `models.py:196` |
| Distance and radius | `ST_Distance` / `ST_DWithin` on geography, metres | `app/core/geo.py:13-22` |
| Radius limits | 50 m to 50,000 m; bbox at most 4 square degrees | `app/core/geo.py:9-10,29-56` |
| Boundary simplification | degrees at 111,320 m per degree (approximate, documented in code) | `app/domains/discovery/service.py:370-399` |
| Location coarsening | 3 decimals (about 110 m) before storing location-derived data | `app/core/geo.py:63-65` |

## 2. Indexes

| Index | Columns | Evidence |
|---|---|---|
| `idx_destinations_location` (GiST) | `destinations.location` | `migrations/versions/20261217_0001_initial_schema.py:654-661` |
| `ix_destinations_country_status` | `(country_code, status)` | `migrations/versions/20261224_0008_venue_catalogue.py:86` |
| `ix_destinations_name_trgm` (GIN) | `lower(name)` | initial schema, `models.py:137` |
| `ix_destinations_place_id`, partial `ix_destinations_hidden_gem` | | initial schema |
| `idx_places_location`, `idx_places_boundary` (GiST), trigram on name | `places` | initial schema, lines 361-373 |
| `uq_destinations_source_ref` | `(source_id, source_ref)` | `models.py:119` |
| PK `(osm_type, osm_id)` | `destination_osm_refs` | `models.py:147-148` |
| **None** | `destinations.boundary` | `models.py:101` (`spatial_index=False`); no migration adds one |

The missing boundary index affects no current API query: the geofence cell query filters on `location` first
(`app/domains/discovery/geofences.py:55-66`), and admin assignment and deduplication run in indexed staging tables.
It would matter only for a future "which venue polygon contains this point" query. Do not add it for launch.

`perf-batch3` adds a GiST trigram index for name search (migration `0017`); it is not on `main`.

## 3. Query paths

| Use | Query | Observation |
|---|---|---|
| Nearby list | `ST_DWithin` then `ORDER BY ST_Distance, id LIMIT n` (`service.py:416-444`) | Sorts every row in the radius (up to about 1,400 within 25 km in the launch cities, SIMULATED). No KNN `<->` |
| Explore | nearest **200**, then favourites and theme in Python (`router.py:110-133`) | The effective radius in dense areas is 3 to 9 km (`DATA_COMPLETENESS_REPORT.md` section 9) |
| Viewport | `ST_Intersects(location, envelope)` | |
| Related on detail | same similarity group within 25 km, nearest 6 (`service.py:272-284`) | A park shows other parks |
| Name search | trigram `%` or prefix on `lower(name)` only (`service.py:481-513`) | `alt_names` and `localized_names` are never searched |
| Geofence cells | one 0.1 degree cell; mapped high/medium polygons; monitoring radius at most 2,500 m (`geofences.py:31-81`, `app/core/config.py:83-89`) | |
| Observation attribution | nearest venue whose `geofence_radius_m` circle contains the fix (`app/domains/crowds/engine.py:71-78`) | Uses the point and radius, not the polygon |

### Documented performance

`docs/backend/venues/COVERAGE_REPORT.md:146-202` (global catalogue of about 1.2 million rows, one host, 2026-12-25):
DB nearby 25 km P95 10.84 ms and API `GET /destinations` r=25 km P95 28.89 ms in the steady-state pass; cold first
pass DB nearby 10 km P95 78.09 ms. The plans use `idx_destinations_location`. Evidence class DOCUMENTED. Name search
and Explore with 200 rows were not in that benchmark.

## 4. Geofence radius and boundaries

Radii are importer defaults: 400 m for `beach` and `nature_reserve`, otherwise 200 m (`venues/upsert.py:213`).
Counts VERIFIED from records; the farthest-vertex distance is computed with haversine (ESTIMATED).

| Check | MH | BLR | BLR-out |
|---|---|---|---|
| Boundary reaches beyond `geofence_radius_m` from its centroid | 301 | 102 | 17 |
| Boundary reaches beyond 2,500 m | 51 | 0 | 1 |
| Another venue point within 200 m (overlapping attribution circles) | 1,575 (37 %) | 496 (44 %) | 44 |
| Meets default polygon presence criteria (mapped, high/medium, eligible, radius ≤ 2,500 m) (ESTIMATED) | 2,408 | 700 | 74 |

Consequences for observation attribution and footprint verification, which use the radius
(`engine.py:71-78`, `app/domains/engagement/router.py:247-253`): a visitor inside a large park or fort but more
than 200 m from its point is not attributed to it, and in dense blocks a fix can be attributed to a neighbour.

## 5. Spatial joins and import performance

Country, state, locality, timezone and Type B boundaries are assigned once, at import, in PostGIS staging
(`venues/staging.py`). Recorded India import (run 5, `venue_ingestion_runs`, VERIFIED from the record): 34,462
venues in 382 s total, of which filtering 198.8 s, admin assignment 99.6 s, deduplication 4.2 s and destination
writes 6.5 s, on an 8-CPU host from a 1.73 GB extract. Import performance is not a launch risk.

`locality` comes from three fallbacks (admin boundary 8,851, `addr:city` 2,918, place polygon 1,022 India-wide) and
remains null for 49 % of Maharashtra records.

## 6. Integrity constraints

Present: category FK, source FK, status values, radius 25-3000, hours require a source, boundary type and confidence
consistency, OSM type values, `UNIQUE(source_id, source_ref)` (`models.py:118-139`).

Absent, acceptable for launch: no uniqueness on name and position, no coordinate range check beyond the geography
type, no uniqueness of `(osm_type, osm_id)` on `destinations` itself (the alias table enforces it for refs).
