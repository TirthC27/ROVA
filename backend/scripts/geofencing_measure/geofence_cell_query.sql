-- Final geofence cell query (contract.md §2-§4, contract 0.9.0). Read-only.
--
-- Parameters (bound by bench_cell_query.py):
--   :cell_a, :cell_b       cell indices: floor((lat+90)*10), floor((lon+180)*10)
--   :env_w, :env_s, :env_e, :env_n   envelope of the cell padded by 0.001 degrees (WGS84)
--   :tol_deg               PRESENCE_GEOMETRY_TOLERANCE_M / 111320 (default 5 m)
--   :max_radius_m          PRESENCE_MAX_MONITOR_RADIUS_M (default 2500)
--   :cell_limit            PRESENCE_CELL_MAX_VENUES + 1 (to detect truncation)
--   :disabled_categories   text[] (ROVA_PRESENCE_DISABLED_CATEGORIES, default empty)
--   :disabled_ids          uuid[] (ROVA_PRESENCE_DISABLED_VENUE_IDS, default empty)
--
-- Associated boundaries are off (PRESENCE_ASSOCIATED_ENABLED=false), so only mapped high and medium rows qualify.
-- The index used by the envelope test is destinations.location (GiST, geography).
-- If the implemented service query differs, update this file and record the difference in the measurement report.
WITH cands AS (
    SELECT d.id, d.category, d.boundary_type, d.boundary_confidence, d.location, d.boundary
    FROM destinations d
    WHERE ST_Intersects(d.location, ST_MakeEnvelope(:env_w, :env_s, :env_e, :env_n, 4326)::geography)
      AND floor((ST_Y(d.location::geometry) + 90) * 10) = :cell_a
      AND floor((ST_X(d.location::geometry) + 180) * 10) = :cell_b
      AND d.status = 'active'
      AND d.crowd_contribution_eligible
      AND d.boundary_type = 'mapped'
      AND d.boundary_confidence IN ('high', 'medium')
      AND ST_IsValid(d.boundary::geometry)
      AND NOT (d.category = ANY (CAST(:disabled_categories AS text[])))
      AND NOT (d.id = ANY (CAST(:disabled_ids AS uuid[])))
),
measured AS (
    SELECT c.*,
           ST_Centroid(c.boundary::geometry) AS centre,
           c.boundary::geometry AS g
    FROM cands c
),
radius AS (
    SELECT m.*,
           greatest(100, ceil((
               SELECT max(ST_Distance(m.centre::geography, dp.geom::geography))
               FROM ST_DumpPoints(m.g) dp
           )) + 50) AS radius_m
    FROM measured m
),
eligible AS (
    SELECT r.* FROM radius r WHERE r.radius_m <= :max_radius_m
),
shaped AS (
    SELECT e.id, e.category, e.boundary_type, e.boundary_confidence, e.boundary, e.centre, e.radius_m, e.g,
           ST_NPoints(e.g) AS npts,
           CASE WHEN ST_NPoints(e.g) > 64 THEN
               ST_Multi(ST_CollectionExtract(
                   ST_Intersection(ST_SimplifyPreserveTopology(e.g, :tol_deg), e.g), 3))
           END AS simplified
    FROM eligible e
)
SELECT s.id AS venue_id,
       s.category,
       s.boundary_type,
       s.boundary_confidence,
       ST_Y(s.centre) AS centre_lat,
       ST_X(s.centre) AS centre_lon,
       s.radius_m,
       ST_AsGeoJSON(
           CASE WHEN s.npts <= 64 THEN s.g
                WHEN ST_NPoints(s.simplified) < s.npts THEN s.simplified
                ELSE s.g
           END, 6) AS geometry_geojson,
       left(md5(ST_AsBinary(s.boundary)), 16) AS boundary_version
FROM shaped s
ORDER BY s.id
LIMIT :cell_limit;
