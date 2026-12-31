-- Content fingerprint of the venue/timezone tables (B-34 backup/restore check). One line per table:
-- table|rows|extra|md5. Run with: psql -XAt -v ON_ERROR_STOP=1 -d <db> -f tz_fingerprint.sql
SELECT 'timezone_areas', count(*), count(DISTINCT tzid) || ' tzids, release ' || coalesce(min(release), '-'),
       md5(coalesce(string_agg(id || ':' || tzid || ':' || release || ':' || md5(ST_AsBinary(geom)), ','
                               ORDER BY id), ''))
FROM timezone_areas;
SELECT 'destinations_test', count(*), count(timezone) || ' with timezone',
       md5(coalesce(string_agg(id || ':' || name || ':' || coalesce(timezone, '-') || ':' || ST_AsText(location),
                               ',' ORDER BY id), ''))
FROM destinations WHERE name LIKE 'TEST %';
SELECT 'data_sources', count(*), string_agg(key, ',' ORDER BY key), md5(coalesce(string_agg(id || ':' || key, ','
                                                                                        ORDER BY id), ''))
FROM data_sources;
