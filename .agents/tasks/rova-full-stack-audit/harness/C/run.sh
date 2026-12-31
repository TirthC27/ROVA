#!/usr/bin/env bash
# Agent C audit run. Invoked inside tools/audit_run.sh C (disposable rova_audit_c, providers disabled).
set -u
OUT="$AUDIT_TMP/C"; H="$AUDIT_TMP/harness/C"; PG="${ROVA_DATABASE_URL/+asyncpg/}"
step() { echo; echo "=== $*"; }
reset_db() { psql "$PG" -qc "set client_min_messages=warning; drop schema public cascade; create schema public; drop schema if exists sensitive cascade; drop schema if exists venue_staging cascade" >/dev/null; }
step "T1 fresh upgrade head"; alembic upgrade head >"$OUT/alembic_fresh.log" 2>&1; echo "rc=$?"; echo "revisions=$(alembic history 2>/dev/null | wc -l)"; alembic current 2>/dev/null; alembic heads 2>/dev/null
python "$H/catalog.py" > "$OUT/schema_catalog.json"; echo "catalog rc=$?"
step "T2 alembic check"; alembic check 2>&1 | tail -15; echo "rc=${PIPESTATUS[0]}"
step "T3 downgrade base / upgrade head / check"; alembic downgrade base >"$OUT/alembic_down.log" 2>&1; echo "down rc=$?"; tail -3 "$OUT/alembic_down.log"
psql "$PG" -tAc "select 'leftover_tables', count(*) from pg_tables where schemaname in ('public','sensitive','venue_staging') and tablename not in ('spatial_ref_sys','alembic_version'); select 'leftover_schemas', string_agg(nspname, ',') from pg_namespace where nspname in ('sensitive','venue_staging'); select 'leftover_functions', count(*) from pg_proc where proname like 'rova\_%'"
alembic upgrade head >"$OUT/alembic_reup.log" 2>&1; echo "reup rc=$?"; alembic check 2>&1 | tail -3
python "$H/catalog.py" > "$OUT/schema_catalog_reup.json"
python - <<'PY'
import json,os
a,b=(json.load(open(os.path.join(os.environ["AUDIT_TMP"],"C",f))) for f in ("schema_catalog.json","schema_catalog_reup.json"))
print("catalog identical after down/up:", a==b)
PY
rm "$OUT/schema_catalog_reup.json"
step "T4 upgrade paths with synthetic rows"; python "$H/upgrade_path.sql.py" >"$OUT/upgrade_path.log" 2>&1; echo "rc=$?"; grep -E "^(alembic|0004|0008|0010|data|new|No new|FAILED)|IntegrityError|SQL:" "$OUT/upgrade_path.log"
step "T5 behaviour probes"; reset_db; alembic upgrade head >/dev/null 2>&1; echo "up rc=$?"; python "$H/probes.py" 2>&1 | tail -40
step "T6 demo seed on fresh schema"
reset_db
alembic upgrade head >/dev/null 2>&1; echo "up rc=$?"
DEMO_ENV="ROVA_MODE=demo ROVA_JWT_SIGNING_KEY=audit-signing-key-xxxxxxxxxxxxxxxxxxxxxxxxxxxx ROVA_CONTRIBUTOR_HASH_SECRET=audit-contributor-secret-yyyyyyyyyyyy ROVA_DOWNLOAD_SIGNING_KEY=audit-download-key-zzzzzzzzzzzzzzzz ROVA_LOCAL_STORAGE_DIR=/tmp/rova-audit/c/storage"
env $DEMO_ENV python -m app.demo.seed --reset --allow-any-db >"$OUT/demo_seed.json" 2>"$OUT/demo_seed.err"; echo "seed rc=$?"; head -c 1500 "$OUT/demo_seed.json"; tail -5 "$OUT/demo_seed.err"
python scripts/verify_no_demo_data.py | tee "$OUT/demo_verify.json"; echo "verify rc=${PIPESTATUS[0]}"
psql "$PG" -tA -F'|' <<'SQL' | tee "$OUT/demo_stats.txt"
select 'destinations', count(*), count(*) filter (where description is not null), count(*) filter (where opening_hours is not null), count(*) filter (where timezone is null) from destinations;
select 'with_photo', count(distinct destination_id) from destination_photos;
select 'same_name_within_500m', count(*) from destinations a join destinations b on a.id<b.id and lower(a.name)=lower(b.name) and ST_DWithin(a.location,b.location,500);
select 'la_reports_expiring_within_30d', count(*) filter (where valid_until <= now()+interval '30 days'), count(*) from local_awareness_reports;
select 'timezone_areas', count(*) from timezone_areas;
SQL
step "T7 query plans"; python "$H/explain.py" 2>&1 | tail -40
step "T8 downgrade of a demo-seeded database"; alembic downgrade base >"$OUT/alembic_down_demo.log" 2>&1; echo "rc=$?"; grep -E "Error|append-only|not allowed" "$OUT/alembic_down_demo.log" | tail -4; alembic current 2>/dev/null
step "drop disposable database"; psql "${PG%/*}/postgres" -qc "drop database rova_audit_c with (force)"; echo "rc=$?"
