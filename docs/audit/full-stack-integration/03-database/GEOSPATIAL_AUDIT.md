# Geospatial audit

Agent C. Snapshot `21b66d1`. "Runtime" means run against the disposable PostGIS database; timings from the sandbox are not performance figures and are not quoted.

## Model

| Column | Type | SRID | Index |
|---|---|---|---|
| `destinations.location` | geography Point | 4326 | GiST |
| `destinations.boundary` | geography MultiPolygon | 4326 | none (served per destination; grid cells filter on `location`) |
| `places.location`, `places.boundary` | geography | 4326 | GiST |
| `local_awareness_reports.location` | geography Point | 4326 | GiST |
| `map_regions.boundary`, `bounds` | geography | 4326 | GiST |
| `timezone_areas.geom` | geometry | 4326 | GiST |
| `besttime_venues.lat`, `lon` | double | - | none (provider cache, joined by destination mapping) |

## Checks

| Topic | Result | Status |
|---|---|---|
| Latitude/longitude order | `core/geo.py:13` builds `ST_MakePoint(lon, lat)`; importers write `POINT(lon lat)`; bbox is `min_lon,min_lat,max_lon,max_lat`. Stored X is longitude | Runtime (TEST-1515) |
| Geometry versus geography | Distance work uses geography; `geometry` casts are used for coordinate extraction, boundary simplification and timezone lookup | Static |
| Distance units | Metres throughout (`radius_m`, `distance_m`, `geofence_radius_m`). `user_preferences.distance_unit` km/mi is a display preference | Static |
| Radius limits | Destinations 50 to 50,000 m; community and tips 500 to 50,000 m; quiet nearby 500 to 50,000 m; related destinations fixed 25,000 m | Static |
| Precision | Double. Tip subject location is rounded to 3 decimals (about 110 m). Device fixes for footprint and tip verification and presence are not stored | Static |
| Input validation | API rejects latitude 91 and NaN with 422 | Runtime (TEST-1515) |
| Storage validation | Out-of-range values are silently coerced; no range check; swapped in-range pairs accepted (FINDING-1515) | Runtime |
| Missing coordinates | `location` is NOT NULL on destinations, places and tips. Explore without coordinates returns empty sections with `location_not_provided` | Static |
| Spatial index use | Nearby, bbox, geofence cell, tip feed and quiet nearby use the GiST indexes with 30,303 destinations | Runtime (TEST-1519) |
| Name search index | `ix_destinations_name_trgm` can serve both `%` and `LIKE`; at 30,000 synthetic rows the planner still chose a sequential scan on cost. No finding | Runtime (TEST-1520) |
| Legacy observation match | `ST_DWithin` with a per-row radius cannot use the index and planned a sequential scan (`crowds/engine.py:72-78`). The route is disabled by default (`POST /crowds/observations`); relevant only if re-enabled | Runtime (TEST-1519) |
| Nearby ordering | `ST_Distance, id` with a matching keyset cursor. Ordering is computed after the radius filter (no KNN operator) | Static |
| Candidate cap | Explore and Quiet Nearby rank only the 200 nearest (FINDING-1506) | Runtime for Explore |
| Bbox boundaries | Area limit 4 deg²; antimeridian crossing not supported (documented). Widths over 180° silently return nothing (FINDING-1516) | Runtime (TEST-1517) |
| Geofence radius | Constraint 25 to 3,000 m. Importer default 200 m, 400 m for beaches and nature reserves | Static |
| Footprint verification | Distance ≤ `geofence_radius_m + accuracy_m` (accuracy ≤ 200 m), fix at most 30 minutes old. The server trusts the device's coordinates | Static |
| Tip verification | Device within 5 km of the subject after subtracting up to 500 m accuracy | Static |
| Grid cells | 0.1° cell, representative point decides membership, 0.001° pad for geography edge curvature | Static |

## Duplicate destinations

- The OSM importer keys identity on `destination_osm_refs`, merges point duplicates within 100 m with a shared name key, and links existing non-OSM rows within 300 m (`venues/config/venue_rules.yaml:242-244`). Importer behaviour is covered by repository tests that this audit did not run (Agent B's suite).
- The reverse order (Wikidata after OSM) duplicates places (FINDING-1507).
- No database constraint prevents two active destinations at the same point.
- Merges and removals do not carry user data across (FINDING-1508).

## Time zones

- `destinations.timezone` holds an IANA name; offsets are applied at read time with `zoneinfo`.
- Source order: polygon lookup in `timezone_areas` (nearest within 25 km), then country or region fallback from the importer configuration.
- `timezone_areas` is empty after migration and needs `venue_ingest.py timezones` (FINDING-1518). Without a time zone, `open_now` is null and prediction training uses UTC (`crowds/engine.py:385`).
- Opening hours labelled "verified" are parsed OSM values (FINDING-1512).

## Crowd data the schema can distinguish (input for Agent G)

| Kind | Storage |
|---|---|
| Authorized observed readings | `crowd_source_readings` |
| Estimate from ROVA contributors | `crowd_aggregates`, published in `crowd_conditions` with `status`, `basis`, `confidence`, `as_of`, `valid_until` |
| Provider live and typical week | `besttime_venues` (`live_valid_until`, `week_fetched_at`), overwritten in place |
| Predictions | `crowd_predictions` |
| Device-verified visit | `footprints.location_verified`; current presence in `sensitive.venue_presence` (no history) |
| Travel intent | No table (future scope) |

Constraints keep `level` null exactly when unavailable and `estimated_visitors` only for observed rows. `crowd_conditions` is one overwritten row per destination; history exists only as aggregates.
