set -u
PG="${ROVA_DATABASE_URL/+asyncpg/}"; H="$AUDIT_TMP/harness/C"
alembic upgrade head >/dev/null 2>&1; echo "up rc=$?"
echo "=== T9 account deletion retained free text"; python "$H/probes2.py" 2>&1 | tail -5
psql "$PG" -qc "set client_min_messages=warning; drop schema public cascade; create schema public; drop schema if exists sensitive cascade" >/dev/null
alembic upgrade head >/dev/null 2>&1; echo "up rc=$?"
echo "=== T10 ORM vs migrations"; python "$H/drift.py" 2>&1 | tail -80
psql "${PG%/*}/postgres" -qc "drop database rova_audit_c with (force)"; echo "drop rc=$?"
