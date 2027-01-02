# Agent C: is the trigram index usable for the app's destination search predicate?
set -u
PG="${ROVA_DATABASE_URL/+asyncpg/}"
alembic upgrade head >/dev/null 2>&1; echo "up rc=$?"
psql "$PG" -q <<'SQL'
insert into data_sources(id,key,name,kind,license_name,attribution_text) values (gen_random_uuid(),'audit','a','destinations','TEST','a');
insert into destinations(id,name,category,location,country_code,source_id,source_ref)
 select gen_random_uuid(), 'AUDIT filler '||md5(g::text), 'park', ST_SetSRID(ST_MakePoint(73+random()*3,14+random()*3),4326)::geography, 'IN',
 (select id from data_sources limit 1), 'f'||g from generate_series(1,30000) g;
analyze;
\echo '--- default planner'
explain (costs on) select id from destinations where status='active' and (lower(name) % 'palolem'::varchar or lower(name) like 'palolem%' escape '\') order by similarity(lower(name),'palolem') desc, id limit 21;
set enable_seqscan=off;
\echo '--- enable_seqscan=off'
explain (costs on) select id from destinations where status='active' and (lower(name) % 'palolem'::varchar or lower(name) like 'palolem%' escape '\') order by similarity(lower(name),'palolem') desc, id limit 21;
select pg_get_indexdef('ix_destinations_name_trgm'::regclass);
SQL
psql "${PG%/*}/postgres" -qc "drop database rova_audit_c with (force)"; echo "drop rc=$?"
