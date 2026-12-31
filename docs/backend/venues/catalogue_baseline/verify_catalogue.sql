SET TimeZone = 'UTC';
SET extra_float_digits = 1;
SELECT 'data_sources', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM data_sources x
UNION ALL
SELECT 'places', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM places x
UNION ALL
SELECT 'destinations', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM destinations x
UNION ALL
SELECT 'destination_osm_refs', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.osm_type, x.osm_id))
  FROM destination_osm_refs x
UNION ALL
SELECT 'destination_photos', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM destination_photos x
UNION ALL
SELECT 'venue_ingestion_runs', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM venue_ingestion_runs x
UNION ALL
SELECT 'timezone_areas', count(*), md5(string_agg(md5(x::text), '' ORDER BY x.id)) FROM timezone_areas x;
