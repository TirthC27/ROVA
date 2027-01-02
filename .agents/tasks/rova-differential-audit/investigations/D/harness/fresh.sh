#!/usr/bin/env bash
# Fresh-database migration checks for one ref. Runs inside drun.sh (cwd = <worktree>/backend). Arg: ref label.
set -u
ref="$1"; OUT="$DSCR/out/$ref"; mkdir -p "$OUT"; H="$DSCR/h"
step() { echo; echo "=== [$ref] $*"; }
step "F1 fresh upgrade head"; alembic upgrade head >"$OUT/up_fresh.log" 2>&1; echo "rc=$?"
echo "heads=$(alembic heads 2>/dev/null | tr '\n' ' ')"; echo "current=$(alembic current 2>/dev/null | tr '\n' ' ')"
echo "history_lines=$(alembic history 2>/dev/null | wc -l)"
python "$H/catalog.py" >"$OUT/catalog.json"; echo "catalog rc=$?"
python - "$OUT/catalog.json" <<'PY'
import json,sys
c=json.load(open(sys.argv[1]))
print("postgres",c["postgres"],"postgis",c["postgis"],"rev",c["alembicRevision"],"tables",len(c["tables"]),
      "indexes",sum(len(t["indexes"]) for t in c["tables"]),"checks",sum(1 for t in c["tables"] for k in t["constraints"] if k["type"]=="c"),
      "fks",sum(1 for t in c["tables"] for k in t["constraints"] if k["type"]=="f"),"fk_without_index",len(c["foreignKeysWithoutLeadingIndex"]),
      "spatial",len(c["spatialColumns"]),"triggers",sum(len(t["triggers"]) for t in c["tables"]))
print("rowCounts",c["rowCountsAfterMigration"])
PY
step "F2 alembic check"; alembic check >"$OUT/check.log" 2>&1; echo "rc=$?"; tail -3 "$OUT/check.log"
step "F3 downgrade base / upgrade head (empty)"; alembic downgrade base >"$OUT/down_empty.log" 2>&1; echo "down rc=$?"; tail -2 "$OUT/down_empty.log"
psql "$PGURL" -tAc "select 'leftover_tables', count(*) from pg_tables where schemaname in ('public','sensitive','venue_staging') and tablename not in ('spatial_ref_sys','alembic_version'); select 'leftover_functions', count(*) from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='public' and (p.proname like 'rova\_%' or p.proname like 'besttime\_%')"
alembic upgrade head >"$OUT/reup.log" 2>&1; echo "reup rc=$?"
python "$H/catalog.py" >"$OUT/catalog_reup.json"
python - "$OUT/catalog.json" "$OUT/catalog_reup.json" <<'PY'
import json,sys
a,b=(json.load(open(p)) for p in sys.argv[1:3]); print("catalog identical after down/up:", a==b)
PY
rm -f "$OUT/catalog_reup.json"
step "F4 ORM create_all vs migrations"; DRIFT_OUT="$OUT/orm_drift.json" python "$H/drift.py" >"$OUT/drift.log" 2>&1; echo "rc=$?"
python - "$OUT/orm_drift.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
print("ormTables",d["ormTables"],"constraintDiffs",len(d["constraints"]),"defaultDiffs",len(d["columnDefaultsNullability"]),
      "idxOnlyMig",d["indexesOnlyInMigrations"],"idxOnlyOrm",d["indexesOnlyInOrm"])
for k in d["constraints"]+d["columnDefaultsNullability"]: print("  diff",k["object"],"| mig:",k["migrations"][:90],"| orm:",k["orm"][:90])
PY
