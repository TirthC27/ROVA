#!/usr/bin/env bash
# Behaviour probes for one ref (baseline harness C probes, re-run against this ref). Inside drun.sh.
set -u
ref="$1"; OUT="$DSCR/out/$ref"; mkdir -p "$OUT"; H="$DSCR/h"
reset() { psql "$PGURL" -qc "set client_min_messages=warning; drop schema public cascade; create schema public; drop schema if exists sensitive cascade; drop schema if exists venue_staging cascade" >/dev/null; }
reset; alembic upgrade head >/dev/null 2>&1; echo "[$ref] up rc=$? rev=$(psql "$PGURL" -tAc 'select version_num from alembic_version')"
echo "=== [$ref] P1 probes"; PROBES_OUT="$OUT/probes.json" python "$H/probes.py" >"$OUT/probes.log" 2>&1; echo "rc=$?"; grep -v '^{' "$OUT/probes.log" | tail -5
reset; alembic upgrade head >/dev/null 2>&1
echo "=== [$ref] P2 deletion free text"; PROBES2_OUT="$OUT/probes2.json" python "$H/probes2.py" >"$OUT/probes2.log" 2>&1; echo "rc=$?"; grep -v '^{' "$OUT/probes2.log" | tail -5
echo "=== [$ref] P3 downgrade base with one destination"
reset; alembic upgrade head >/dev/null 2>&1
psql "$PGURL" -qc "insert into data_sources(id,key,name,kind,license_name,attribution_text) values ('00000000-0000-4000-8000-0000000000d1','audit-d','AUDIT','destinations','TEST-ONLY','audit'); insert into destinations(id,name,category,location,country_code,source_id,source_ref) values (gen_random_uuid(),'AUDIT D','beach',ST_GeogFromText('SRID=4326;POINT(73.9 15.1)'),'IN','00000000-0000-4000-8000-0000000000d1','d1')"
alembic downgrade base >"$OUT/down_rows.log" 2>&1; echo "rc=$? rev=$(psql "$PGURL" -tAc 'select version_num from alembic_version')"
grep -E 'Error|DETAIL' "$OUT/down_rows.log" | grep -v Background | head -3 | cut -c1-300
